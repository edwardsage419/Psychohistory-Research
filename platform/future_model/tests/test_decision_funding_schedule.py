from copy import deepcopy
from datetime import UTC, datetime, timedelta

import pytest

from psychohistory.decision_conversation import ConversationHub
from psychohistory.decision_conversation_api import invoke


RULE = "「九榆学费」的首期款要靠「蓝桥助学」这笔补助。没到账就付不起。"
PAYMENT = "「九榆学费」的首期款"


def call(hub, operation, view=None, **fields):
    if view:
        fields.update({key: view[key] for key in ("session_id", "session_instance", "revision")})
    return invoke(hub, operation, fields, release=True)


@pytest.fixture
def scenario():
    def create(*, inclusive=True, opening_after_receipt=False, clock_shift=0):
        today = datetime.now(UTC).date()
        received_on = today - timedelta(days=2)
        cutoff = "含当天" if inclusive else "不含当天"
        deadline = f"{PAYMENT}的付款截止日期为{received_on}（{cutoff}）。"
        receipt = f"我在{received_on}收到了「蓝桥助学」。"
        hub = ConversationHub(clock=lambda: datetime.now(UTC) + timedelta(days=clock_shift))
        started = call(hub, "start", question=RULE + deadline + receipt)
        event = {"id": "grant", "kind": "actual_income", "date": str(received_on), "amount": "60", "source": receipt}
        opening = today if opening_after_receipt else received_on - timedelta(days=1)
        resources = {"as_of": str(today), "reserve": "10", "cash": {
            "currency": "CNY", "opening_balance": "30", "opening_date": str(opening), "covered_through": str(today),
            "events": [event, {**event, "id": "estimate", "kind": "estimated_income"}],
        }}
        view = call(hub, "update_resources", started, resources=resources, confirmed=True)
        timing = view["semantic"]["funding_timing"]
        link = {key: timing[key] for key in ("candidate_id", "source_revision")}
        link.update(task_id="pickup", cash_event_id="grant", payment=PAYMENT)
        plan = {"confirmed": True, "currency": "CNY", "minor_unit_digits": 2, "committed_minor": 1000,
                "calendar_start": str(today), "horizon": 4, "required_goals": 1, "fixed_slots": [0], "tasks": [
                    {"id": "pickup", "modes": [mode("book", cost=4000, goals=0)]},
                    {"id": "submit", "predecessors": ["pickup"], "modes": [mode("submit", cost=2000, goals=1)]},
                ]}
        return hub, view, plan, link, event
    return create


def mode(identifier, *, cost, goals):
    return {"id": identifier, "release": 0, "deadline": 4, "duration": 1, "cost": cost, "goals": goals}


def evaluate(hub, view, plan, link):
    return call(hub, "ledger_joint_schedule", view, request=plan, funding_dependency=link, diagnose_budget=True)


@pytest.mark.parametrize("optimizer", ["native", "component_frontier"])
def test_confirmed_funding_gate_uses_exact_cash_and_occupancy_then_recomputes(optimizer, scenario):
    hub, view, plan, link, event = scenario()
    plan["solver"] = optimizer
    checked = evaluate(hub, view, plan, link)
    result = checked["analysis"]
    assert result["status"] == "FEASIBLE" and result["budget_minor"] == 7000
    assert result["funding_dependency"]["status"] == "DOES_NOT_APPLY"
    assert result["funding_dependency"]["ledger_receipt"]["event_id"] == "grant"
    assert result["applied_event_ids"] == ["grant"]
    assert result["witness"]["cost"] == 6000
    assert [(p["task_id"], p["start"]) for p in result["witness"]["placements"]] == [("pickup", 1), ("submit", 2)]
    insufficient = call(hub, "record_cash_event", view, confirmed=True, corrects="grant", event={**event, "amount": "40"})
    with pytest.raises(ValueError):
        evaluate(hub, view, plan, link)
    recomputed = evaluate(hub, insufficient, plan, link)
    assert recomputed["dependency_sha256"] != checked["dependency_sha256"]
    revised = recomputed["analysis"]
    assert revised["funding_dependency"]["ledger_receipt"]["event_sha256"] != result["funding_dependency"]["ledger_receipt"]["event_sha256"]
    assert (revised["status"], revised["reason"], revised["budget_adjustment_minor"], revised["witness"]) == (
        "INFEASIBLE", "INSUFFICIENT_BUDGET", 1000, None,
    )


def test_late_gate_disables_dependency_chain_but_preserves_alternative(scenario):
    hub, view, plan, link, _ = scenario(inclusive=False)
    blocked = evaluate(hub, view, plan, link)["analysis"]
    assert (blocked["status"], blocked["witness"], blocked["funding_dependency"]["status"]) == ("INFEASIBLE", None, "APPLIES")
    plan["tasks"].append({"id": "alternative", "modes": [mode("backup", cost=6500, goals=1)]})
    result = evaluate(hub, view, plan, link)["analysis"]
    assert result["status"] == "FEASIBLE"
    assert [item["task_id"] for item in result["witness"]["placements"]] == ["alternative"]


