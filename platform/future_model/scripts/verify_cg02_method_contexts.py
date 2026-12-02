"""Replay the actual prerequisites and scopes of locally executed decision methods."""

import argparse
import asyncio
from copy import deepcopy
from decimal import Decimal
from hashlib import sha256
from itertools import product
import json
from pathlib import Path

from evaluate_v07_public import bind
from psychohistory.contracts import canonical
from psychohistory.decision_registry import Context
from psychohistory.decision_v05 import DecisionStateV05, v05_registry
from verify_v14_runtime import authenticated_api, offline_cli


GATE = "c028_interval_feasibility@1.0.0"
POINT_REGRET = "C029@1.0.0"
INTERVAL_REGRET = "C030@1.0.0"
TIMING = "timing_actions@1.0.0"


def digest(value):
    return sha256(canonical(value).encode()).hexdigest()


def score(lower, upper=None):
    return {"lower": lower, "upper": lower if upper is None else upper,
            "unit": "分", "kind": "synthetic", "source": "自编计算对照"}


def cutoff(at, inclusive=True):
    return {"at": at, "inclusive": inclusive, "kind": "synthetic", "source": "自编期限对照"}


def case(state):
    points = ({"a": 10, "b": 6, "c": 4}, {"a": 8, "b": 3, "c": 7})
    return {**state, "confirmed": True, "constraints_confirmed": True, "deadline": "今天",
            "objectives": [{"id": "quality", "label": "质量", "unit": "分", "direction": "max"}],
            "options": [{"id": key, "label": key, "scores": {"quality": score(value)}} for key, value in points[0].items()],
            "scenario_basis": "同量纲效用", "scenario_dependence": "rectangle",
            "scenario_dependence_source": "作者为可复算对照声明区间独立",
            "scenarios": [{"id": f"scenario_{index}", "label": f"情景{index}", "kind": "synthetic",
                           "source": "作者合成情景", "utilities": {key: score(value) for key, value in utilities.items()}}
                          for index, utilities in enumerate(points, 1)],
            "timing": {"confirmed": True, "time_unit": "日", "time_origin": "现在", "horizon": cutoff(1),
                       "actions": {"a": {"cutoff": cutoff(0, False)}, "b": {}, "c": {}}}}


def enumerate_regret(state, ids):
    """Enumerate corner values independently of the engine's interval formula."""
    ranges = {key: [] for key in ids}
    for scenario in state["scenarios"]:
        endpoints = [(Decimal(scenario["utilities"][key]["lower"]), Decimal(scenario["utilities"][key]["upper"]))
                     for key in ids]
        losses = {key: [] for key in ids}
        for values in product(*endpoints):
            best = max(values)
            for key, value in zip(ids, values, strict=True):
                losses[key].append(best - value)
        for key, values in losses.items():
            ranges[key].append((min(values), max(values)))
    return {key: [str(max(values)) for values in zip(*pairs, strict=True)] for key, pairs in ranges.items()}


def verify(view, expected_current, *, intervals=False):
    state, analysis = view["state"], view["analysis"]
    proof = analysis["calculation_evidence"]
    assert proof["version"] == "1.1.0" and proof["authority"] == "NONE"
    assert proof["input_sha256"] == analysis["input_hash"] == digest(state)
    trusted = DecisionStateV05.model_validate(state)
    options = {item.id: item for item in trusted.options}
    registry = v05_registry()
    executed = {f'{item["model_id"]}@{item["version"]}': item for item in analysis["methods"] if item["status"] == "EXECUTED"}
    by_method = {item["method"]: item for item in proof["methods"]}
    assert list(by_method) == list(executed)
    normalized = {}
    for key, receipt in by_method.items():
        arguments = receipt["arguments"]
        assert arguments["state_sha256"] == digest(state)
        assert receipt["arguments_sha256"] == digest({"method": key, **arguments})
        assert receipt["authority"] == "NONE" and receipt["result_sha256"] == digest(executed[key]["result"])
        specification = executed[key]
        model = registry.get(specification["model_id"], specification["version"])
        dependent = {item: executed[item]["result"] for item in model.depends_on}
        assert arguments["prerequisite_results"] == {item: digest(result) for item, result in dependent.items()}
        selected = arguments["candidate_ids"]
        expected = list(options) if key == GATE or model.candidate_scope == "structural" else expected_current
        assert selected == expected
        feasible = () if arguments["candidate_source"] == "STATE_OPTIONS" else tuple(options[item] for item in selected)
        assert (arguments["candidate_source"] == "STATE_OPTIONS") == (key == GATE)
        context = Context(trusted, feasible, dependent)
        assert model.validate(deepcopy(context)) == []
        assert digest(model.execute(deepcopy(context))) == receipt["result_sha256"]
        normalized[key] = {"candidate_ids": selected, "prerequisite_results": arguments["prerequisite_results"],
                           "result_sha256": receipt["result_sha256"], "scope": receipt["scope"]}
    bounds = enumerate_regret(state, expected_current)
    assert executed[INTERVAL_REGRET]["result"]["worst_regret_bounds"] == bounds
    if intervals:
        assert POINT_REGRET not in by_method
    else:
        assert executed[POINT_REGRET]["result"]["worst_regret"] == {key: pair[0] for key, pair in bounds.items()}
    assert analysis["temporal_scope"]["a"] == ("FEASIBLE" if "a" in expected_current else "EXPIRED")
    assert TIMING in normalized
    winner = [key for key, pair in bounds.items() if Decimal(pair[1]) == min(Decimal(value[1]) for value in bounds.values())]
    assert executed[INTERVAL_REGRET]["result"]["leaders"] == winner
    return {"methods": normalized, "worst_regret_bounds": bounds, "leaders": winner}


async def replay(client):
    view = await client.request("start", {"question": "比较方案的跨情景后悔和行动时机。"})
    assert view["analysis"] is None
    view = await client.request("analyze", {**bind(view), "state": case(view["state"]), "confirmed": True})
    first = verify(view, ["b", "c"])
    previous_sha = view["analysis"]["calculation_evidence"]["input_sha256"]
    revised = deepcopy(view["state"])
    revised["timing"]["actions"]["a"]["cutoff"] = cutoff(1)
    view = await client.request("analyze", {**bind(view), "state": revised, "confirmed": True})
    second = verify(view, ["a", "b", "c"])
    assert view["analysis"]["calculation_evidence"]["input_sha256"] != previous_sha
    assert first["methods"][GATE] == second["methods"][GATE]
    assert first["leaders"] == ["c"] and second["leaders"] == ["a"]
    interval = deepcopy(view["state"])
    interval["scenarios"][1]["utilities"]["c"] = score(7, 12)
    view = await client.request("analyze", {**bind(view), "state": interval, "confirmed": True})
    third = verify(view, ["a", "b", "c"], intervals=True)
    assert third["worst_regret_bounds"]["a"] == ["0", "4"]
    await client.request("end", bind(view))
    return {"initial": first, "availability_revision": second, "interval_revision": third}


async def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("model", type=Path)
    parser.add_argument("sha256")
    args = parser.parse_args()
    receipts = {}
    for transport in (authenticated_api, offline_cli):
        async with transport(args.model.resolve(), args.sha256) as client:
            receipts[transport.__name__] = await replay(client)
    assert receipts["authenticated_api"] == receipts["offline_cli"]
    print(json.dumps({"sha256": digest(receipts), **receipts}, ensure_ascii=False, sort_keys=True, indent=2))


if __name__ == "__main__":
    asyncio.run(main())
