"""Consent-bound event stream. References are explicit, names never act as keys."""

from datetime import datetime, UTC
import hmac
import json
import re

from .decision_records import _signature, canonical


def project(events, *, occurred=None, known=None):
    entities = {}
    for e in events:
        if (
            known is not None
            and e["known"] > known
            or occurred is not None
            and e["occurred"] > occurred
        ):
            continue
        op, ref, value = e["operation"], e["ref"], e["value"]
        if op == "bind":
            entities[ref] = dict(
                name=value, kind=e["kind"], links=[], aliases=[], plans={}
            )
        elif op in ("withdraw", "delete"):
            entities.pop(ref, None)
            for item in entities.values():
                if ref in item["links"]:
                    item["links"].remove(ref)
        elif ref in entities:
            item = entities[ref]
            if op == "correct":
                item["name"] = value
            elif op == "link" and value in entities:
                item["links"].append(value)
            elif op == "unlink" and value in item["links"]:
                item["links"].remove(value)
            elif op == "attach":
                item["plans"][value["id"]] = dict(value)
            elif op == "detach":
                item["plans"].pop(value, None)
            elif op == "alias":
                item["aliases"].append(value)
            elif op == "baseline":
                item["baseline"] = value
            elif op == "observe" and "act" in item and "predict" in item:
                item.update(
                    observed=value,
                    error=value - item["predict"],
                    absolute_error=abs(value - item["predict"]),
                )
                if "baseline" in item:
                    item["baseline_error"] = abs(value - item["baseline"])
                    item["absolute_gain"] = (
                        item["baseline_error"] - item["absolute_error"]
                    )
                item["candidate"] = dict(
                    kind="review_method" if item["absolute_error"] else "none",
                    automatic_update=False,
                )
            elif op in ("predict", "act", "complete"):
                item[op] = value
    return entities


