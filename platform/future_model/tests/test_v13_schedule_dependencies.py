from datetime import UTC, datetime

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
