"""Reproduce exact ledger replanning through authenticated API and offline CLI."""

import argparse
import asyncio
from datetime import UTC, datetime
import hashlib
import json
from pathlib import Path

from evaluate_v07_public import bind
from verify_v14_runtime import authenticated_api, offline_cli


async def replay(client):
    today = datetime.now(UTC).date().isoformat()
    view = await client.request("start", {"question": "我想在两段独立的时间内完成准备和交付。"})
    view = await client.request("update_resources", {**bind(view), "confirmed": True, "resources": {
        "as_of": today, "reserve": "20", "cash": {"currency": "CNY", "opening_balance": "100",
            "opening_date": today, "covered_through": today, "events": []}}})
    request = {
        "confirmed": True, "currency": "CNY", "minor_unit_digits": 2, "committed_minor": 0,
        "solver": "component_frontier", "horizon": 5, "required_goals": 3, "calendar_start": today,
        "tasks": [
            {"id": "prepare", "modes": [{"id": "only", "release": 0, "deadline": 2, "duration": 1,
                                        "cost": 1500, "goals": 1}]},
            {"id": "deliver", "modes": [{"id": "only", "release": 3, "deadline": 5, "duration": 1,
                                        "cost": 1500, "goals": 2}]},
        ],
    }
    envelope = {**bind(view), "request": request}
    draft = (await client.request("track_ledger_schedule", envelope))["analysis"]
    assert draft["status"] == "NEEDS_CONFIRMATION" and "witness" not in draft
    assert draft["request"]["solver"] == "component_frontier"
    view = await client.request("track_ledger_schedule", {**envelope, "confirmed": True,
                                "proposal_sha256": draft["proposal_sha256"]})
    before = view["tracked_schedule"]
    paid = {"id": "extra", "kind": "actual_expense", "amount": "70", "date": today, "source": "虚构计划外付款"}
    view = await client.request("record_cash_event", {**bind(view), "confirmed": True, "event": paid,
                                "outside_tracked_schedule": True})
    reduced = view["tracked_schedule"]
    view = await client.request("record_cash_event", {**bind(view), "confirmed": True, "corrects": "extra",
                                "event": {**paid, "amount": "50"}, "outside_tracked_schedule": True})
    restored = view["tracked_schedule"]
    assert len({item["dependency_sha256"] for item in (before, reduced, restored)}) == 3
    stages = [item["analysis"] for item in (before, reduced, restored)]
    assert [item["optimizer"] for item in stages] == ["component_frontier@1.0.0"] * 3
    assert [item["budget_minor"] for item in stages] == [8000, 1000, 3000]
    assert [item["status"] for item in stages] == ["FEASIBLE", "INFEASIBLE", "FEASIBLE"]
    assert stages[1]["witness"] is None and stages[1]["reason"] == "INSUFFICIENT_BUDGET"
    assert stages[1]["budget_adjustment_minor"] == 2000
    witness = stages[0]["witness"]
    assert witness == stages[2]["witness"]
    assert witness["cost"] == 3000 and witness["covered_goals"] == 3
    assert [(p["task_id"], p["mode_id"], p["start"]) for p in witness["placements"]] == [
        ("prepare", "only", 0), ("deliver", "only", 3),
    ]
    view = await client.request("record_cash_event", {**bind(view), "confirmed": True,
                                "event": {**paid, "id": "unclassified"}})
    paused = view["tracked_schedule"]
    assert paused == {"status": "PAUSED", "reason": "CASH_SCOPE_REVIEW_REQUIRED", "authority": "NONE"}
    await client.request("end", bind(view))
    fields = ("status", "reason", "budget_minor", "budget_adjustment_minor", "optimizer", "witness")
    return {"confirmation_required": True, "distinct_dependencies": 3, "pause": paused,
            "stages": [{field: stage[field] for field in fields if field in stage} for stage in stages]}


async def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("model", type=Path)
    parser.add_argument("sha256")
    args = parser.parse_args()
    result = {}
    for transport in (authenticated_api, offline_cli):
        async with transport(args.model.resolve(), args.sha256) as client:
            result[transport.__name__] = await replay(client)
    assert result["authenticated_api"] == result["offline_cli"]
    canonical = json.dumps(result, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    print(json.dumps({"sha256": hashlib.sha256(canonical.encode()).hexdigest(), **result},
                     ensure_ascii=False, sort_keys=True, indent=2))


if __name__ == "__main__":
    asyncio.run(main())
