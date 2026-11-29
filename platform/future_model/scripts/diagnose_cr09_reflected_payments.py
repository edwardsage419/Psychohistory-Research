"""Compare two ledger consumers using fixed, fictional cash events."""
import json
from datetime import UTC, datetime, timedelta
from unittest.mock import patch

from psychohistory.decision_conversation_api import StructuredLedgerScheduleInputs
from psychohistory.decision_resources import ResourceState
from test_v09_conditional_policy import FIRST, TODAY, query, resources, sample


def main():
    policy = sample(
        worlds=[{"id": "x", "required": ["a"]}],
        fees=[{"id": "fa", "amount": 1, "reflected_payment_id": "purchase"}],
        actions=[{"id": "a", "completes": ["a"], "fees": ["fa"], "minutes": 30}],
    )
    schedule = StructuredLedgerScheduleInputs.model_validate({
        "confirmed": True, "currency": "CNY", "minor_unit_digits": 2, "committed_minor": 0,
        "horizon": 1, "required_goals": 1, "calendar_start": FIRST,
        "task_payments": {"a": "purchase"},
        "tasks": [{"id": "a", "modes": [{"id": "regular", "release": 0, "deadline": 1,
                                        "duration": 1, "cost": 100, "goals": 1}]}],
    })
    purchase = {"id": "purchase", "kind": "actual_expense", "amount": 1,
                "date": FIRST, "source": "虚构付款"}
    refund = {"id": "refund", "kind": "actual_refund", "amount": "0.25",
              "date": FIRST, "source": "虚构退款", "refund_of": "purchase"}
    yesterday = (TODAY - timedelta(days=1)).isoformat()
    opening = {"opening_date": FIRST, "covered_through": FIRST}
    reported = {"balance_includes_through": FIRST}
    cases = [
        ("replayed", 5, opening, [purchase]),
        ("pre_opening", 4, opening, [dict(purchase, date=yesterday)]),
        ("reported", 4, reported, [purchase]),
        ("partially_refunded", "4.75", opening, [purchase, refund]),
        ("amount_mismatch", "4.75", opening, [dict(purchase, amount="0.75")]),
    ]
    fixed = datetime.combine(TODAY, datetime.min.time(), tzinfo=UTC)
    rows = []
    for name, balance, basis, events in cases:
        data = resources().model_dump()
        data["cash"] = {"currency": "CNY", "opening_balance": balance, **basis, "events": events}
        state = ResourceState.model_validate(data)
        result = query(policy, state)
        with patch("psychohistory.decision_conversation_api.datetime") as clock:
            clock.now.return_value = fixed
            scheduled = schedule.evaluate(state)
        rows.append({
            "case": name,
            "cash_basis": result["cash_basis"],
            "fee_payment_evidence": result["fee_payment_evidence"],
            "policy_status": result["status"],
            "policy_worst_cash": [row["worst_cash"] for row in result.get("frontier", [])],
            "schedule_budget_minor": scheduled.get("budget_minor"),
            "schedule_status": scheduled["status"],
            "schedule_reason": scheduled["reason"],
            "schedule_witness": scheduled.get("witness") is not None,
        })
    print(json.dumps(rows, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
