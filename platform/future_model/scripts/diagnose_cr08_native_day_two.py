"""Run the structured schedule across a simulated midnight and two balance bases."""
from contextlib import ExitStack
from datetime import UTC, datetime, timedelta
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from diagnose_cr04_revisions import call, create_conversation_root


def run(root):
    now = datetime.now(UTC)
    today = now.date().isoformat()
    tomorrow = (now + timedelta(days=1)).date().isoformat()
    hub = create_conversation_root(root)
    view = call(hub, "start", question="准备材料后提交")
    event = {"id": "receipt", "kind": "actual_expense", "amount": "20", "date": today, "source": "材料已付款"}
    opening = {"currency": "CNY", "opening_balance": "80", "opening_date": today, "events": [event]}

    def update(current, day, cash):
        return call(hub, "update_resources", current, confirmed=True, resources={
            "as_of": day, "reserve": "20", "cash": {**cash, "covered_through": day},
        })

    plan = {"confirmed": True, "currency": "CNY", "minor_unit_digits": 2, "committed_minor": 0,
            "horizon": 2, "required_goals": 1, "task_payments": {"prep": "receipt"}, "tasks": [
                {"id": "prep", "modes": [
                    {"id": "standard", "release": 0, "deadline": 1, "duration": 1, "cost": 2000, "goals": 0}]},
                {"id": "submit", "predecessors": ["prep"], "modes": [
                    {"id": "standard", "release": 1, "deadline": 2, "duration": 1, "cost": 3500, "goals": 1}]},
            ]}
    first = update(view, today, opening)
    initial = call(hub, "ledger_joint_schedule", first, request=plan)
    assert initial["analysis"]["status"] == "FEASIBLE"

    class NextDay(datetime):
        @classmethod
        def now(cls, tz=None):
            return (now + timedelta(days=1)).astimezone(tz)

    def reject(view, request):
        try:
            call(hub, "ledger_joint_schedule", view, request=request)
        except ValueError:
            return True
        raise AssertionError("stale resource date or revision accepted")

    with ExitStack() as clocks:
        for module in ("decision_conversation", "decision_conversation_api", "decision_resources"):
            clocks.enter_context(patch(f"psychohistory.{module}.datetime", NextDay))
        stale_date = reject(first, plan)
        current = update(first, tomorrow, opening)
        stale_revision = reject(first, plan)
        residual_plan = {**plan, "task_completed_on": {"prep": today}}
        residual = call(hub, "ledger_joint_schedule", current, request=residual_plan)
        rolled = residual["analysis"]
        assert rolled["status"] == "FEASIBLE"
        assert [placement["task_id"] for placement in rolled["witness"]["placements"]] == ["submit"]
        assert residual["dependency_sha256"] != initial["dependency_sha256"]
        balance_basis = {"currency": "CNY", "opening_balance": "60",
                         "balance_includes_through": tomorrow, "events": [event]}
        try:
            update(current, tomorrow, balance_basis)
        except ValueError as exc:
            assert "同一核对日期" in str(exc)
        else:
            raise AssertionError("Same-day balance basis replacement accepted")
        separate = call(hub, "start", question="以更新后的余额核对计划")
        rolled_up = update(separate, tomorrow, balance_basis)
        unresolved = call(hub, "ledger_joint_schedule", rolled_up, request=residual_plan)["analysis"]
        assert unresolved["status"] == "UNKNOWN" and unresolved["reason"] == "PAYMENT_RECONCILIATION_REQUIRED"
    return {"old_date_rejected": stale_date, "old_revision_rejected": stale_revision, "same_day_basis_replacement_rejected": True,
            "replayed_cash_basis": {key: rolled[key] for key in ("status", "budget_minor", "applied_event_ids", "witness")},
            "balance_already_includes_payment": {key: unresolved[key] for key in ("status", "reason", "witness")}}


if __name__ == "__main__":
    with TemporaryDirectory() as directory:
        print(json.dumps(run(Path(directory)), ensure_ascii=False, indent=2))
