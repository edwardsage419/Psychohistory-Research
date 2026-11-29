"""Replay the candidate readback and automatically updated schedule on local transports."""
import argparse
import asyncio
from datetime import UTC, datetime
import json
from pathlib import Path

from evaluate_v07_public import bind
from verify_v14_runtime import TEXT, authenticated_api, offline_cli

QUESTION = "借展人说，若有人值夜，展期内竹影厅的回运费大概要三百元。"


async def replay(transport, model, digest):
    async with transport(model, digest) as client:
        view = await client.request("start", {"question": QUESTION})
        [parser] = [item for item in view["semantic"]["turns"][-1]["alternative_parses"]
                    if item["key"] == "sequence_zh@0.15.0"]
        [reading] = parser["candidates"]
        scopes = {item["kind"]: item["source"] for item in reading["scopes"]}
        assert scopes == {"speaker": "借展人", "guard": "若有人值夜", "time": "展期内", "uncertainty": "大概"}
        assert parser["authority"] == "NONE" and reading["kind"] == "none" and view["analysis"] is None
        assert not any(item["status"] == "USER_CONFIRMED" for item in view["claims"])
        assert view["knowledge"]["authority"] == "NONE"

        today = datetime.now(UTC).date().isoformat()
        view = await client.request("update_resources", {**bind(view), "confirmed": True, "resources": {
            "as_of": today, "reserve": "20", "cash": {"currency": "CNY", "opening_balance": "80",
                "opening_date": today, "covered_through": today, "events": []}}})
        request = {**bind(view), "text": TEXT, "track": True}
        draft = (await client.request("ledger_schedule_language", request))["analysis"]
        assert draft["status"] == "NEEDS_CONFIRMATION"
        view = await client.request("ledger_schedule_language", {**request, "confirmed": True,
                                    "proposal_sha256": draft["proposal_sha256"]})
        receipts = [view["tracked_schedule"]["analysis"]]
        event = {"id": "separate-expense", "kind": "actual_expense", "amount": "10", "date": today,
                 "source": "计划外支出，已经付款"}
        view = await client.request("record_cash_event", {**bind(view), "confirmed": True,
                                    "outside_tracked_schedule": True, "event": event})
        receipts.append(view["tracked_schedule"]["analysis"])
        view = await client.request("record_cash_event", {**bind(view), "confirmed": True,
                                    "outside_tracked_schedule": True, "corrects": event["id"],
                                    "event": {**event, "amount": "4"}})
        receipts.append(view["tracked_schedule"]["analysis"])
        assert [item["status"] for item in receipts] == ["FEASIBLE", "INFEASIBLE", "FEASIBLE"]
        assert [item["budget_minor"] for item in receipts] == [6000, 5000, 5600]
        assert receipts[1]["budget_adjustment_minor"] == 500
        view = await client.request("record_cash_event", {**bind(view), "confirmed": True,
                                    "event": {**event, "id": "unclassified-expense"}})
        paused = view["tracked_schedule"]
        assert paused["status"] == "PAUSED" and "analysis" not in paused
        view = await client.request("stop_schedule_tracking", bind(view))
        assert "tracked_schedule" not in view
        await client.request("end", bind(view))
        return {"scope_readback": scopes, "schedule_status": [r["status"] for r in receipts],
                "budget_minor": [r["budget_minor"] for r in receipts], "cash_shortfall_minor": 500,
                "unqualified_cash_change": paused["reason"], "knowledge_authority": "NONE"}


async def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("model", type=Path)
    parser.add_argument("sha256")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    results = {transport.__name__: await replay(transport, args.model.resolve(), args.sha256)
               for transport in (authenticated_api, offline_cli)}
    assert results["authenticated_api"] == results["offline_cli"]
    args.output.write_text(json.dumps(results, ensure_ascii=False, indent=2) + "\n")
    print("Authenticated API and socket-denied CLI agree on scope readback and schedule recomputation.")


if __name__ == "__main__":
    asyncio.run(main())
