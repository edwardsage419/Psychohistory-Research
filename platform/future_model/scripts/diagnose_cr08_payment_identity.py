"""Finite research comparison of paid commitments and independently confirmed progress."""
from collections import Counter
from datetime import date
from itertools import product
import json

from psychohistory.decision_resources import JointResourceInput, ResourceState, _joint_cash

from psychohistory.decision_joint_schedule import (
    ScheduleMode, ScheduleProblem, ScheduleTask, solve_joint_schedule,
)

# Minor currency units. One preparatory task and one dependent submission.
PREP_COST, SUBMIT_COST = 2000, 3500


def solve(budget, completed, qualified_payment):
    tasks = []
    if not completed:
        tasks.append(ScheduleTask("prep", (ScheduleMode("standard", 0, 1, 1, 0 if qualified_payment else PREP_COST, 0),)))
    tasks.append(ScheduleTask("submit", (ScheduleMode("standard", 1, 2, 1, SUBMIT_COST, 1),),
                              () if completed else ("prep",)))
    return solve_joint_schedule(ScheduleProblem(2, budget, 1, tuple(tasks)))


def qualification(case):
    day = date(2026, 11, 29)
    paid_id = "other" if case == "wrong_id" else "payment"
    events = [] if case == "absent" else [
        {"id": paid_id, "kind": "actual_expense", "amount": "10" if case == "partial" else "20",
         "source": "fictional receipt", "date": day},
    ]
    if case == "refunded":
        events.append({"id": "refund", "kind": "actual_refund", "amount": "20", "date": day,
                       "source": "fictional refund", "refund_of": "payment"})
    allocations = {"a": [{"id": "prep", "amount": "20", "due": day, "reflected_payment_id": "payment"}], "b": []}
    if case == "duplicate":
        allocations["b"] = [{**allocations["a"][0], "id": "other-prep"}]
    state = ResourceState.model_validate({
        "as_of": day, "reserve": "20",
        "cash": {"currency": "CNY", "opening_balance": "80", "opening_date": day,
                 "covered_through": day, "events": events},
        "options": [{"option_id": name, "future_cost": "0"} for name in ("a", "b")],
    })
    request = JointResourceInput(confirmed=True, option_ids=["a", "b"], cash_allocations=allocations)
    result = _joint_cash(state, request, state.options, day)
    return result.get("reason", result["status"])


def main():
    cases = ("absent", "exact", "wrong_id", "partial", "refunded", "duplicate")
    cash_results = {case: qualification(case) for case in cases}
    assert cash_results == {
        **dict.fromkeys(("absent", "wrong_id", "partial", "refunded"), "PAYMENT_RECONCILIATION_REQUIRED"),
        "exact": "FEASIBLE", "duplicate": "PAYMENT_LINKED_TWICE",
    }
    tally = Counter()
    for budget, completed, payment in product(range(3000, 6001, 500), (False, True), cases):
        if completed and payment != "exact":
            # Completion is physical evidence, even when financial closeout is unknown.
            tally["needs_financial_review"] += 1
            continue
        qualified = cash_results[payment] == "FEASIBLE"
        witness = solve(budget, completed, qualified)
        # The two fixed windows do not overlap. Independent exact cost comparison.
        expected_cost = SUBMIT_COST + (PREP_COST if not completed and not qualified else 0)
        assert (witness is not None) == (budget >= expected_cost)
        tally["checked"] += 1
        if witness:
            placements = [item.task_id for item in witness.placements]
            assert placements == (["submit"] if completed else ["prep", "submit"])
            assert witness.cost == expected_cost
            tally["feasible"] += 1
        if payment == "exact" and not completed and witness:
            tally["paid_but_predecessor_retained"] += 1
        if not qualified and payment != "absent" and budget >= SUBMIT_COST and not witness:
            tally["would_false_pass_if_any_payment_cleared_cost"] += 1
    print(json.dumps({"cash_qualification": cash_results, "schedule_controls": dict(sorted(tally.items()))}, indent=2))


if __name__ == "__main__":
    main()
