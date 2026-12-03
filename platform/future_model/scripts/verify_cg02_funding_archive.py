"""Save and cold-restore a funding schedule with exact dated and cash inputs."""

import argparse
import asyncio
from datetime import UTC, datetime
from functools import partial
from hashlib import sha256
import json
from pathlib import Path

from evaluate_v07_public import bind
from verify_cg02_funding_schedule import OBSERVED, PAYMENT, RECEIPT, RULE, check_witness, digest, task
from verify_cg02_route_replacement_archive import archive_native
from verify_cr12_budget_edit_transport import assert_rejected


async def replay(client, *, save_epoch, shared=False):
    today = datetime.now(UTC).date().isoformat()
    due = f"{PAYMENT}的付款截止日期为{OBSERVED}（含当天）。"
    view = await client.request("start", {"question": RULE})
    for raw in (due, RECEIPT):
        view = await client.request("turn", {**bind(view), "text": raw})
    event = {"id": "grant", "kind": "actual_income", "amount": "60", "date": OBSERVED, "source": RECEIPT}
    view = await client.request("update_resources", {**bind(view), "confirmed": True, "resources": {
        "as_of": today, "reserve": "10", "cash": {"currency": "CNY", "opening_balance": "30",
        "opening_date": "2024-02-01", "covered_through": today, "events": [event]},
    }})
    preview = view["semantic"]["funding_timing"]
    funding = {"task_id": "book", "task_label": "装订材料", "payment": PAYMENT, "cash_event_id": event["id"],
               **{key: preview[key] for key in ("candidate_id", "source_revision")}}
    plan = {"confirmed": True, "currency": "CNY", "minor_unit_digits": 2, "committed_minor": 1000,
            "calendar_start": today, "horizon": 4, "required_goals": 1, "fixed_slots": [0],
            "solver": "component_frontier", "tasks": [task("book", 4000, 0), task("submit", 2000, 1, ("book",))]}
    if shared:
        funding["additional_tasks"] = [{"task_id": "reserve", "task_label": "预付押金"}]
        plan.update(required_goals=3, tasks=[task("book", 3500, 0), task("submit", 1500, 1, ("book",)),
                                             task("reserve", 1000, 2)])
    operation = "track_ledger_schedule"
    request = {"request": plan, "funding_dependency": funding}
    draft = (await client.request(operation, {**bind(view), **request}))["analysis"]
    view = await client.request(operation, {**bind(view), **request, "confirmed": True,
                               "proposal_sha256": draft["proposal_sha256"]})
    assert view["analysis"] is None
    if shared:
        assert view["tracked_funding_task_ids"] == ["book", "reserve"]
    await assert_rejected(client, "save", view, http_status=403, epoch=save_epoch, save_confirmed=False)

    async def persist(current):
        saved = await client.request("save", {**bind(current), "epoch": save_epoch, "save_confirmed": True})
        assert saved["funding_schedule"]["authority"] == "NONE"
        assert saved["funding_schedule"]["scope"] == "SCHEDULE_ONLY" and saved["decision_id"] != current["state"]["decision_id"]
        assert saved["funding_schedule"]["result"]["status"] == current["tracked_schedule"]["analysis"]["status"]
        return saved

    original = await persist(view)
    assert original["revision"] == 1 and await persist(view) == original
    view = await client.request("record_cash_event", {**bind(view), "confirmed": True, "corrects": "grant",
                                "event": {**event, "amount": "40"}})
    final = await persist(view)
    assert final["decision_id"] == original["decision_id"] and final["revision"] == 2
    return final


