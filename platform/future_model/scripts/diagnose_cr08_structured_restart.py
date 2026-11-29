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


def audit_payment_changes(hub, first_view, second_view, payment, today):
    """Exercise resumed trackers under edits to paid and unrelated ledger entries."""
    basis = first_view["tracked_schedule"]
    plan = basis["analysis"]["request"]
    source_edit = {**payment, "source": "虚构付款来源已复核"}
    reviewed = call(hub, "record_cash_event", first_view, event=source_edit, confirmed=True,
                    corrects=payment["id"], outside_tracked_schedule=True)
    def check_pause(view, reason, *, retained=True):
        assert view["tracked_schedule"] == {"status": "PAUSED", "reason": reason, "authority": "NONE"}
        if retained:
            assert view["schedule_resume_draft"] == {"status": "NEEDS_CONFIRMATION", "authority": "NONE",
                                                     "request": {**plan, "confirmed": False}}
        else:
            assert "schedule_resume_draft" not in view

    def resume(view):
        preview = call(hub, "resume_ledger_schedule", view)["analysis"]
        assert preview["continuation"] == "LINKED_PAYMENT_REVIEW" and "witness" not in preview
        return call(hub, "resume_ledger_schedule", view, confirmed=True, proposal_sha256=preview["proposal_sha256"])

    check_pause(reviewed, "LINKED_PAYMENT_REVIEW_REQUIRED")
    reviewed = resume(reviewed)
    assert reviewed["tracked_schedule"]["analysis"]["status"] == "FEASIBLE"
    assert tracing_changed(basis, reviewed["tracked_schedule"])
    amended = call(hub, "record_cash_event", reviewed, event={**source_edit, "amount": "19"}, confirmed=True,
                   corrects=payment["id"], outside_tracked_schedule=True)

    check_pause(amended, "PAYMENT_RECONCILIATION_REQUIRED")
    assert call(hub, "ledger_joint_schedule", amended, request=plan)["analysis"]["witness"] is None
    assert call(hub, "resume_ledger_schedule", amended)["analysis"] == {
        "status": "UNKNOWN", "reason": "PAYMENT_RECONCILIATION_REQUIRED", "authority": "NONE", "admission": "NOT_ADMITTED",
    }
    expect_refused(hub, first_view, request=plan, confirmed=True,
                   proposal_sha256=basis["analysis"]["proposal_sha256"])

    refund = {"id": "refund-prep", "kind": "actual_refund", "amount": "1", "date": today,
              "refund_of": payment["id"], "source": "虚构材料退款"}
    refunded = call(hub, "record_cash_event", second_view, event=refund, confirmed=True,
                    outside_tracked_schedule=True)
    check_pause(refunded, "PAYMENT_RECONCILIATION_REQUIRED")
    assert call(hub, "resume_ledger_schedule", refunded)["analysis"]["status"] == "UNKNOWN"
    repayment = {"id": "replacement-prep", "kind": "actual_expense", "amount": "19", "date": today,
                 "source": "虚构重新付款"}
    renewed = call(hub, "record_cash_event", refunded, event=repayment, confirmed=True)
    replacement = {"prep": repayment["id"]}
    amended_plan = {**plan, "task_payments": replacement}
    wrong = call(hub, "ledger_joint_schedule", renewed, request=amended_plan)["analysis"]
    assert wrong["reason"] == "PAYMENT_RECONCILIATION_REQUIRED" and wrong["witness"] is None
    renewed = call(hub, "record_cash_event", renewed, event={**repayment, "amount": "20"},
                   confirmed=True, corrects=repayment["id"])
    partial = call(hub, "ledger_joint_schedule", renewed, request=amended_plan)["analysis"]
    assert partial["status"] == "INFEASIBLE" and partial["witness"] is None
    assert partial["reconciled_task_payments"] == replacement and partial["budget_minor"] == 2100
    assert repayment["id"] in partial["applied_event_ids"]
    for request, reason, adjustment in (
        (amended_plan, "INSUFFICIENT_BUDGET", 1400),
        ({**amended_plan, "fixed_slots": [1]}, "NO_SCHEDULE_MEETS_ALL_SUPPLIED_CONSTRAINTS", None),
        (plan, "PAYMENT_RECONCILIATION_REQUIRED", None),
    ):
        readback = call(hub, "ledger_joint_schedule", renewed, request=request, diagnose_budget=True)
        diagnostic = readback["analysis"]
        assert readback["revision"] == renewed["revision"] and readback["authority"] == "NONE"
        assert diagnostic["reason"] == reason and diagnostic["witness"] is None
        assert diagnostic.get("budget_adjustment_minor") == adjustment
        if request.get("fixed_slots"):
            assert diagnostic["budget_diagnosis"] == "CONFLICT_EVEN_WITH_BUDGET_RELAXED"
    try:
        call(hub, "resume_ledger_schedule", renewed, task_payments=replacement)
    except ValueError as exc:
        assert "已记录依据" in str(exc)
    else:
        raise AssertionError("Incremental continuation accepted changed payment identity")

    def confirm_plan(view, request):
        preview = call(hub, "track_ledger_schedule", view, request=request)["analysis"]
        assert preview["status"] == "NEEDS_CONFIRMATION" and "witness" not in preview
        return call(hub, "track_ledger_schedule", view, request=request,
                    confirmed=True, proposal_sha256=preview["proposal_sha256"])

    renewed = confirm_plan(renewed, amended_plan)
    shortage = renewed["tracked_schedule"]["analysis"]
    assert shortage["status"] == "INFEASIBLE" and shortage["witness"] is None
    assert shortage["reason"] == "INSUFFICIENT_BUDGET" and shortage["budget_adjustment_minor"] == 1400
    occupied = confirm_plan(renewed, {**amended_plan, "fixed_slots": [1]})
    conflict = occupied["tracked_schedule"]["analysis"]
    assert conflict["status"] == "INFEASIBLE" and conflict["witness"] is None
    assert conflict["budget_diagnosis"] == "CONFLICT_EVEN_WITH_BUDGET_RELAXED"
    assert "budget_adjustment_minor" not in conflict
    renewed = call(hub, "record_cash_event", occupied, event={**refund, "amount": "20"},
                   confirmed=True, corrects=refund["id"], outside_tracked_schedule=True)
    requalified = confirm_plan(renewed, amended_plan)["tracked_schedule"]
    assert requalified["analysis"]["reconciled_task_payments"] == replacement
    assert tracing_changed(second_view["tracked_schedule"], requalified)
    assert requalified["analysis"]["status"] == "FEASIBLE" and requalified["analysis"]["budget_minor"] == 4000
    assert [row["task_id"] for row in requalified["analysis"]["witness"]["placements"]] == ["submit"]

    restored = call(hub, "record_cash_event", amended, event=source_edit, confirmed=True, corrects=payment["id"])
    check_pause(restored, "PAYMENT_RECONCILIATION_REQUIRED")
    old_digest = reviewed["tracked_schedule"]["analysis"]["proposal_sha256"]
    try:
        call(hub, "resume_ledger_schedule", restored, confirmed=True, proposal_sha256=old_digest)
    except ValueError as exc:
        assert "已过期" in str(exc)
    else:
        raise AssertionError("An old payment review authorized a new witness")
    restarted = resume(restored)
    ambiguous = {"id": "uncategorized", "kind": "actual_expense", "amount": "1", "date": today,
                 "source": "虚构未归属支出"}
    paused = call(hub, "record_cash_event", restarted, event=ambiguous, confirmed=True)
    check_pause(paused, "CASH_SCOPE_REVIEW_REQUIRED", retained=False)
    return {"source_only_edit": "LINKED_PAYMENT_REVIEW_REQUIRED", "amount_edit": "PAYMENT_RECONCILIATION_REQUIRED",
            "partial_refund": "PAYMENT_RECONCILIATION_REQUIRED",
            "wrong_repayment": "PAYMENT_RECONCILIATION_REQUIRED",
            "exact_repayment": "FRESH_FULL_PLAN_CONFIRMATION",
            "matched_repayment_after_partial_refund": {"status": partial["status"], "budget_minor": partial["budget_minor"],
                                                        "reason": partial["reason"], "witness": partial["witness"]},
            "tracking_shortfall_minor": shortage["budget_adjustment_minor"],
            "occupied_calendar_slot": conflict["budget_diagnosis"],
            "matched_repayment_after_full_refund": {"status": "FEASIBLE", "budget_minor": 4000},
            "corrected_back": "FRESH_CONFIRMATION_FROM_DRAFT", "unclassified_expense": "CASH_SCOPE_REVIEW_REQUIRED"}


