from datetime import UTC, datetime

import pytest

from psychohistory.decision_conversation_api import create_conversation_root, invoke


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