def inspect(snapshots, *, shared=False):
    outcomes = []
    for snapshot, amount in zip(snapshots, (60, 40), strict=True):
        audit = snapshot["funding_schedule"]
        assert snapshot["analysis"] is None and snapshot["analysis_status"] == "RECOMPUTE_REQUIRED"
        assert audit["authority"] == "NONE" and audit["as_of"] == snapshot["resource_state"]["as_of"]
        role_sources = {item["revision"]: item for item in audit["source_turns"]}
        funding = audit["result"]["funding_dependency"]
        assert funding["status"] == "DOES_NOT_APPLY" and "candidate_id" not in audit["selection"]
        assert audit["version"] == ("1.1.0" if shared else "1.0.0") and funding["selection"] == audit["selection"]
        for source in funding["sources"].values():
            item = role_sources[source["revision"]]
            digest = sha256(item["text"].encode()).hexdigest()
            first, last = (source["source"]["span"][key] for key in ("start", "end"))
            assert digest == item["raw_sha256"] == source["raw_sha256"]
            assert item["text"][first:last] == source["source"]["source"]
        result = audit["result"]
        budget = (30 + amount - 10 - 10) * 100
        assert result["budget_minor"] == budget
        if amount == 60:
            expected = {"book", "submit", "reserve"} if shared else {"book", "submit"}
            assert set(check_witness(result, audit["request"])) == expected
        else:
            assert result["witness"] is None and result["budget_adjustment_minor"] == 6000 - budget
        outcomes.append({"revision": snapshot["revision"], "task": audit["selection"]["task_id"], "budget": budget,
                         "determination": result["status"], "witness": result["witness"],
                         "sources": funding["sources"], "cash_receipt": funding["ledger_receipt"],
                         "analysis_status": snapshot["analysis_status"], "authority": audit["authority"], "scope": audit["scope"]})
        if shared:
            assert audit["selection"]["additional_tasks"] == [{"task_id": "reserve", "task_label": "预付押金"}]
            assert result["applied_event_ids"] == ["grant"]
            outcomes[-1]["additional_tasks"] = audit["selection"]["additional_tasks"]
    return outcomes


async def replay_independent(client, *, save_epoch):
    today = datetime.now(UTC).date().isoformat()
    other_payment = "「芷川器材」的押金"
    other_rule = f"{other_payment}要靠「松林资助」这笔补助。没到账就付不起。"
    other_receipt = f"我在{OBSERVED}收到了「松林资助」。"
    due = f"{PAYMENT}的付款截止日期为{OBSERVED}（含当天）。"
    other_due = f"{other_payment}的付款截止日期为{OBSERVED}（不含当天）。"
    state = await client.request("start", {"question": "我需要安排本月的两项付款。"})
    state = await client.request("turn", {**bind(state), "text": RULE + due + RECEIPT + other_rule + other_due + other_receipt})
    events = [{"id": key, "kind": "actual_income", "date": OBSERVED, "amount": amount, "source": text}
              for key, amount, text in (("grant", "60", RECEIPT), ("grant-two", "75", other_receipt))]
    state = await client.request("update_resources", {**bind(state), "confirmed": True, "resources": {
        "as_of": today, "reserve": "10", "cash": {"currency": "CNY", "opening_balance": "30",
        "opening_date": "2024-02-01", "covered_through": today, "events": events},
    }})
    groups = {item["deadline"]["payment"]["source"]: item for item in state["semantic"]["funding_timing_candidates"]}
    bindings = []
    for payment, event, task_id in zip((PAYMENT, other_payment), events, ("book", "deposit"), strict=True):
        binding = {key: groups[payment][key] for key in ("candidate_id", "source_revision")}
        bindings.append({**binding, "task_id": task_id, "payment": payment, "cash_event_id": event["id"]})
    plan = {"confirmed": True, "currency": "CNY", "minor_unit_digits": 2, "committed_minor": 1000,
            "calendar_start": today, "horizon": 4, "required_goals": 3, "fixed_slots": [0],
            "solver": "component_frontier", "tasks": [task("book", 4000, 1), task("deposit", 2000, 2), task("backup", 10000, 2)]}
    operation = "track_ledger_schedule"
    draft = (await client.request(operation, {**bind(state), "request": plan, "funding_dependencies": bindings}))["analysis"]
    assert draft["status"] == "NEEDS_CONFIRMATION" and "witness" not in draft
    state = await client.request(operation, {**bind(state), "request": plan, "funding_dependencies": bindings,
                                   "confirmed": True, "proposal_sha256": draft["proposal_sha256"]})

    saved = None
    for revision, correction in enumerate((None, (0, "50"), (1, "85")), 1):
        if correction:
            index, amount = correction
            event = {**events[index], "amount": amount}
            state = await client.request("record_cash_event", {**bind(state), "confirmed": True,
                                                               "corrects": event["id"], "event": event})
        assert state["tracked_funding_task_ids"] == ["book", "deposit"]
        current = await client.request("save", {**bind(state), "epoch": save_epoch, "save_confirmed": True})
        assert current["revision"] == revision and (saved is None or saved["decision_id"] == current["decision_id"])
        saved = current
    paused = await client.request("turn", {**bind(state), "text": "之前的到账需要重新核对。"})
    assert paused["tracked_schedule"]["reason"] == "CURRENT_FUNDING_SOURCE_REQUIRED"
    await assert_rejected(client, "save", paused, http_status=422, epoch=save_epoch, save_confirmed=True)
    return saved


