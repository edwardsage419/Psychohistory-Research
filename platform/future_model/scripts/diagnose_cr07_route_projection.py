"""Exercise an isolated route-constraint overlay using the native numeric gate."""
from copy import deepcopy
from itertools import product
import json
from types import SimpleNamespace

from psychohistory.decision_feasibility import evaluate
from psychohistory.decision_language import interpret
from psychohistory.decision_semantics import blocking_obligations
from psychohistory.decision_v05 import DecisionStateV05

ROUTE = "周末任何一套都必须离车站步行十分钟以内。"
UNRELATED = "必须拿到单位盖章。"
VALUES = {"pass": (8, 10), "cross": (9, 11), "fail": (11, 12), "missing": None}
EXPECTED = {"pass": "ACCEPT", "cross": "UNRESOLVED", "fail": "REJECT", "missing": "UNRESOLVED"}


def run():
    semantic = interpret(ROUTE, compose=True)["semantic"]
    [frame] = semantic["frames"]
    route = frame["destination_bound"]
    assert route["scope"]["source"] == "任何一套都" and route["time_scope"]["source"] == "周末"
    [obligation] = [row for row in semantic["obligations"] if row["hard"]]
    assert obligation["span"] == frame["span"] and obligation["source"] == frame["source"]
    supplied = deepcopy(semantic)
    supplied["raw_turn"] = {"revision": 7}
    other = interpret(UNRELATED, compose=True)["semantic"]
    other["raw_turn"] = {"revision": 8}
    assert len(blocking_obligations([supplied, other], [], [])) == 2
    remaining = blocking_obligations([supplied, other], [], [], scoped_spans={7: [frame["span"]]})
    assert len(remaining) == 1 and remaining[0]["source"] == UNRELATED.rstrip("。")
    same_text_later = {**supplied, "raw_turn": {"revision": 9}}
    remaining_duplicate = blocking_obligations([supplied, same_text_later], [], [], scoped_spans={7: [frame["span"]]})
    assert len(remaining_duplicate) == 1

    checks = []
    for first, second in product(VALUES, repeat=2):
        options = []
        for label, name in zip(("a", "b"), (first, second)):
            reading = VALUES[name]
            measurements = {}
            if reading is not None:
                measurements["route"] = {"lower": reading[0], "upper": reading[1], "unit": "minute",
                                         "kind": "fact", "source": "虚构已核对区间"}
            options.append({"id": label, "label": label, "measurements": measurements})
        plan = DecisionStateV05(decision_id="0" * 32, revision=1, question="核对两套方案", confirmed=True, options=options,
                                constraints=[{"id": "route", "label": "周末车站步行", "unit": "minute",
                                              "threshold": route["duration"]["lower"], "operator": "<=",
                                              "source": frame["source"]}])
        output = evaluate(SimpleNamespace(state=plan))["feasibility"]
        statuses = [row["status"] for row in output]
        assert statuses == [EXPECTED[first], EXPECTED[second]]
        checks.append({"fixture": [first, second], "option_outcomes": statuses})
    return {"cases": checks, "unrelated_blocker_preserved": True, "same_text_other_revision_preserved": True}


if __name__ == "__main__":
    print(json.dumps(run(), indent=2))
