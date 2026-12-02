from datetime import UTC, datetime, timedelta
from unittest.mock import patch

import pytest

from psychohistory.decision_conversation_api import create_conversation_root, invoke


def test_component_schedule_uses_current_authority_and_recomputes_a_cash_only_change(tmp_path):
    hub = create_conversation_root(tmp_path)

    def call(operation, view=None, **fields):
        if view:
            fields.update({key: view[key] for key in ("session_id", "session_instance", "revision")})
        return invoke(hub, operation, fields, release=True)

    today = datetime.now(UTC).date().isoformat()
    state = call("start", question="我想在两段独立的时间内完成准备和交付。")
    state = call("update_resources", state, confirmed=True, resources={
        "as_of": today, "reserve": "20",
        "cash": {"currency": "CNY", "opening_balance": "100", "opening_date": today,
                 "covered_through": today, "events": []},
    })
    request = {"confirmed": True, "currency": "CNY", "minor_unit_digits": 2, "committed_minor": 0,
               "solver": "component_frontier", "horizon": 5, "required_goals": 3, "calendar_start": today, "tasks": [
                   {"id": "prepare", "modes": [{"id": "only", "release": 0, "deadline": 2,
                                                "duration": 1, "cost": 1500, "goals": 1}]},
                   {"id": "deliver", "modes": [{"id": "only", "release": 3, "deadline": 5,
                                                "duration": 1, "cost": 1500, "goals": 2}]},
               ]}
    draft = call("track_ledger_schedule", state, request=request)["analysis"]
    assert draft["request"]["solver"] == "component_frontier" and "witness" not in draft
    digest = draft["proposal_sha256"]
    with pytest.raises(ValueError):
        call("track_ledger_schedule", state, request={**request, "solver": "native"},
             confirmed=True, proposal_sha256=digest)
    tracked = call("track_ledger_schedule", state, request=request, confirmed=True, proposal_sha256=digest)
    initial = tracked["tracked_schedule"]
    assert initial["analysis"]["optimizer"] == "component_frontier@1.0.0"
    assert initial["analysis"]["witness"]["cost"] == 3000
    paid = {"id": "extra", "kind": "actual_expense", "amount": "70", "date": today, "source": "虚构计划外付款"}
    shortage = call("record_cash_event", tracked, event=paid, confirmed=True, outside_tracked_schedule=True)
    updated = shortage["tracked_schedule"]
    assert updated["analysis"]["budget_adjustment_minor"] == 2000
    assert updated["analysis"]["witness"] is None and updated["dependency_sha256"] != initial["dependency_sha256"]
    current = call("record_cash_event", shortage, event={**paid, "amount": "50"}, corrects="extra",
                   confirmed=True, outside_tracked_schedule=True)
    recalculated = current["tracked_schedule"]
    assert recalculated["analysis"]["witness"] == initial["analysis"]["witness"]
    assert recalculated["dependency_sha256"] not in {initial["dependency_sha256"], updated["dependency_sha256"]}
    paused = call("record_cash_event", current, event={**paid, "id": "unclassified"}, confirmed=True)
    assert paused["tracked_schedule"] == {"status": "PAUSED", "reason": "CASH_SCOPE_REVIEW_REQUIRED",
                                          "authority": "NONE"}


def test_tracked_schedule_recomputes_only_for_qualified_cash_edits(tmp_path):
    hub = create_conversation_root(tmp_path)

    def call(operation, view=None, **fields):
        if view:
            fields.update({key: view[key] for key in ("session_id", "session_instance", "revision")})
        return invoke(hub, operation, fields, release=True)

    today = datetime.now(UTC).date().isoformat()
    state = call("start", question="安排进度")
    state = call("update_resources", state, confirmed=True, resources={
        "as_of": today, "reserve": "20",
        "cash": {"currency": "CNY", "opening_balance": "80", "opening_date": today,
                 "covered_through": today, "events": []},
    })
    text = ("接下来六天可以排程。第二天已占用。准备资料可以在第一到第四天安排，耗时一天，花费20元。"
            "现场提交可以在第三到第六天安排，耗时一天，花费35元，需要先完成准备资料。"
            "必须完成现场提交。没有其他未入账承诺支出。")
    ordinary = call("ledger_schedule_language", state, text=text)["analysis"]
    with pytest.raises(ValueError):
        call("ledger_schedule_language", state, text=text, track=True, confirmed=True,
             proposal_sha256=ordinary["proposal_sha256"])
    draft = call("ledger_schedule_language", state, text=text, track=True)["analysis"]
    state = call("ledger_schedule_language", state, text=text, track=True, confirmed=True,
                 proposal_sha256=draft["proposal_sha256"])
    assert state["tracked_schedule"]["analysis"]["status"] == "FEASIBLE"
    expense = {"id": "extra", "kind": "actual_expense", "amount": "10", "date": today, "source": "计划之外实付"}
    state = call("record_cash_event", state, confirmed=True, outside_tracked_schedule=True, event=expense)
    assert state["tracked_schedule"]["analysis"]["budget_adjustment_minor"] == 500
    state = call("record_cash_event", state, confirmed=True, outside_tracked_schedule=True, corrects="extra",
                 event={**expense, "amount": "4"})
    assert state["tracked_schedule"]["analysis"]["status"] == "FEASIBLE"
    state = call("record_cash_event", state, confirmed=True, event={**expense, "id": "possibly-in-plan"})
    assert state["tracked_schedule"] == {"status": "PAUSED", "reason": "CASH_SCOPE_REVIEW_REQUIRED", "authority": "NONE"}
    state = call("stop_schedule_tracking", state)
    assert "tracked_schedule" not in state