def audit_search_limit(hub, view):
    tasks = [{"id": f"prep{i}", "modes": [
        {"id": f"mode{mode}", "release": 0, "deadline": 12, "duration": 1, "cost": 0, "goals": 0}
        for mode in range(4)]} for i in range(5)]
    tasks.append({"id": "finish", "predecessors": [task["id"] for task in tasks],
                  "modes": [{"id": "regular", "release": 0, "deadline": 12, "duration": 1,
                             "cost": 0, "goals": 1}]})
    query = {"confirmed": True, "currency": "CNY", "minor_unit_digits": 2, "committed_minor": 0,
             "horizon": 12, "required_goals": 1, "tasks": tasks}
    result = call(hub, "ledger_joint_schedule", view, request=query, diagnose_budget=True)["analysis"]
    assert (result["status"], result["reason"], result["witness"]) == ("UNKNOWN", "SEARCH_LIMIT", None)
    assert "budget_adjustment_minor" not in result
    costly = [{**task, "modes": [{**mode, "cost": 10000} for mode in task["modes"]]} for task in tasks]
    relaxed = call(hub, "ledger_joint_schedule", view, request={**query, "tasks": costly},
                   diagnose_budget=True)["analysis"]
    assert relaxed["status"] == "INFEASIBLE" and relaxed["witness"] is None
    assert relaxed["budget_diagnosis"] == "SEARCH_LIMIT" and "budget_adjustment_minor" not in relaxed
    return {"main_search": result["status"], "relaxed_budget_search": relaxed["budget_diagnosis"],
            "original_budget_status": relaxed["status"]}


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
        search_limit = audit_search_limit(hub, ready)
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
        no_completion = call(hub, "ledger_joint_schedule", refreshed, request=request, diagnose_budget=True)["analysis"]
        assert no_completion["status"] == "INFEASIBLE" and no_completion["witness"] is None
        assert "budget_adjustment_minor" not in no_completion
        assert no_completion["budget_minor"] >= 3500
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
        payment_lifecycle = audit_payment_changes(hub, restarted, paid, payment, second)
    return {"payment_lifecycle": payment_lifecycle, "incremental_payment_and_completion": "FEASIBLE", "missing_payment_link": "UNKNOWN",
            "witness_free_resume_draft": True, "date_pause": paused["tracked_schedule"]["reason"],
            "old_date_revision_and_proposal": "REFUSED", "current_day_completion": "REFUSED",
            "without_completion": no_completion["status"], "search_limit": search_limit,
            "resumed": {"status": result["status"], "budget_minor": result["budget_minor"],
                        "calendar_start": first, "remaining_calendar_start": second,
                        "witness_tasks": ["submit"], "fresh_dependency": True}}


def tracing_changed(before, after):
    return before["dependency_sha256"] != after["dependency_sha256"] and before["revision"] < after["revision"]


if __name__ == "__main__":
    with TemporaryDirectory() as directory:
        print(json.dumps(run(Path(directory)), ensure_ascii=False, indent=2))
