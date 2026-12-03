"""Recompute a source-bound funding gate, calendar witness, and cash revision on both public entries."""

import argparse
import asyncio
from datetime import UTC, date, datetime
from decimal import Decimal
from functools import partial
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


async def replay_groups(client, *, joint=False):
    today = datetime.now(UTC).date().isoformat()
    other_payment = "「芷川器材」的押金"
    other_rule = f"{other_payment}要靠「松林资助」这笔补助。没到账就付不起。"
    other_receipt = f"我在{OBSERVED}收到了「松林资助」。"
    deadline = f"{PAYMENT}的付款截止日期为{OBSERVED}（含当天）。"
    other_deadline = f"{other_payment}的付款截止日期为{OBSERVED}（不含当天）。"
    source = other_deadline + RECEIPT + other_rule + other_receipt + deadline + RULE
    initial = await client.request("start", {"question": source})
    expected = {"蓝桥助学": (PAYMENT, "grant", "DOES_NOT_APPLY"), "松林资助": (other_payment, "grant-two", "APPLIES")}
    events = [{"id": key, "kind": "actual_income", "date": OBSERVED, "amount": amount, "source": text}
              for key, amount, text in (("grant", "60", RECEIPT), ("grant-two", "75", other_receipt))]
    state = await client.request("update_resources", {**bind(initial), "confirmed": True, "resources": {
        "as_of": today, **({"reserve": "10"} if joint else {}), "cash": {
            "currency": "CNY", "opening_balance": "30" if joint else "10", "opening_date": "2024-02-01",
            "covered_through": today, "events": events,
        },
    }})
    groups = state["semantic"]["funding_timing_candidates"]
    assert len(groups) == 2 and len({group["candidate_id"] for group in groups}) == 2
    results, selectors = {}, {}
    for group in groups:
        name = group["rule"]["funding_name"]["source"]
        payment, event_id, timing = expected[name]
        selection = {key: group[key] for key in ("candidate_id", "source_revision")}
        operation = "evaluate_funding_consequence"
        await assert_rejected(client, operation, state, http_status=403, **selection)
        scope = {**selection, "confirmed": True}
        checked = await client.request(operation, {**bind(state), **scope, "cash_event_id": event_id})
        wrong_id = next(item["id"] for item in events if item["id"] != event_id)
        wrong = await client.request(operation, {**bind(state), **scope, "cash_event_id": wrong_id})
        assert (checked["authority"], checked["payment"], checked["status"]) == ("NONE", payment, timing)
        assert checked["ledger_receipt"]["event_id"] == event_id
        assert (wrong["status"], wrong["reason"]) == ("UNKNOWN", "RECEIPT_SOURCE_MISMATCH")
        roles = source_roles(checked["sources"], [(source, initial["revision"])] * 3)
        results[name] = {"payment": payment, "status": timing, "sources": roles, "wrong_receipt": wrong["reason"],
                         "event_sha256": checked["ledger_receipt"]["event_sha256"]}
        selectors[event_id] = scope

    joint_readback = None
    if joint:
        links = []
        for (payment, event_id, _), task_id in zip(expected.values(), ("book", "deposit"), strict=True):
            scope = selectors[event_id]
            links.append({"candidate_id": scope["candidate_id"], "source_revision": scope["source_revision"],
                          "task_id": task_id, "cash_event_id": event_id, "payment": payment})
        plan = {"confirmed": True, "currency": "CNY", "minor_unit_digits": 2, "committed_minor": 1000,
                "calendar_start": today, "horizon": 4, "required_goals": 3, "fixed_slots": [0],
                "solver": "component_frontier", "tasks": [task("book", 4000, 1), task("deposit", 2000, 2)]}

        async def evaluate(view):
            answer = await client.request(OPERATION, {**bind(view), "request": plan, "diagnose_budget": True,
                                                       "funding_dependencies": links})
            assert answer["authority"] == "NONE"
            analysis = answer["analysis"]
            assert analysis["applied_event_ids"] == ["grant", "grant-two"]
            assert [item["status"] for item in analysis["funding_dependencies"]] == ["DOES_NOT_APPLY", "APPLIES"]
            return analysis

        blocked = await evaluate(state)
        assert blocked["status"] == "INFEASIBLE" and blocked["witness"] is None
        plan["tasks"].append(task("backup", 10000, 2))
        feasible = await evaluate(state)
        assert feasible["budget_minor"] == 14500 and check_witness(feasible, plan) == ["book", "backup"]
        joint_readback = {"without_alternative": blocked["status"], "computed_cost_minor": feasible["witness"]["cost"],
                          "witness": feasible["witness"]}

    revised_event = {**events[0], "amount": "50"}
    revised = await client.request("record_cash_event", {**bind(state), "confirmed": True, "corrects": "grant",
                                                       "event": revised_event})
    after = {}
    for name, (_, event_id, timing) in expected.items():
        computed = await client.request(operation, {**bind(revised), **selectors[event_id], "cash_event_id": event_id})
        assert computed["status"] == timing
        after[name] = computed["ledger_receipt"]["event_sha256"]
    assert after["蓝桥助学"] == digest({**revised_event, "refund_of": None}) != results["蓝桥助学"]["event_sha256"]
    assert after["松林资助"] == results["松林资助"]["event_sha256"]

    if joint_readback is not None:
        short = await evaluate(revised)
        assert (short["status"], short["budget_minor"], short["budget_adjustment_minor"], short["witness"]) == (
            "INFEASIBLE", 13500, 500, None,
        )
        joint_readback.update(after_correction=short["status"], shortfall_minor=short["budget_adjustment_minor"])

    expired = await client.request("turn", {**bind(revised), "text": "刚才的到账内容都要重查。"})
    assert not expired["semantic"].get("funding_timing_candidates")
    for scope in selectors.values():
        await assert_rejected(client, operation, expired, http_status=422, **scope)
    await client.request("end", bind(expired))
    result = {"groups": results, "after_cash_revision": after, "expired_candidates": 0}
    if joint_readback is not None:
        result["joint_schedule"] = joint_readback
    return result


async def native(model, model_digest, *, groups=False, joint_groups=False):
    run = partial(replay_groups, joint=joint_groups) if groups or joint_groups else replay
    async with authenticated_api(model, model_digest) as client:
        api = await run(client)
    async with offline_cli(model, model_digest) as client:
        cli = await run(client)
    assert api == cli
    result = {"authenticated_api": api, "offline_cli": cli}
    return {**result, "sha256": digest(result)}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("model", type=Path)
    parser.add_argument("sha256")
    operations = parser.add_mutually_exclusive_group()
    operations.add_argument("--groups", action="store_true")
    operations.add_argument("--joint-groups", action="store_true")
    args = parser.parse_args()
    result = asyncio.run(native(args.model.resolve(), args.sha256, groups=args.groups, joint_groups=args.joint_groups))
    print(json.dumps(result, ensure_ascii=False, sort_keys=True, indent=2))
