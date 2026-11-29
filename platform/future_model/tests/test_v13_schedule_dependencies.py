from datetime import UTC, datetime, timedelta

import pytest

from psychohistory.decision_conversation_api import create_conversation_root, invoke
from psychohistory.decision_joint_schedule import ScheduleMode, ScheduleProblem, ScheduleTask, solve_joint_schedule


def test_dependencies_require_execution_and_prior_completion():
    setup = ScheduleTask("setup", (ScheduleMode("setup", 0, 3, 1, 2, 0),))
    use = ScheduleTask("use", (ScheduleMode("use", 0, 2, 1, 1, 1),), predecessors=("setup",))
    witness = solve_joint_schedule(ScheduleProblem(3, 3, 1, (use, setup)))
    assert [(p.task_id, p.start) for p in witness.placements] == [("setup", 0), ("use", 1)]
    assert solve_joint_schedule(ScheduleProblem(3, 2, 1, (use, setup))) is None
    assert solve_joint_schedule(ScheduleProblem(3, 3, 1, (use, setup), (0,))) is None
    with pytest.raises(ValueError, match="cycle"):
        circular = ScheduleTask("setup", setup.modes, predecessors=("use",))
        solve_joint_schedule(ScheduleProblem(3, 3, 1, (use, circular)))


def test_schedule_reuses_current_ledger_and_rejects_stale_revision(tmp_path):
    today = datetime.now(UTC).date().isoformat()
    hub = create_conversation_root(tmp_path)

    def call(op, data):
        return invoke(hub, op, data, release=True)

    view = call("start", {"question": "考虑学习安排"})
    binding = {key: view[key] for key in ("session_id", "session_instance", "revision")}
    confirmed = call("update_resources", {
        **binding, "confirmed": True, "resources": {"as_of": today, "reserve": "3.00",
            "cash": {"currency": "CNY", "opening_date": today, "covered_through": today,
                     "opening_balance": "7.00", "events": [{"id": "payment", "kind": "actual_expense",
                        "amount": "2.00", "date": today, "source": "已经实付"}]}}})
    binding["revision"] = confirmed["revision"]
    request = {**binding, "request": {
        "confirmed": True, "currency": "CNY", "minor_unit_digits": 2, "committed_minor": 50,
        "horizon": 3, "required_goals": 1, "fixed_slots": [0],
        "tasks": [{"id": "class", "modes": [
            {"id": "attend", "release": 0, "deadline": 3, "duration": 1, "cost": 150, "goals": 1}]}]}}
    result = call("ledger_joint_schedule", request)
    assert result["analysis"]["budget_minor"] == 150
    assert result["analysis"]["witness"]["placements"][0]["start"] == 1
    assert result["analysis"]["applied_event_ids"] == ["payment"]
    assert result["authority"] == "NONE"
    wrong_currency = call("ledger_joint_schedule", {**request, "request": {**request["request"], "currency": "USD"}})
    assert wrong_currency["analysis"]["status"] == "UNKNOWN"
    changed = call("record_cash_event", {**binding, "confirmed": True, "event": {
        "id": "extra", "kind": "actual_expense", "amount": "1.00", "date": today, "source": "追加实付"}})
    with pytest.raises(ValueError):
        call("ledger_joint_schedule", request)
    result = call("ledger_joint_schedule", {**request, "revision": changed["revision"]})
    assert result["analysis"]["status"] == "INFEASIBLE"


