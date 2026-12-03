"""Recompute an explicitly tracked funding-dependent schedule through both public entries."""

import argparse
import asyncio
from datetime import UTC, datetime
from decimal import Decimal
import json
from pathlib import Path

from evaluate_v07_public import bind
from verify_cg02_funding_schedule import OBSERVED, PAYMENT, RECEIPT, RULE, check_witness, digest, task
from verify_cr12_budget_edit_transport import assert_rejected
from verify_v14_runtime import authenticated_api, offline_cli


async def replay(client, *, sensitivity=False):
    today = datetime.now(UTC).date().isoformat()
    deadline = f"{PAYMENT}的付款截止日期为{OBSERVED}（含当天）。"
    state = await client.request("start", {"question": RULE})
    for text in (deadline, RECEIPT):
        state = await client.request("turn", {**bind(state), "text": text})
    event = {"id": "grant", "kind": "actual_income", "date": OBSERVED, "amount": "60", "source": RECEIPT}
    state = await client.request("update_resources", {**bind(state), "confirmed": True, "resources": {
        "as_of": today, "reserve": "10", "cash": {"currency": "CNY", "opening_balance": "30",
        "opening_date": "2024-02-01", "covered_through": today, "events": [event]},
    }})
    preview = state["semantic"]["funding_timing"]
    binding = {"task_id": "book", "task_label": "装订材料", "payment": PAYMENT, "cash_event_id": event["id"],
               **{key: preview[key] for key in ("candidate_id", "source_revision")}}
    plan = {"confirmed": True, "currency": "CNY", "minor_unit_digits": 2, "committed_minor": 1000,
            "calendar_start": today, "horizon": 4, "required_goals": 1, "fixed_slots": [0],
            "solver": "component_frontier", "tasks": [task("book", 4000, 0), task("submit", 2000, 1, ("book",))]}
    operation = "track_ledger_schedule"
    request = {"request": plan, "funding_dependency": binding}
    draft = (await client.request(operation, {**bind(state), **request}))["analysis"]
    assert draft["status"] == "NEEDS_CONFIRMATION" and draft["funding_dependency"]["selection"] == binding
    assert draft["authority"] == "NONE" and "witness" not in draft
    confirm = {"confirmed": True, "proposal_sha256": draft["proposal_sha256"]}
    await assert_rejected(client, operation, state, http_status=422, request=plan, **confirm,
                          funding_dependency={**binding, "task_id": "submit"})
    state = await client.request(operation, {**bind(state), **request, **confirm})
    stages, hashes, thresholds = [], [], []

    for actual_amount in ((None, "49.99", "50") if sensitivity else (None, "40", "70")):
        if actual_amount is not None:
            state = await client.request("record_cash_event", {**bind(state), "confirmed": True, "corrects": event["id"],
                                         "event": {**event, "amount": actual_amount}})
        tracking = state["tracked_schedule"]
        analysis = tracking["analysis"]
        evidence = analysis["funding_dependency"]
        assert tracking["status"] == "TRACKING" and tracking["authority"] == evidence["authority"] == "NONE"
        assert state["tracked_funding_task_ids"] == [binding["task_id"]]
        assert evidence["selection"] == binding and evidence["status"] == "DOES_NOT_APPLY"
        actual = actual_amount or event["amount"]
        assert evidence["ledger_receipt"]["event_sha256"] == digest({**event, "amount": actual, "refund_of": None})
        receipt_minor = int(Decimal(actual) * 100)
        budget = (30 - 10) * 100 + receipt_minor - plan["committed_minor"]
        cost = sum(definition["modes"][0]["cost"] for definition in plan["tasks"])
        assert analysis["budget_minor"] == budget
        if budget >= cost:
            assert analysis["status"] == "FEASIBLE" and check_witness(analysis, plan) == ["book", "submit"]
        else:
            assert analysis["status"] == "INFEASIBLE" and analysis["witness"] is None
            assert analysis["budget_adjustment_minor"] == cost - budget
        hashes.append(tracking["dependency_sha256"])
        stages.append({key: analysis[key] for key in ("status", "reason", "budget_minor", "witness")})
        if sensitivity:
            result = await client.request("funding_schedule_sensitivity", bind(state))
            assert result == await client.request("funding_schedule_sensitivity", bind(state))
            assert result["status"] == "EXACT" and result["authority"] == "NONE" and result["admission"] == "NOT_ADMITTED"
            assert result["threshold"] == {"minimum_schedule_cost_minor": "6000", "minimum_positive_receipt_minor": "5000"}
            assert result["current"]["status"] == analysis["status"] and result["current"]["receipt_minor"] == str(receipt_minor)
            assert result["without_receipt"]["status"] == "INFEASIBLE" and result["without_receipt"]["budget_minor"] == "1000"
            thresholds.append({key: result[key] for key in ("threshold", "current", "without_receipt")})
    assert len(set(hashes)) == len(hashes)

    revised = await client.request("turn", {**bind(state), "text": "到账依据变了，需要重新核对。"})
    pause = revised["tracked_schedule"]
    assert pause == {"status": "PAUSED", "authority": "NONE", "reason": "CURRENT_FUNDING_SOURCE_REQUIRED"}
    if sensitivity:
        paused = await client.request("funding_schedule_sensitivity", bind(revised))
        assert paused["status"] == "UNKNOWN" and paused["threshold"] is None
    await assert_rejected(client, "resume_ledger_schedule", revised, http_status=422)
    new_draft = (await client.request(operation, {**bind(revised), **request}))["analysis"]
    assert new_draft["status"] == "UNKNOWN" and "proposal_sha256" not in new_draft and "witness" not in new_draft
    unbound = (await client.request(operation, {**bind(revised), "request": plan}))["analysis"]
    assert unbound["reason"] == "FUNDING_TRACKING_SCOPE_REQUIRED" and "proposal_sha256" not in unbound
    text = ("接下来四天可以排程。第一天已占用。装订材料可以在第一到第四天安排，耗时一天，花费40元。"
            "交接可以在第一到第四天安排，耗时一天，花费20元，需要先完成装订材料。"
            "必须完成交接。另有未入账承诺支出10元。")
    language = (await client.request("ledger_schedule_language", {**bind(revised), "text": text, "track": True}))["analysis"]
    assert language["reason"] == unbound["reason"] and language["witness"] is None
    stopped = await client.request("stop_schedule_tracking", bind(revised))
    assert stopped["tracked_funding_task_ids"] == [binding["task_id"]] and "tracked_schedule" not in stopped
    released = await client.request("stop_schedule_tracking", {**bind(stopped), "release_funding_tasks": [binding["task_id"]]})
    fresh = (await client.request(operation, {**bind(released), "request": plan}))["analysis"]
    assert fresh["status"] == "NEEDS_CONFIRMATION" and "tracked_funding_task_ids" not in released
    await client.request("end", bind(released))
    result = {"cash_stages": stages, "new_source_hold": pause, "expired_draft": new_draft["reason"],
              "omitted_source_hold": unbound["reason"], "language_name_hold": language["reason"],
              "after_explicit_release": fresh["status"]}
    if sensitivity:
        result.update(thresholds=thresholds, sensitivity_after_source_pause=paused["reason"])
    return result


async def native(model, model_digest, *, sensitivity=False):
    async with authenticated_api(model, model_digest) as client:
        api = await replay(client, sensitivity=sensitivity)
    async with offline_cli(model, model_digest) as client:
        cli = await replay(client, sensitivity=sensitivity)
    assert api == cli
    result = {"authenticated_api": api, "offline_cli": cli}
    return {**result, "sha256": digest(result)}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("model", type=Path)
    parser.add_argument("sha256")
    parser.add_argument("--sensitivity", action="store_true")
    args = parser.parse_args()
    print(json.dumps(asyncio.run(native(args.model.resolve(), args.sha256, sensitivity=args.sensitivity)),
                     ensure_ascii=False, sort_keys=True, indent=2))
