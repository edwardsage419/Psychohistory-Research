"""Exact schedule sensitivity to one applied receipt while holding other inputs fixed."""

from .decision_schedule_components import ComponentScheduleSolver
from .decision_resources import MAX_CASH_AMOUNT


def applied_receipt_minor(resources, funding, result, digits):
    if funding is None or funding["status"] == "UNKNOWN" or not funding.get("ledger_receipt"):
        return None
    receipt_id = funding["ledger_receipt"]["event_id"]
    if receipt_id not in result.get("applied_event_ids", ()) or resources is None or resources.cash is None:
        return None
    event = next((item for item in resources.cash.events if item.id == receipt_id), None)
    if event is None or event.kind != "actual_income" or event.amount <= 0:
        return None
    amount = event.amount.scaleb(digits)
    return int(amount) if amount == amount.to_integral_value() else None


def _case(result, receipt):
    net_budget = result.get("budget_minor")
    return {"receipt_minor": str(receipt), "budget_minor": str(net_budget) if net_budget is not None else None,
            **{key: result.get(key) for key in ("status", "reason", "witness")}}


def _minimum_cost(result):
    if result["status"] == "FEASIBLE":
        return result["witness"]["cost"]
    if "budget_adjustment_minor" in result:
        return result["budget_minor"] + result["budget_adjustment_minor"]
    return None


def analyze_funding_sensitivity(request, resources, funding, today):
    result = {"scope": "TRACKED_RECEIPT_AMOUNT_ONLY", "authority": "NONE", "admission": "NOT_ADMITTED",
              "as_of": today.isoformat(), "currency": request.currency, "minor_unit_digits": request.minor_unit_digits,
              "threshold": None}
    if funding["status"] == "UNKNOWN":
        return {**result, "status": "UNKNOWN", "reason": funding["reason"]}
    optimizer = ComponentScheduleSolver() if request.solver == "component_frontier" else None
    options = {"funding": funding, "today": today, "component_solver": optimizer}
    actual = request.evaluate(resources, diagnose_budget=True, **options)
    if actual["status"] == "UNKNOWN":
        return {**result, "status": "UNKNOWN", "reason": actual["reason"]}
    receipt = applied_receipt_minor(resources, funding, actual, request.minor_unit_digits)
    if receipt is None:
        return {**result, "status": "UNKNOWN", "reason": "EXACT_APPLIED_RECEIPT_REQUIRED"}
    absent = request.evaluate(resources, assumed_receipt_minor=0, **options)
    base = actual["budget_minor"] - receipt
    result.update(funding_dependency=funding, current=_case(actual, receipt), without_receipt=_case(absent, 0))
    limit = MAX_CASH_AMOUNT * 10**request.minor_unit_digits
    minimum = _minimum_cost(actual)
    if minimum is None:
        max_cost = sum(max(mode.cost for mode in task.modes) for task in request.tasks)
        ceiling = min(max(1, max_cost - base), limit)
        relaxed = request.evaluate(resources, assumed_receipt_minor=ceiling, **options)
        if relaxed["status"] == "UNKNOWN":
            return {**result, "status": "UNKNOWN", "reason": relaxed["reason"]}
        minimum = _minimum_cost(relaxed)
    if minimum is None or minimum - base > limit:
        return {**result, "status": "NO_FEASIBLE_SCHEDULE", "reason": "NO_WITNESS_WITHIN_RECEIPT_LIMIT"}
    # Zero changes task eligibility, so solve the absent case independently.
    needed = max(1, minimum - base)
    return {**result, "status": "EXACT", "reason": None,
            "threshold": {"minimum_schedule_cost_minor": str(minimum), "minimum_positive_receipt_minor": str(needed)}}
