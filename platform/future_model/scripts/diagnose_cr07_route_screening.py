"""Cross-check route identity qualification and exact interval feasibility."""
from collections import Counter
from itertools import product
import json

from diagnose_cr07_route_ledger import payload
from psychohistory.decision_feasibility import check_constraint
from psychohistory.decision_state import Constraint, Quantity


def key(row):
    return row["field"], row["subject"]


def check(bound, measurements):
    matches = [value for route, status, value in measurements
               if route == key(bound) and status == "USER_CONFIRMED"]
    if len(matches) != 1:
        return "UNKNOWN"
    constraint = Constraint(id="route", label=bound["subject"], threshold=bound["value"],
                            operator="<=", unit=bound["unit"], source=bound["source"])
    return check_constraint(constraint, matches[0], None)[0]


def main():
    bounds = [payload(text) for text in (
        "工作日必须离车站步行十五分钟以内。",
        "周末必须离车站步行十分钟以内。",
        "周末必须离诊所步行八分钟以内。",
    )]
    statuses = Counter()
    for bound, observation_route, interval, status in product(
        bounds, bounds, ((5, 5), (8, 10), (10, 15), (11, 12), (15, 16)),
        ("USER_CONFIRMED", "WITHDRAWN", "PROVISIONAL"),
    ):
        lo, hi = interval
        value = Quantity(lower=lo, upper=hi, unit="minute", kind="fact", source="虚构区间观测")
        actual = check(bound, [(key(observation_route), status, value)])
        authorized = key(bound) == key(observation_route) and status == "USER_CONFIRMED"
        values = {minute <= int(bound["value"]) for minute in range(lo, hi + 1)}
        reference = ("UNKNOWN" if not authorized else "CERTAIN_PASS" if values == {True}
                     else "CERTAIN_FAIL" if values == {False} else "POSSIBLE")
        assert actual == reference
        statuses[actual] += 1
    value = Quantity(lower=5, upper=5, unit="minute", kind="fact", source="虚构点值")
    assert check(bounds[0], []) == "UNKNOWN"
    assert check(bounds[0], [(key(bounds[0]), "USER_CONFIRMED", value)] * 2) == "UNKNOWN"
    wrong = value.model_copy(update={"unit": "meter"})
    assert check(bounds[0], [(key(bounds[0]), "USER_CONFIRMED", wrong)]) == "UNKNOWN"
    print(json.dumps({"grid": sum(statuses.values()), "outcomes": dict(sorted(statuses.items())),
                      "missing_duplicate_and_wrong_unit": "UNKNOWN"}, indent=2))


if __name__ == "__main__":
    main()
