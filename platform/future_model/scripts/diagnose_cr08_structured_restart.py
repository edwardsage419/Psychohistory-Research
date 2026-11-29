"""Replay explicit next-day tracking for one fixed calendar plan."""
from contextlib import ExitStack
from datetime import timedelta
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from diagnose_cr04_revisions import call, create_conversation_root
from diagnose_cr08_tracking_rollover import DAY_ONE, fixed_clock, update


def expect_refused(hub, view, **fields):
    try:
        call(hub, "track_ledger_schedule", view, **fields)
    except ValueError:
        return
    raise AssertionError("Stale or unresolved tracking request was accepted")


def run(root):
    hub = create_conversation_root(root)
    first = DAY_ONE.date().isoformat()
    day_two = DAY_ONE + timedelta(days=1)
    second = day_two.date().isoformat()
    payment = {"id": "paid-prep", "kind": "actual_expense", "amount": "20",
               "date": first, "source": "虚构材料付款"}
    request = {"confirmed": True, "currency": "CNY", "minor_unit_digits": 2, "committed_minor": 0,
               "calendar_start": first, "horizon": 2, "required_goals": 1,
               "task_payments": {"prep": payment["id"]}, "tasks": [
                   {"id": "prep", "modes": [{"id": "regular", "release": 0, "deadline": 1,
                                             "duration": 1, "cost": 2000, "goals": 0}]},
                   {"id": "submit", "predecessors": ["prep"], "modes": [
                       {"id": "regular", "release": 1, "deadline": 2, "duration": 1, "cost": 3500, "goals": 1}]},
               ]}

    def draft(view, plan):
        result = call(hub, "track_ledger_schedule", view, request=plan)["analysis"]
        assert result["status"] == "NEEDS_CONFIRMATION" and "witness" not in result
        return result["proposal_sha256"]

    with ExitStack() as clock:
        fixed_clock(clock, DAY_ONE)
        original = call(hub, "start", question="跟踪固定日历中的准备与提交")
        ready = update(hub, original, DAY_ONE.date(), [payment])
        old_digest = draft(ready, request)
        first_view = call(hub, "track_ledger_schedule", ready, request=request,
                          confirmed=True, proposal_sha256=old_digest)
        first_tracking = first_view["tracked_schedule"]
        direct = update(hub, call(hub, "start", question="直接核对第二日账本"), DAY_ONE.date(), [payment])
        direct = call(hub, "track_ledger_schedule", direct, request=request,
                      confirmed=True, proposal_sha256=draft(direct, request))
        unpaid_request = {**request, "task_payments": {}}
        unpaid = update(hub, call(hub, "start", question="翌日补充付款关联"), DAY_ONE.date(), [])
        unpaid = call(hub, "track_ledger_schedule", unpaid, request=unpaid_request,
                      confirmed=True, proposal_sha256=draft(unpaid, unpaid_request))
        assert [item["task_id"] for item in first_tracking["analysis"]["witness"]["placements"]] == ["prep", "submit"]

    with ExitStack() as clock:
        fixed_clock(clock, day_two)
        expect_refused(hub, first_view, request=request)
        paused = call(hub, "turn", first_view, text="昨天已完成准备，今天要提交。")
        assert paused["tracked_schedule"] == {"status": "PAUSED", "reason": "DATE_OR_AUTHORITY_CHANGED",
                                              "authority": "NONE"}
        retained = paused["schedule_resume_draft"]
        assert retained == {"status": "NEEDS_CONFIRMATION", "authority": "NONE",
                            "request": {**first_tracking["analysis"]["request"], "confirmed": False}}
        assert not ({"witness", "proposal_sha256", "dependency_sha256"} & retained.keys())
        refreshed = update(hub, paused, day_two.date(), [payment])
        assert refreshed["tracked_schedule"] == paused["tracked_schedule"]
        assert refreshed["schedule_resume_draft"] == retained
        direct = update(hub, direct, day_two.date(), [payment])
        assert direct["tracked_schedule"]["status"] == "PAUSED"
        assert direct["schedule_resume_draft"] == retained
        stopped = call(hub, "stop_schedule_tracking", direct)
        assert not ({"tracked_schedule", "schedule_resume_draft"} & stopped.keys())
        try:
            call(hub, "resume_ledger_schedule", stopped, task_completed_on={"prep": first})
        except ValueError as exc:
            assert "没有可恢复" in str(exc)
        else:
            raise AssertionError("Stopped plan could be resumed")
        try:
            call(hub, "resume_ledger_schedule", refreshed, task_payments={"prep": "other"})
        except ValueError as exc:
            assert "已记录依据" in str(exc)
        else:
            raise AssertionError("Continuation changed an existing payment identity")
        expect_refused(hub, first_view, request=request, confirmed=True, proposal_sha256=old_digest)
        expect_refused(hub, refreshed, request=request, confirmed=True, proposal_sha256=old_digest)
        no_completion = call(hub, "ledger_joint_schedule", refreshed, request=request)["analysis"]
        assert no_completion["status"] == "INFEASIBLE" and no_completion["witness"] is None
        unproven = {**request, "task_completed_on": {"prep": second}}
        expect_refused(hub, refreshed, request=unproven, confirmed=True, proposal_sha256=draft(refreshed, unproven))
        with_wrong_day = call(hub, "resume_ledger_schedule", refreshed,
                              task_completed_on={"prep": second})["analysis"]
        assert with_wrong_day["status"] == "UNKNOWN" and "proposal_sha256" not in with_wrong_day
        delta = {"task_completed_on": {"prep": first}}
        preview = call(hub, "resume_ledger_schedule", refreshed, **delta)["analysis"]
        assert preview["status"] == "NEEDS_CONFIRMATION" and "witness" not in preview
        new_digest = preview["proposal_sha256"]
        assert new_digest != old_digest
        try:
            call(hub, "resume_ledger_schedule", refreshed, **delta, confirmed=True, proposal_sha256=old_digest)
        except ValueError as exc:
            assert "已过期" in str(exc)
        else:
            raise AssertionError("Old digest authorized continuation")
        restarted = call(hub, "resume_ledger_schedule", refreshed, **delta,
                         confirmed=True, proposal_sha256=new_digest)
        unpaid = update(hub, unpaid, day_two.date(), [payment])
        missing_link = call(hub, "resume_ledger_schedule", unpaid, **delta)["analysis"]
        assert missing_link["status"] == "UNKNOWN" and "witness" not in missing_link
        paid_delta = {**delta, "task_payments": {"prep": payment["id"]}}
        paid_draft = call(hub, "resume_ledger_schedule", unpaid, **paid_delta)["analysis"]
        paid = call(hub, "resume_ledger_schedule", unpaid, **paid_delta, confirmed=True,
                    proposal_sha256=paid_draft["proposal_sha256"])
        assert paid["tracked_schedule"]["analysis"]["reconciled_task_payments"] == paid_delta["task_payments"]
        assert paid["tracked_schedule"]["analysis"]["status"] == "FEASIBLE"
        assert "schedule_resume_draft" not in restarted
        tracking = restarted["tracked_schedule"]
        result = tracking["analysis"]
        assert tracing_changed(first_tracking, tracking)
        assert result["status"] == "FEASIBLE" and result["budget_minor"] == 4000
        assert result["calendar_start"] == first and result["remaining_calendar_start"] == second
        assert result["reconciled_task_payments"] == {"prep": payment["id"]}
        assert result["reconciled_task_completion"] == {"prep": first}
        assert [item["task_id"] for item in result["witness"]["placements"]] == ["submit"]
    return {"incremental_payment_and_completion": "FEASIBLE", "missing_payment_link": "UNKNOWN",
            "witness_free_resume_draft": True, "date_pause": paused["tracked_schedule"]["reason"],
            "old_date_revision_and_proposal": "REFUSED", "current_day_completion": "REFUSED",
            "without_completion": no_completion["status"],
            "resumed": {"status": result["status"], "budget_minor": result["budget_minor"],
                        "calendar_start": first, "remaining_calendar_start": second,
                        "witness_tasks": ["submit"], "fresh_dependency": True}}


def tracing_changed(before, after):
    return before["dependency_sha256"] != after["dependency_sha256"] and before["revision"] < after["revision"]


if __name__ == "__main__":
    with TemporaryDirectory() as directory:
        print(json.dumps(run(Path(directory)), ensure_ascii=False, indent=2))