def test_same_day_expense_outside_opening_basis_never_republishes_old_witness(tmp_path):
    hub = create_conversation_root(tmp_path)

    def call(operation, view=None, **fields):
        if view:
            fields.update({key: view[key] for key in ("session_id", "session_instance", "revision")})
        return invoke(hub, operation, fields, release=True)

    today = datetime.now(UTC).date().isoformat()
    state = call("start", question="安排进度")
    state = call("update_resources", state, confirmed=True, resources={
        "as_of": today, "reserve": "20",
        "cash": {"currency": "CNY", "opening_balance": "80",
                 "covered_through": today, "balance_includes_through": today, "events": []},
    })
    text = ("接下来两天可以排程。培训可在第一到第二天安排，耗时一天，花费55元。"
            "必须完成培训。没有其他未入账承诺支出。")
    draft = call("ledger_schedule_language", state, text=text, track=True)["analysis"]
    state = call("ledger_schedule_language", state, text=text, track=True, confirmed=True,
                 proposal_sha256=draft["proposal_sha256"])
    assert state["tracked_schedule"]["analysis"]["status"] == "FEASIBLE"
    state = call("record_cash_event", state, confirmed=True, outside_tracked_schedule=True, event={
        "id": "uncounted", "kind": "actual_expense", "amount": "10", "date": today, "source": "追加实付",
    })
    assert state["tracked_schedule"] == {
        "status": "PAUSED", "reason": "CASH_EVENT_OUTSIDE_LEDGER_BASIS", "authority": "NONE",
    }


def test_structured_tracking_binds_current_resources_payments_completion_and_confirmation(tmp_path):
    hub = create_conversation_root(tmp_path)

    def call(operation, view=None, **fields):
        if view:
            fields.update({key: view[key] for key in ("session_id", "session_instance", "revision")})
        return invoke(hub, operation, fields, release=True)

    now = datetime.now(UTC).date()
    yesterday = (now - timedelta(days=1)).isoformat()
    today = now.isoformat()
    payment = {"id": "prep-paid", "kind": "actual_expense", "amount": "20",
               "date": yesterday, "source": "虚构准备款"}
    state = call("start", question="安排提交")
    state = call("update_resources", state, confirmed=True, resources={
        "as_of": today, "reserve": "20",
        "cash": {"currency": "CNY", "opening_balance": "80", "opening_date": yesterday,
                 "covered_through": today, "events": [payment]},
    })
    request = {"confirmed": True, "currency": "CNY", "minor_unit_digits": 2, "committed_minor": 0,
               "horizon": 2, "required_goals": 1, "calendar_start": yesterday,
               "task_payments": {"prep": payment["id"]}, "task_completed_on": {"prep": yesterday}, "tasks": [
                   {"id": "prep", "modes": [{"id": "regular", "release": 0, "deadline": 1,
                                             "duration": 1, "cost": 2000, "goals": 0}]},
                   {"id": "submit", "predecessors": ["prep"], "modes": [
                       {"id": "regular", "release": 1, "deadline": 2, "duration": 1, "cost": 3500, "goals": 1}]},
               ]}
    draft = call("track_ledger_schedule", state, request=request)["analysis"]
    assert draft["status"] == "NEEDS_CONFIRMATION" and "witness" not in draft
    digest = draft["proposal_sha256"]
    with pytest.raises(ValueError):
        call("track_ledger_schedule", state, request={**request, "committed_minor": 1},
             confirmed=True, proposal_sha256=digest)
    with pytest.raises(PermissionError):
        call("track_ledger_schedule", state, request={**request, "confirmed": False})
    unresolved = {**request, "task_payments": {"prep": "missing"}}
    unresolved_draft = call("track_ledger_schedule", state, request=unresolved)["analysis"]
    with pytest.raises(ValueError, match="未知"):
        call("track_ledger_schedule", state, request=unresolved, confirmed=True,
             proposal_sha256=unresolved_draft["proposal_sha256"])
    tracked = call("track_ledger_schedule", state, request=request, confirmed=True, proposal_sha256=digest)
    start = tracked["tracked_schedule"]
    assert start["analysis"]["status"] == "FEASIBLE"
    assert [item["task_id"] for item in start["analysis"]["witness"]["placements"]] == ["submit"]
    assert start["analysis"]["reconciled_task_completion"] == {"prep": yesterday}
    with pytest.raises(ValueError):
        call("track_ledger_schedule", tracked, request=request, confirmed=True, proposal_sha256=digest)
    expense = {"id": "extra", "kind": "actual_expense", "amount": "3", "date": today,
               "source": "虚构计划外付款"}
    tracked = call("record_cash_event", tracked, event=expense, confirmed=True, outside_tracked_schedule=True)
    assert tracked["tracked_schedule"]["analysis"]["budget_minor"] == 3700
    assert tracked["tracked_schedule"]["dependency_sha256"] != start["dependency_sha256"]
    paused = call("record_cash_event", tracked, event={**expense, "id": "unlinked"}, confirmed=True)
    assert paused["tracked_schedule"] == {"status": "PAUSED", "reason": "CASH_SCOPE_REVIEW_REQUIRED",
                                          "authority": "NONE"}

    class NextDay(datetime):
        @classmethod
        def now(cls, tz=None):
            return (datetime.now(UTC) + timedelta(days=1)).astimezone(tz)

    with patch("psychohistory.decision_conversation.datetime", NextDay):
        with pytest.raises(ValueError, match="时点已变化"):
            call("track_ledger_schedule", paused, request=request)