def inspect_independent(snapshots):
    outcomes = []
    for snapshot, (first, second) in zip(snapshots, ((60, 75), (50, 75), (50, 85)), strict=True):
        audit = snapshot["funding_schedule"]
        assert (audit["version"], audit["scope"], audit["authority"]) == ("1.2.0", "SCHEDULE_ONLY", "NONE")
        assert snapshot["analysis_status"] == "RECOMPUTE_REQUIRED" and snapshot["analysis"] is None
        [turn] = audit["source_turns"]
        assert "我需要安排本月的两项付款" not in turn["text"]
        result = audit["result"]
        assert result["budget_minor"] == (10 + first + second) * 100
        assert [item["status"] for item in result["funding_dependencies"]] == ["DOES_NOT_APPLY", "APPLIES"]
        events = {item["id"]: item for item in snapshot["resource_state"]["cash"]["events"]}
        digests = []
        for selection, proof in zip(audit["selections"], result["funding_dependencies"], strict=True):
            assert "candidate_id" not in selection and proof["selection"] == selection
            assert all(role["raw_sha256"] == turn["raw_sha256"] for role in proof["sources"].values())
            ledger = proof["ledger_receipt"]
            assert ledger["event_id"] == selection["cash_event_id"]
            assert ledger["event_sha256"] == digest(events[ledger["event_id"]])
            digests.append(ledger["event_sha256"])
        if result["budget_minor"] >= 14000:
            assert set(check_witness(result, audit["request"])) == {"book", "backup"}
        else:
            assert result["witness"] is None and result["budget_adjustment_minor"] == 500
        outcomes.append({"revision": snapshot["revision"], "status": result["status"], "budget_minor": result["budget_minor"],
                         "witness": result["witness"], "event_sha256": digests, "analysis_status": snapshot["analysis_status"]})
    assert outcomes[0]["event_sha256"][1] == outcomes[1]["event_sha256"][1] != outcomes[2]["event_sha256"][1]
    assert outcomes[0]["event_sha256"][0] != outcomes[1]["event_sha256"][0] == outcomes[2]["event_sha256"][0]
    return outcomes


async def native(model, model_digest, *, shared=False, independent=False):
    if independent:
        return await archive_native(model, model_digest, run_replay=replay_independent, version="1.15.0",
                                    coverage="independent_funding_schedule", inspect=inspect_independent)
    version, coverage = ("1.14.0", "shared_funding_schedule") if shared else ("1.13.0", "funding_schedule")
    return await archive_native(model, model_digest, run_replay=partial(replay, shared=shared), version=version,
                                coverage=coverage, inspect=partial(inspect, shared=shared))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("model", type=Path)
    parser.add_argument("sha256")
    grouping = parser.add_mutually_exclusive_group()
    grouping.add_argument("--shared", action="store_true")
    grouping.add_argument("--independent", action="store_true")
    args = parser.parse_args()
    print(json.dumps(asyncio.run(native(args.model.resolve(), args.sha256, shared=args.shared, independent=args.independent)),
                     ensure_ascii=False, sort_keys=True, indent=2))
