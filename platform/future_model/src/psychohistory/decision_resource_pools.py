"""Validate and project exact capacity and demand in the same resource window."""

from collections import defaultdict
from datetime import date
from decimal import Decimal
from hashlib import sha256
import re

from pydantic import ValidationError

from .decision_availability import resource_field
from .decision_evidence import ClaimInput, ResourceWindow
from .decision_language import _SENTENCE_ENDS, _parts
from .decision_semantics import occurrence, source_anchor
from .decision_state import Constraint, Quantity


_ROLES = {"availability": "resource_capacity", "resource_demand": "resource_demand"}
_CONFIRMED = {"USER_CONFIRMED", "EXTERNALLY_VERIFIED"}
_RETIRED = {"SUPERSEDED", "OBSOLETE", "WITHDRAWN", "DISMISSED"}
RESOURCE_POOL_PREFIX = "talk-resource-pool-"
_POOL_RETRACTION = re.compile(r"(?:刚才的?|前面的?|这条|那条)?(?P<period>本(?:月|周|星期|礼拜))?"
                              r"(?P<resource>[\u4e00-\u9fff]{1,12}?)(?:额度|余量|上限|容量)")


def _window_claim(frame, reading, role, text, raw, day, metadata):
    period = reading["period"]
    if period["cycle"] not in {"week", "month"} or not period["anchor"]["source"].startswith("本"):
        return None
    span = frame["span"]
    source = frame["source"]
    start = span["start"]
    digest = raw["raw_sha256"]
    if text[start:span["end"]] != source or source_anchor(source, start, digest)["id"] != frame["id"]:
        return None
    window = ResourceWindow(resource=reading["resource"]["source"], cycle=period["cycle"], source_day=day,
                            period=period["anchor"])
    amount = reading["amount"]
    unit = amount["unit"]
    value = amount["lower"] if amount["kind"] == "scalar" else f'{amount["lower"]}..{amount["upper"]}'
    proof = {"anchor": source_anchor(source, start, digest), "revision": raw["revision"], "raw_sha256": digest}
    details = {**metadata, "resource_window": window.model_dump(mode="json"), "source_proof": proof}
    if distribution := reading.get("distribution"):
        for key in ("group", "count_anchor", "quantity"):
            anchor = distribution[key]
            lower, upper = anchor["span"]["start"], anchor["span"]["end"]
            if not 0 <= lower < upper <= len(text) or text[lower:upper] != anchor["source"]:
                return None
        details["distribution"] = {**distribution, "group": {**proof, "anchor": distribution["group"]}}
    return {"field": resource_field(window.resource, unit, window.horizon()), "value": value, "unit": unit,
            "kind": "fact", "role": role, "subject": frame["subject"], "source": source,
            "metadata": details}


def _collect_window_claims(text, turn, labels, source_day, metadata):
    raw = turn["raw_turn"]
    found = []
    for frame in turn.get("frames", ()):
        if frame["subject"] and frame["subject"] not in labels:
            continue
        for key, role in _ROLES.items():
            if (reading := frame.get(key)) and (claim := _window_claim(
                frame, reading, role, text, raw, source_day, metadata,
            )):
                found.append(claim)
    return found


def _complete_resource_text(text, turn, claims):
    accepted = {(claim["source"], claim["metadata"]["source_proof"]["anchor"]["span"]["start"]) for claim in claims}
    accepted.update((item["declaration"]["source"], 0) for item in turn.get("option_declarations", ())
                    if item["declaration"]["span"]["start"] == 0)
    return set(_parts(text, _SENTENCE_ENDS, protect_groups=True)) == accepted


