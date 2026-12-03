"""Recompute a source-bound funding gate, calendar witness, and cash revision on both public entries."""

import argparse
import asyncio
from datetime import UTC, date, datetime
from decimal import Decimal
from hashlib import sha256
import json
from pathlib import Path

from evaluate_v07_public import bind
from verify_cg02_dated_eligibility import source_roles
from verify_cr12_budget_edit_transport import assert_rejected
from verify_v14_runtime import authenticated_api, offline_cli


OPERATION = "ledger_joint_schedule"
RULE = "「九榆学费」的首期款要靠「蓝桥助学」这笔补助。没到账就付不起。"
PAYMENT = "「九榆学费」的首期款"
OBSERVED = "2024-02-10"
RECEIPT = f"我在{OBSERVED}收到了「蓝桥助学」。"


def digest(value):
    return sha256(json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def task(identifier, cost, goal, predecessors=()):
    return {"id": identifier, "predecessors": list(predecessors), "modes": [
        {"id": "standard", "release": 0, "deadline": 4, "duration": 1, "cost": cost, "goals": goal},
    ]}


def check_witness(analysis, plan):
    definitions = {item["id"]: item for item in plan["tasks"]}
    busy = set(plan["fixed_slots"])
    completed = {}
    goals, cost = 0, 0
    for row in analysis["witness"]["placements"]:
        task_id, start, end = (row[key] for key in ("task_id", "start", "end"))
        definition = definitions[task_id]
        [mode] = definition["modes"]
        assert row["mode_id"] == mode["id"] and task_id not in completed
        assert mode["release"] <= start < end <= mode["deadline"] <= plan["horizon"]
        slots = set(range(start, end))
        assert len(slots) == mode["duration"] and not slots & busy
        assert all(completed[previous] <= start for previous in definition["predecessors"])
        busy.update(slots)
        completed[task_id] = end
        goals |= mode["goals"]
        cost += mode["cost"]
    assert goals & plan["required_goals"] == plan["required_goals"]
    assert cost == analysis["witness"]["cost"] <= analysis["budget_minor"]
    return list(completed)


async def replay(client):
    today = datetime.now(UTC).date().isoformat()
    event = {"id": "grant", "kind": "actual_income", "date": OBSERVED, "amount": "60", "source": RECEIPT}
    resources = {"as_of": today, "reserve": "10", "cash": {"currency": "CNY", "opening_balance": "30",
                 "opening_date": "2024-02-01", "covered_through": today,
                 "events": [event, {**event, "id": "estimate", "kind": "estimated_income"}]}}
    plan = {"confirmed": True, "currency": "CNY", "minor_unit_digits": 2, "committed_minor": 1000,
            "calendar_start": today, "horizon": 4, "required_goals": 1, "fixed_slots": [0],
            "solver": "component_frontier", "tasks": [task("book", 4000, 0), task("submit", 2000, 1, ("book",))]}
    alternative = {**plan, "tasks": [*plan["tasks"], task("backup", 6500, 1)]}
    output = {}

    for label, boundary in (("timely", "含当天"), ("late", "不含当天")):
        deadline = f"{PAYMENT}的付款截止日期为{OBSERVED}（{boundary}）。"
        first = await client.request("start", {"question": RULE})
        second = await client.request("turn", {**bind(first), "text": deadline})
        third = await client.request("turn", {**bind(second), "text": RECEIPT})
        view = await client.request("update_resources", {**bind(third), "confirmed": True, "resources": resources})
        preview = view["semantic"]["funding_timing"]
        link = {"task_id": "book", "payment": PAYMENT, "cash_event_id": "grant",
                **{key: preview[key] for key in ("candidate_id", "source_revision")}}

        async def evaluate(current, schedule, selector):
            result = await client.request(OPERATION, {**bind(current), "request": schedule,
                                          "funding_dependency": selector, "diagnose_budget": True})
            assert result["authority"] == "NONE" and result["revision"] == current["revision"]
            return result["dependency_sha256"], result["analysis"]

        old_hash, analysis = await evaluate(view, plan, link)
        funding = analysis["funding_dependency"]
        assert funding["selection"] == link and funding["authority"] == "NONE"
        role_order = ("rule", "deadline", "receipt")
        raw_sources = source_roles({role: funding["sources"][role] for role in role_order}, [
            (raw, turn["revision"]) for raw, turn in zip((RULE, deadline, RECEIPT), (first, second, third), strict=True)
        ])
        due, received = (date.fromisoformat(raw_sources[role]["day"]) for role in ("deadline", "receipt"))
        on_time = received <= due if funding["operator"] == "<=" else received < due
        assert on_time == (label == "timely")
        assert analysis["budget_minor"] == (Decimal("30") + Decimal("60") - Decimal("10") - Decimal("10")) * 100
        assert funding["ledger_receipt"]["event_sha256"] == digest({**event, "refund_of": None})
        assert analysis["applied_event_ids"] == ["grant"]
        output[label] = {"sources": raw_sources, "timing": funding["status"], "operator": funding["operator"],
                         "analysis": analysis["status"], "witness": analysis["witness"], "budget_minor": analysis["budget_minor"]}
        if on_time:
            assert analysis["status"] == "FEASIBLE" and check_witness(analysis, plan) == ["book", "submit"]
            _, estimate = await evaluate(view, plan, {**link, "cash_event_id": "estimate"})
            assert (estimate["status"], estimate["witness"]) == ("UNKNOWN", None)
            assert estimate["funding_dependency"]["reason"] == "ACTUAL_RECEIPT_REQUIRED"
            revised = await client.request("record_cash_event", {**bind(view), "confirmed": True, "corrects": "grant",
                                           "event": {**event, "amount": "40"}})
            await assert_rejected(client, OPERATION, view, http_status=422, request=plan, funding_dependency=link)
            new_hash, recomputed = await evaluate(revised, plan, link)
            assert old_hash != new_hash and recomputed["status"] == "INFEASIBLE" and recomputed["witness"] is None
            budget = (Decimal("30") + Decimal("40") - Decimal("10") - Decimal("10")) * 100
            assert recomputed["budget_minor"] == budget
            assert recomputed["budget_adjustment_minor"] == sum(item["modes"][0]["cost"] for item in plan["tasks"]) - budget
            changed = await client.request("turn", {**bind(revised), "text": "到账日期要重新核对。"})
            _, expired = await evaluate(changed, plan, link)
            assert expired["witness"] is None and expired["funding_dependency"]["reason"] == "CURRENT_FUNDING_SOURCE_REQUIRED"
            output["revision"] = {"budget_minor": recomputed["budget_minor"], "shortfall_minor": recomputed["budget_adjustment_minor"],
                                  "estimate_reason": estimate["funding_dependency"]["reason"],
                                  "stale_reason": expired["funding_dependency"]["reason"]}
            view = changed
        else:
            assert analysis["status"] == "INFEASIBLE" and analysis["witness"] is None
            _, backup = await evaluate(view, alternative, link)
            assert backup["status"] == "FEASIBLE" and check_witness(backup, alternative) == ["backup"]
            output[label]["alternative"] = backup["witness"]
            duplicated = {**resources, "cash": {**resources["cash"], "events": [
                *resources["cash"]["events"], {**event, "id": "duplicate"},
            ]}}
            view = await client.request("update_resources", {**bind(view), "confirmed": True, "resources": duplicated})
            expensive = {**plan, "tasks": [*plan["tasks"], task("backup", 10000, 1)]}
            _, ambiguous = await evaluate(view, expensive, {**link, "cash_event_id": "estimate"})
            assert ambiguous["reason"] == "AMBIGUOUS_RECEIPT_CASH_BASIS"
            assert ambiguous["status"] == "UNKNOWN" and ambiguous["witness"] is None and "budget_minor" not in ambiguous
            output[label]["duplicate_reason"] = ambiguous["reason"]
        await client.request("end", bind(view))
    return output


async def native(model, model_digest):
    async with authenticated_api(model, model_digest) as client:
        api = await replay(client)
    async with offline_cli(model, model_digest) as client:
        cli = await replay(client)
    assert api == cli
    result = {"authenticated_api": api, "offline_cli": cli}
    return {**result, "sha256": digest(result)}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("model", type=Path)
    parser.add_argument("sha256")
    args = parser.parse_args()
    result = asyncio.run(native(args.model.resolve(), args.sha256))
    print(json.dumps(result, ensure_ascii=False, sort_keys=True, indent=2))
