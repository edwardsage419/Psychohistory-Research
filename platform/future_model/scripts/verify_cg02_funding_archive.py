"""Save and cold-restore a funding schedule with exact dated and cash inputs."""

import argparse
import asyncio
from datetime import UTC, datetime
from hashlib import sha256
import json
from pathlib import Path

from evaluate_v07_public import bind
from verify_cg02_funding_schedule import OBSERVED, PAYMENT, RECEIPT, RULE, check_witness, task
from verify_cg02_route_replacement_archive import archive_native
from verify_cr12_budget_edit_transport import assert_rejected


async def replay(client, *, save_epoch):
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
    operation = "track_ledger_schedule"
    request = {"request": plan, "funding_dependency": funding}
    draft = (await client.request(operation, {**bind(view), **request}))["analysis"]
    view = await client.request(operation, {**bind(view), **request, "confirmed": True,
                               "proposal_sha256": draft["proposal_sha256"]})
    assert view["analysis"] is None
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


def inspect(snapshots):
    outcomes = []
    for snapshot, amount in zip(snapshots, (60, 40), strict=True):
        audit = snapshot["funding_schedule"]
        assert snapshot["analysis"] is None and snapshot["analysis_status"] == "RECOMPUTE_REQUIRED"
        assert audit["authority"] == "NONE" and audit["as_of"] == snapshot["resource_state"]["as_of"]
        role_sources = {item["revision"]: item for item in audit["source_turns"]}
        funding = audit["result"]["funding_dependency"]
        assert funding["status"] == "DOES_NOT_APPLY" and "candidate_id" not in audit["selection"]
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
            assert check_witness(result, audit["request"]) == ["book", "submit"]
        else:
            assert result["witness"] is None and result["budget_adjustment_minor"] == 6000 - budget
        outcomes.append({"revision": snapshot["revision"], "task": audit["selection"]["task_id"], "budget": budget,
                         "determination": result["status"], "witness": result["witness"],
                         "sources": funding["sources"], "cash_receipt": funding["ledger_receipt"],
                         "analysis_status": snapshot["analysis_status"], "authority": audit["authority"], "scope": audit["scope"]})
    return outcomes


async def native(model, digest):
    return await archive_native(model, digest, run_replay=replay, version="1.13.0", coverage="funding_schedule", inspect=inspect)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("model", type=Path)
    parser.add_argument("sha256")
    args = parser.parse_args()
    print(json.dumps(asyncio.run(native(args.model.resolve(), args.sha256)), ensure_ascii=False, sort_keys=True, indent=2))