def test_unknown_gate_only_prevents_witnesses_that_rely_on_it(scenario):
    hub, view, plan, link, _ = scenario()
    estimate = {**link, "cash_event_id": "estimate"}
    unknown = evaluate(hub, view, plan, estimate)["analysis"]
    assert (unknown["status"], unknown["reason"], unknown["witness"]) == ("UNKNOWN", "FUNDING_DEPENDENCY_REQUIRED", None)
    assert unknown["funding_dependency"]["reason"] == "ACTUAL_RECEIPT_REQUIRED"
    no_time = evaluate(hub, view, {**plan, "fixed_slots": [0, 1, 2]}, estimate)["analysis"]
    assert no_time["status"] == "INFEASIBLE"
    plan["tasks"].append({"id": "alternative", "modes": [mode("backup", cost=6500, goals=1)]})
    safe = evaluate(hub, view, plan, estimate)["analysis"]
    assert safe["status"] == "FEASIBLE"
    assert [item["task_id"] for item in safe["witness"]["placements"]] == ["alternative"]


def test_scope_controls_and_new_raw_evidence_require_current_selection(scenario):
    hub, view, plan, link, _ = scenario()
    wrong_label = evaluate(hub, view, plan, {**link, "payment": "青崖学费"})["analysis"]
    assert (wrong_label["status"], wrong_label["funding_dependency"]["reason"]) == ("UNKNOWN", "FUNDING_PAYMENT_SCOPE_REQUIRED")
    for invalid_plan, invalid_link in (
        (plan, {**link, "task_id": "absent"}),
        ({**plan, "task_payments": {"pickup": "paid"}}, link),
        ({**plan, "task_completed_on": {"pickup": plan["calendar_start"]}}, link),
    ):
        result = evaluate(hub, view, invalid_plan, invalid_link)["analysis"]
        assert (result["status"], result["reason"], result["witness"]) == ("UNKNOWN", "PROSPECTIVE_FUNDING_TASK_REQUIRED", None)
    unconfirmed = evaluate(hub, view, {**plan, "confirmed": False}, link)["analysis"]
    assert unconfirmed["reason"] == "SCHEDULE_SCOPE_CONFIRMATION_REQUIRED" and "funding_dependency" not in unconfirmed
    changed = call(hub, "turn", view, text="到账依据要重新核对。")
    expired = evaluate(hub, changed, plan, link)["analysis"]
    assert (expired["status"], expired["funding_dependency"]["reason"]) == ("UNKNOWN", "CURRENT_FUNDING_SOURCE_REQUIRED")


def test_actual_receipt_outside_current_basis_and_duplicate_are_not_reused(scenario):
    hub, view, plan, link, _ = scenario(opening_after_receipt=True)
    before_basis = evaluate(hub, view, plan, link)["analysis"]
    assert before_basis["funding_dependency"]["reason"] == "RECEIPT_OUTSIDE_CURRENT_CASH_BASIS"
    assert before_basis["witness"] is None and before_basis["applied_event_ids"] == []
    hub, view, plan, link, event = scenario()
    resources = deepcopy(view["resources"]["state"])
    resources["cash"]["events"].append({**event, "id": "repeat"})
    duplicate = call(hub, "update_resources", view, confirmed=True, resources=resources)
    plan["tasks"].append({"id": "alternative", "modes": [mode("backup", cost=10000, goals=1)]})
    for event_id in ("grant", "estimate"):
        result = evaluate(hub, duplicate, plan, {**link, "cash_event_id": event_id})["analysis"]
        assert result["funding_dependency"]["reason"] == "AMBIGUOUS_RECEIPT_SOURCE"
        assert (result["status"], result["reason"], result["witness"]) == ("UNKNOWN", "AMBIGUOUS_RECEIPT_CASH_BASIS", None)
        assert "budget_minor" not in result


def test_schedule_and_direct_timing_use_same_authority_clock(scenario):
    hub, view, plan, link, _ = scenario(clock_shift=1)
    selector = {key: link[key] for key in ("candidate_id", "source_revision", "cash_event_id")}
    direct = call(hub, "evaluate_funding_consequence", view, confirmed=True, **selector)
    result = evaluate(hub, view, plan, link)["analysis"]
    assert direct["reason"] == result["funding_dependency"]["reason"] == "CURRENT_CASH_LEDGER_REQUIRED"
    assert (result["status"], result["reason"], result["witness"]) == ("UNKNOWN", "STALE_OR_FUTURE_BALANCE", None)