def resource_pool_drafts(text, turn, options, prior_claims, source_day, metadata, previous=None):
    labels = {option["label"] for option in options}
    found = _collect_window_claims(text, turn, labels, source_day, metadata)
    if not found:
        return [], []
    turn["resource_source_day"] = source_day.isoformat()
    new_fields = {claim["field"] for claim in found}
    previous_drafts = []
    if previous is not None and _complete_resource_text(text, turn, found):
        old_text, old_turn = previous
        old_raw, raw = old_turn["raw_turn"], turn["raw_turn"]
        if (old_raw["revision"] < raw["revision"] and old_raw["session_instance"] == raw["session_instance"]
                and old_raw["authority_generation"] == raw["authority_generation"]
                and sha256(old_text.encode()).hexdigest() == old_raw["raw_sha256"]):
            old_day = date.fromisoformat(old_turn["resource_source_day"])
            earlier = _collect_window_claims(old_text, old_turn, labels, old_day, metadata)
            if _complete_resource_text(old_text, old_turn, earlier):
                proofs = [(item.get("metadata") or {}).get("source_proof") for item in prior_claims]
                previous_drafts = [item for item in earlier
                                   if item["field"] in new_fields and item["metadata"]["source_proof"] not in proofs]

    declared = defaultdict(set)
    for claim in (*found, *previous_drafts, *prior_claims):
        window = (claim.get("metadata") or {}).get("resource_window")
        if window is not None and claim.get("status") not in _RETIRED:
            declared[claim["field"]].add(claim.get("role", claim["kind"]))
    paired = {scope for scope, roles in declared.items() if set(_ROLES.values()) <= roles}
    older = _qualify_pool_drafts(previous_drafts, paired, previous[1]) if previous_drafts else []
    return older, _qualify_pool_drafts(found, paired, turn)


def _qualify_pool_drafts(found, paired, turn):
    proposals = []
    for claim in found:
        if claim["field"] not in paired:
            continue
        try:
            ClaimInput.model_validate(claim)
        except ValidationError:
            proof = claim["metadata"]["source_proof"]
            turn.setdefault("invalid_resource_inputs", []).append({
                "field": claim["field"], "subject": claim["subject"], "unit": claim["unit"],
                "window": claim["metadata"]["resource_window"], "span": proof["anchor"]["span"],
            })
            if claim["role"] == "resource_capacity":
                invalid = resource_pool_blocker(claim, "VERIFY_BOUND")
                turn["obligations"].append(invalid)
                turn["unknowns"].append(invalid)
            continue
        if claim["role"] == "resource_capacity":
            span = claim["metadata"]["source_proof"]["anchor"]["span"]
            for key in ("obligations", "unknowns"):
                turn[key] = [row for row in turn[key] if (row["field"], row["span"]) !=
                             ("collective_resource_capacity", span)]
            fingerprint = {**claim, "kind": claim["role"]}
            turn["obligations"].append(occurrence(claim["source"], span["start"], field=claim["field"], subject="",
                                                  hard=True, operator="<=", matches=[fingerprint]))
        proposals.append(claim)
    return proposals


def bind_resource_pool_retractions(text, turn, claims, today):
    capacities = [item for item in claims if item["kind"] == "resource_capacity"
                  and item["confirmed_at"] and item["status"] not in _RETIRED]
    if not capacities:
        return
    frames = {frame["id"]: frame for frame in turn.get("frames", ())}
    permitted = {(frame["source"], frame["span"]["start"]) for frame in frames.values()
                 if frame.get("availability") or frame.get("resource_demand")}
    sentences = set(_parts(text, _SENTENCE_ENDS, protect_groups=True))
    for edit in turn.get("edits", ()):
        target, marker = edit["target"], edit["marker"]["span"]
        frame = frames.get(target["id"])
        start, end = target["span"]["start"], target["span"]["end"]
        if (edit["operation"] != "retract" or frame is None or frame["epistemic"] != "ASSERTED"
                or frame["actor"] or frame["subject"] or frame["guard"] or frame["scope"]
                or text[start:marker["start"]] not in {"我", "本人"}
                or (target["source"], start) not in sentences
                or not sentences <= permitted | {(target["source"], start)}):
            continue
        description = _POOL_RETRACTION.fullmatch(text[marker["end"]:end])
        if description is None:
            continue
        possible = []
        for cap in capacities:
            window = ResourceWindow.model_validate(cap["metadata"]["resource_window"])
            period = description["period"]
            if (window.resource == description["resource"] and current_resource_horizon(window.horizon(), today)
                    and (period is None or window.cycle == ("month" if period == "本月" else "week"))):
                possible.append(cap["id"])
        if possible:
            edit["challenged_claim_ids"] = possible
            if len(possible) == 1:
                edit.update(status="PROPOSED_TARGET", prior_claim_ids=possible, requires="withdraw_evidence")
            else:
                edit.update(status="AMBIGUOUS_TARGET", possible_claims=possible, needs_target=True)