def journal(
    store,
    epoch,
    revision,
    operation,
    ref,
    value,
    *,
    confirmed,
    occurred=None,
    backup=None,
    kind="task",
    plan_id=None,
    plan_revision=None,
):
    if confirmed is not True:
        raise PermissionError("explicit confirmation required")
    if kind not in (
        "task",
        "goal",
        "plan",
        "person",
        "resource",
        "account",
        "event",
        "decision",
        "observation",
    ):
        raise ValueError("entity type")
    with store._authorized(epoch, write=True) as (db, key):
        store._content(db, write=True, create=True)
        db.execute(
            "CREATE TABLE IF NOT EXISTS main.entity_head (id INTEGER PRIMARY KEY, signature TEXT)"
        )
        db.execute(
            "CREATE TABLE IF NOT EXISTS personal.entity_log (id INTEGER PRIMARY KEY, payload TEXT)"
        )
        head = db.execute(
            "SELECT signature FROM main.entity_head WHERE id=1"
        ).fetchone()
        row = db.execute(
            "SELECT payload FROM personal.entity_log WHERE id=1"
        ).fetchone()
        if operation == "restore":
            if row or not head or not backup:
                raise ValueError("only restore missing content")
            row = (canonical(backup),)
        if (
            bool(head) != bool(row)
            or head
            and not hmac.compare_digest(head[0], _signature(row[0], key))
        ):
            raise ValueError("missing or corrupted history")
        events = json.loads(row[0]) if row else []
        current = project(events)
        if operation == "review":
            from .decision_review import history
            from .event_graph import journal_view
            from hashlib import sha256
            report = history(events)
            generation = int(sha256(epoch.encode()).hexdigest(), 16)
            return dict(report, revision=len(events), dependency_view=journal_view(report["events"], generation))
        if operation not in ("read", "restore", "export"):
            if type(revision) is not int or revision != len(events) or revision >= 1000:
                raise ValueError("stale version or event limit")
            if not re.fullmatch(r"[A-Za-z0-9_-]{1,64}", ref):
                raise ValueError("identity")
            if operation == "bind":
                if any(e["ref"] == ref for e in events):
                    raise ValueError("retired or duplicate id")
            elif ref not in current and not (
                operation == "delete"
                and any(e["operation"] == "bind" and e["ref"] == ref for e in events)
            ):
                raise ValueError("unknown id")
            if operation in ("bind", "correct", "alias"):
                if not isinstance(value, str) or not value.strip() or len(value) > 64:
                    raise ValueError("name")
            elif operation == "attach":
                from .decision_query import replay_archive

                snapshot = store._get_record(db, plan_id)["snapshots"][-1]
                audit = snapshot.get("decision_query_audit")
                if (
                    not audit
                    or type(plan_revision) is not int
                    or snapshot["revision"] != plan_revision
                ):
                    raise ValueError("current trial revision required")
                replay_archive(audit, snapshot["state"]["question"])
                if value not in [o["id"] for o in snapshot["state"]["options"]]:
                    raise ValueError("unknown task")
                value = dict(id=plan_id, revision=plan_revision, option=value)
                if any(v["plans"].get(plan_id) == value for v in current.values()):
                    raise ValueError("already bound")
            elif operation == "detach":
                if value not in current[ref]["plans"]:
                    raise ValueError("plan not bound")
            elif operation in ("link", "unlink"):
                if not isinstance(value, str):
                    raise ValueError("link")
                if (
                    ref == value
                    or value not in current
                    or (value in current[ref]["links"]) != (operation == "unlink")
                ):
                    raise ValueError("invalid link")
            elif operation in ("predict", "act", "observe", "complete", "baseline"):
                item = current[ref]
                if operation == "baseline" and "act" in item:
                    raise ValueError("baseline must precede action")
                if (
                    type(value) is not int
                    or not 0 <= value <= 10**12
                    or operation in item
                ):
                    raise ValueError("measurement")
                if (
                    operation == "act"
                    and "predict" not in item
                    or operation == "observe"
                    and "act" not in item
                ):
                    raise ValueError("missing prior")
            elif operation == "delete" and value is None:
                # Tombstones preserve ordering and prevent reuse of the old id.
                for event in events:
                    if event["ref"] == ref or (
                        event["operation"] in ("link", "unlink")
                        and event["value"] == ref
                    ):
                        event.update(operation="redacted", value=None)
            elif operation != "withdraw" or value is not None:
                raise ValueError("operation")
            now = datetime.now(UTC).isoformat()
            if occurred is not None and operation in ("predict", "baseline"):
                raise ValueError("predictions must be prospective")
            if occurred is not None and datetime.fromisoformat(occurred).tzinfo is None:
                raise ValueError("timezone required")
            effective = (
                now
                if occurred is None
                else datetime.fromisoformat(occurred).astimezone(UTC).isoformat()
            )
            if (
                effective > now
                or operation in ("predict", "act", "observe")
                and any(
                    e["ref"] == ref
                    and e["operation"] in ("predict", "act", "baseline")
                    and e["occurred"] > effective
                    for e in events
                )
            ):
                raise ValueError("chronology")
            events.append(
                dict(
                    operation=operation,
                    ref=ref,
                    value=value,
                    kind=kind,
                    revision=revision + 1,
                    occurred=effective,
                    known=now,
                    confirmed=now,
                    recorded=now,
                )
            )
            current = project(events)
        if operation not in ("read", "export"):
            raw = canonical(events)
            db.execute("INSERT OR REPLACE INTO personal.entity_log VALUES(1,?)", (raw,))
            db.execute(
                "INSERT OR REPLACE INTO main.entity_head VALUES(1,?)",
                (_signature(raw, key),),
            )
        for item in current.values():
            for binding in item["plans"].values():
                try:
                    latest = store._get_record(db, binding["id"])["snapshots"][-1]
                    binding["current"] = latest["revision"] == binding["revision"]
                except KeyError:
                    binding["current"] = False
        result = [v["name"] for v in current.values()]
        if operation in ("predict", "act", "observe"):
            result = current[ref].get("error")
        return dict(
            version="cg08/1",
            revision=len(events),
            value=result,
            entities=current,
            authority="NONE",
            backup=events if operation == "export" else None,
        )