def test_ledger_schedule_reconciles_exact_payment_without_removing_predecessor(tmp_path):
    day = datetime.now(UTC).date().isoformat()
    hub = create_conversation_root(tmp_path)

    def call(operation, view=None, **data):
        if view:
            data.update({key: view[key] for key in ("session_id", "session_instance", "revision")})
        return invoke(hub, operation, data, release=True)

    view = call("start", question="准备材料后提交")
    event = {"id": "receipt", "kind": "actual_expense", "amount": "20",
             "date": day, "source": "已核对的材料付款"}
    view = call("update_resources", view, confirmed=True, resources={
        "as_of": day, "reserve": "20", "cash": {
            "currency": "CNY", "opening_balance": "80", "opening_date": day,
            "covered_through": day, "events": [event],
        },
    })
    plan = {"confirmed": True, "currency": "CNY", "minor_unit_digits": 2, "committed_minor": 0,
            "horizon": 2, "required_goals": 1, "tasks": [
                {"id": "prep", "modes": [
                    {"id": "standard", "release": 0, "deadline": 1, "duration": 1, "cost": 2000, "goals": 0}]},
                {"id": "submit", "predecessors": ["prep"], "modes": [
                    {"id": "standard", "release": 1, "deadline": 2, "duration": 1, "cost": 3500, "goals": 1}]},
            ]}
    assert call("ledger_joint_schedule", view, request=plan)["analysis"]["status"] == "INFEASIBLE"
    paid = {**plan, "task_payments": {"prep": "receipt"}}
    request = call("ledger_joint_schedule", view, request=paid)
    analysis = request["analysis"]
    assert analysis["status"] == "FEASIBLE"
    from psychohistory.decision_candidates import default_candidate_registry

    candidate = default_candidate_registry().get(analysis["research_candidate"])
    assert candidate.key == "calendar_ledger_schedule@1.0.0"
    assert candidate.describe()["admission"] == analysis["admission"] == "NOT_ADMITTED"
    assert analysis["authority"] == "NONE"
    assert analysis["witness"]["cost"] == 3500
    assert [item["task_id"] for item in analysis["witness"]["placements"]] == ["prep", "submit"]
    assert analysis["reconciled_task_payments"] == {"prep": "receipt"}

    yesterday = (datetime.fromisoformat(day) - timedelta(days=1)).date().isoformat()
    completed = {**paid, "task_completed_on": {"prep": yesterday}}
    residual = call("ledger_joint_schedule", view, request=completed)
    assert residual["analysis"]["status"] == "FEASIBLE"
    assert residual["analysis"]["witness"]["cost"] == 3500
    assert [item["task_id"] for item in residual["analysis"]["witness"]["placements"]] == ["submit"]
    assert residual["dependency_sha256"] != request["dependency_sha256"]
    assert call("ledger_joint_schedule", view, request={**completed, "task_payments": {}})["analysis"][
        "reason"] == "TASK_COMPLETION_RECONCILIATION_REQUIRED"
    for completion in ({"prep": day}, {"unknown": yesterday}, {"submit": yesterday}):
        rejected = call("ledger_joint_schedule", view, request={**paid, "task_completed_on": completion})
        assert rejected["analysis"]["reason"] == "TASK_COMPLETION_SCOPE_REQUIRED"

    zero_cost_submit = {**plan["tasks"][1], "modes": [{**plan["tasks"][1]["modes"][0], "cost": 0}]}
    whole_plan = {**paid, "tasks": [plan["tasks"][0], zero_cost_submit]}
    same_day = {**whole_plan, "task_completed_on": {"prep": yesterday, "submit": yesterday}}
    assert call("ledger_joint_schedule", view, request=same_day)["analysis"]["reason"] == "TASK_COMPLETION_SCOPE_REQUIRED"
    earlier = (datetime.fromisoformat(yesterday) - timedelta(days=1)).date().isoformat()
    historical = {**whole_plan, "task_completed_on": {"prep": earlier, "submit": yesterday}}
    result = call("ledger_joint_schedule", view, request=historical)["analysis"]
    assert result["status"] == "FEASIBLE"
    assert result["witness"] == {"cost": 0, "covered_goals": 1, "placements": ()}

    anchored = {**completed, "calendar_start": yesterday}
    rolled = call("ledger_joint_schedule", view, request=anchored)["analysis"]
    assert (rolled["calendar_start"], rolled["remaining_calendar_start"]) == (yesterday, day)
    assert rolled["witness"]["placements"][0]["start"] == 0
    expired = call("ledger_joint_schedule", view, request={**anchored, "calendar_start": earlier})["analysis"]
    assert expired["status"] == "INFEASIBLE" and expired["witness"] is None
    blocked_today = call("ledger_joint_schedule", view, request={**anchored, "fixed_slots": [1]})["analysis"]
    assert blocked_today["status"] == "INFEASIBLE"
    future = (datetime.fromisoformat(day) + timedelta(days=1)).date().isoformat()
    assert call("ledger_joint_schedule", view, request={**anchored, "calendar_start": future})["analysis"][
        "reason"] == "SCHEDULE_CALENDAR_NOT_STARTED"

    for links, reason in [
        ({"unknown": "receipt"}, "TASK_PAYMENT_SCOPE_REQUIRED"),
        ({"prep": "missing"}, "PAYMENT_RECONCILIATION_REQUIRED"),
        ({"prep": "receipt", "submit": "receipt"}, "PAYMENT_LINKED_TWICE"),
    ]:
        result = call("ledger_joint_schedule", view, request={**plan, "task_payments": links})["analysis"]
        assert (result["status"], result["reason"], result["witness"]) == ("UNKNOWN", reason, None)

    revised = call("record_cash_event", view, confirmed=True, corrects="receipt", event={**event, "amount": "10"})
    with pytest.raises(ValueError):
        call("ledger_joint_schedule", view, request=paid)
    invalid = call("ledger_joint_schedule", revised, request=paid)
    assert invalid["dependency_sha256"] != request["dependency_sha256"]
    assert invalid["analysis"]["reason"] == "PAYMENT_RECONCILIATION_REQUIRED"
    restored = call("record_cash_event", revised, confirmed=True, corrects="receipt", event=event)
    refunded = call("record_cash_event", restored, confirmed=True, event={
        **event, "id": "refund", "kind": "actual_refund", "refund_of": "receipt",
    })
    for submitted in (paid, completed):
        assert call("ledger_joint_schedule", refunded, request=submitted)["analysis"][
            "reason"] == "PAYMENT_RECONCILIATION_REQUIRED"
