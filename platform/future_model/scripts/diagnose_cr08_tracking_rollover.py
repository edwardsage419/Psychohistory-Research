"""Compare automatic tracking suspension with explicit calendar replay."""
from contextlib import ExitStack
from datetime import UTC, datetime, timedelta
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from diagnose_cr04_revisions import call, create_conversation_root

DAY_ONE = datetime(2026, 11, 29, 12, tzinfo=UTC)
SCHEDULE = ("接下来六天可以排程。第二天已占用。准备资料可以在第一到第四天安排，耗时一天，花费20元。"
            "现场提交可以在第三到第六天安排，耗时一天，花费35元，需要先完成准备资料。"
            "必须完成现场提交。没有其他未入账承诺支出。")


def fixed_clock(stack, instant):
    class Fixed(datetime):
        @classmethod
        def now(cls, tz=None):
            return instant.astimezone(tz)

    for module in ("decision_conversation", "decision_conversation_api", "decision_resources"):
        stack.enter_context(patch(f"psychohistory.{module}.datetime", Fixed))


def update(hub, view, day, events):
    return call(hub, "update_resources", view, confirmed=True, resources={
        "as_of": day.isoformat(), "reserve": "20",
        "cash": {"currency": "CNY", "opening_balance": "80", "opening_date": DAY_ONE.date().isoformat(),
                 "covered_through": day.isoformat(), "events": events},
    })


def track(hub, view):
    draft = call(hub, "ledger_schedule_language", view, text=SCHEDULE, track=True)["analysis"]
    tracked = call(hub, "ledger_schedule_language", view, text=SCHEDULE, track=True, confirmed=True,
                   proposal_sha256=draft["proposal_sha256"])
    assert tracked["tracked_schedule"]["analysis"]["status"] == "FEASIBLE"
    return draft["proposal_sha256"], tracked


def run(root):
    hub = create_conversation_root(root)
    first = DAY_ONE.date().isoformat()
    payment = {"id": "prep-receipt", "kind": "actual_expense", "amount": "20",
               "date": first, "source": "虚构准备资料付款"}
    with ExitStack() as clock:
        fixed_clock(clock, DAY_ONE)
        first_view = update(hub, call(hub, "start", question="安排提交"), DAY_ONE.date(), [])
        old_proposal, rollover = track(hub, first_view)
        payment_view = update(hub, call(hub, "start", question="核对虚构付款"), DAY_ONE.date(), [])
        _, payment_view = track(hub, payment_view)
        paid = call(hub, "record_cash_event", payment_view, confirmed=True, event=payment)
        assert paid["tracked_schedule"] == {"status": "PAUSED", "reason": "CASH_SCOPE_REVIEW_REQUIRED",
                                             "authority": "NONE"}

    day_two = DAY_ONE + timedelta(days=1)
    with ExitStack() as clock:
        fixed_clock(clock, day_two)
        try:
            call(hub, "ledger_schedule_language", rollover, text=SCHEDULE, track=True)
        except ValueError as exc:
            assert "时点已变化" in str(exc)
        else:
            raise AssertionError("Previous-day resources produced a new tracking witness")
        rollover = call(hub, "turn", rollover, text="准备资料昨天做完了。")
        assert rollover["tracked_schedule"] == {"status": "PAUSED", "reason": "DATE_OR_AUTHORITY_CHANGED",
                                                "authority": "NONE"}
        rollover = update(hub, rollover, day_two.date(), [payment])
        try:
            call(hub, "ledger_schedule_language", rollover, text=SCHEDULE, track=True,
                 confirmed=True, proposal_sha256=old_proposal)
        except ValueError:
            pass
        else:
            raise AssertionError("Old-day tracking proposal was reused")
        plan = {"confirmed": True, "currency": "CNY", "minor_unit_digits": 2, "committed_minor": 0,
                "horizon": 2, "required_goals": 1, "task_payments": {"prep": payment["id"]}, "tasks": [
                    {"id": "prep", "modes": [{"id": "standard", "release": 0, "deadline": 1,
                                              "duration": 1, "cost": 2000, "goals": 0}]},
                    {"id": "submit", "predecessors": ["prep"], "modes": [
                        {"id": "standard", "release": 1, "deadline": 2,
                         "duration": 1, "cost": 3500, "goals": 1}]},
                ]}
        explicit = {**plan, "task_completed_on": {"prep": first}}
        prior_query = call(hub, "ledger_joint_schedule", rollover, request=plan)
        explicit_query = call(hub, "ledger_joint_schedule", rollover, request=explicit)
        before, after = prior_query["analysis"], explicit_query["analysis"]
        assert prior_query["dependency_sha256"] != explicit_query["dependency_sha256"]
        assert after["status"] == "FEASIBLE"
        assert [row["task_id"] for row in after["witness"]["placements"]] == ["submit"]
        assert before["status"] == "FEASIBLE"
        assert [row["task_id"] for row in before["witness"]["placements"]] == ["prep", "submit"]
    return {"old_day_language_query": "REFUSED", "old_proposal": "REFUSED",
            "language_completion_tracking": "DATE_OR_AUTHORITY_CHANGED",
            "unlinked_payment_tracking": "CASH_SCOPE_REVIEW_REQUIRED",
            "without_structured_completion": {"status": before["status"], "witness_tasks": ["prep", "submit"]},
            "with_structured_completion": {"status": after["status"], "budget_minor": after["budget_minor"],
                                           "witness_tasks": ["submit"]}}


if __name__ == "__main__":
    with TemporaryDirectory() as directory:
        print(json.dumps(run(Path(directory)), ensure_ascii=False, indent=2))