def resource_pool_blocker(claim, reason="VERIFY_PERIOD"):
    anchor = claim["metadata"]["source_proof"]["anchor"]
    return occurrence(claim["source"], anchor["span"]["start"], field=claim["field"], subject="",
                      hard=True, operator="<=", reason=reason)


def current_resource_horizon(horizon, today):
    if horizon is None:
        return False
    lower, upper = map(date.fromisoformat, horizon.split("/"))
    return lower <= today < upper


def _confirmed_amount(evidence, after=0):
    confirmed = [item for item in evidence if item["status"] in _CONFIRMED and item["source_revision"] > after]
    amounts = set()
    for item in evidence:
        low, _, high = item["value"].partition("..")
        amounts.add((Decimal(low), Decimal(high or low)))
    return max(confirmed, key=lambda claim: claim["source_revision"]) if confirmed and len(amounts) == 1 else None


def project_resource_pools(claims, options, today, turns):
    invalid = defaultdict(list)
    for turn in turns:
        for record in turn.get("invalid_resource_inputs", ()):
            invalid[record["field"], record["subject"]].append((turn["raw_turn"]["revision"], record))
    pending = {key: max(rev for rev, _ in entries) for key, entries in invalid.items()}
    pools = defaultdict(list)
    for claim in claims:
        if (claim.get("metadata") or {}).get("resource_window") and claim["status"] not in _RETIRED:
            pools[claim["field"]].append(claim)
    constraints, blockers, retired = [], [], []
    current_scopes = {}
    expired = []
    for field, evidence in pools.items():
        capacities = [item for item in evidence if item["kind"] == "resource_capacity"]
        if not capacities:
            continue
        origin = capacities[0]
        window = ResourceWindow.model_validate(origin["metadata"]["resource_window"])
        horizon = window.horizon()
        scope = window.resource, origin["unit"], window.cycle
        if not current_resource_horizon(horizon, today):
            expired.append((scope, capacities))
            continue
        cap = _confirmed_amount(capacities, pending.get((field, ""), 0))
        if cap is None:
            confirmed = next((item for item in capacities if item["confirmed_at"]), None)
            if confirmed:
                blockers.append(resource_pool_blocker(confirmed, "VERIFY_BOUND"))
            continue
        current_scopes[scope] = max(cap["source_revision"], current_scopes.get(scope, 0))
        cutoff = Constraint(id=RESOURCE_POOL_PREFIX + sha256(field.encode()).hexdigest()[:24], label=scope[0],
                            unit=cap["unit"], horizon=horizon, threshold=cap["value"], operator="<=", source=cap["source"])
        demands = defaultdict(list)
        for item in evidence:
            if item["kind"] == "resource_demand":
                demands[item["subject"]].append(item)
        measurements = {}
        for option in options:
            label = option["label"]
            item = _confirmed_amount(demands[label], pending.get((field, label), 0))
            if item is None:
                continue
            low, _, high = item["value"].partition("..")
            measurements[option["id"]] = Quantity(lower=low, upper=high or low, unit=item["unit"],
                                                   horizon=horizon, kind="fact", source=item["source"])
        constraints.append((cutoff, measurements, cap))
    for scope, capacities in expired:
        if scope in current_scopes:
            for item in capacities:
                anchor = item["metadata"]["source_proof"]["anchor"]
                if item["source_revision"] < current_scopes[scope]:
                    retired.append((item["source_revision"], anchor["span"]))
        elif confirmed := next((item for item in capacities if item["confirmed_at"]), None):
            blockers.append(resource_pool_blocker(confirmed))
    for (_, subject), references in invalid.items():
        if subject:
            continue
        for revision, item in references:
            window = item["window"]
            if current_scopes.get((window["resource"], item["unit"], window["cycle"]), 0) > revision:
                retired.append((revision, item["span"]))
    return constraints, blockers, retired
