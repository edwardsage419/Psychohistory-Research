from hashlib import sha256
from pathlib import Path

import pytest

from psychohistory.decision_parser_registry import RawTurn, _ground
from psychohistory.decision_structured_language import load_candidate


ROOT = Path(__file__).resolve().parents[1]
ROWS = [line.split("\t") for line in (ROOT / "data/cg02_equality_predicate_families.tsv").read_text().splitlines()
        if line and not line.startswith("#")]


@pytest.fixture(scope="module")
def candidates():
    names = ("v15_revision_discourse_fusion_zh", "v15_equality_constituents_fusion_zh")
    paths = [ROOT / f"models/{name}.json" for name in names]
    return [load_candidate(path, sha256(path.read_bytes()).hexdigest()) for path in paths]


@pytest.mark.parametrize(("family", "kind", "reading", "quantity", "metric", "operator", "time", "text"), ROWS)
def test_equality_and_approximation_keep_independent_anchored_constituents(candidates, family, kind, reading,
                                                                             quantity, metric, operator, time, text):
    old, proposed = candidates
    turn = RawTurn(text, "equality-predicates", 1, 0, 1)
    before, after = (_ground(text, model.parse(turn)) for model in (old, proposed))
    if kind == "-":
        assert before == after, family
        return
    [frame] = [item for item in after if item.get("parts", {}).get("quantity", {}).get("source") == quantity]
    assert (frame["kind"], frame["reading"]) == (kind, reading)
    assert frame["parts"]["metric"]["source"] == metric
    assert frame["parts"]["operator"]["source"] == operator
    if time != "-":
        assert frame["parts"]["time"]["source"] == time
        assert [part["source"] for part in frame["scopes"] if part["kind"] == "time"] == [time]
    if reading == "estimated":
        assert len([part for part in frame["scopes"] if part["kind"] == "uncertainty"]) == 1


@pytest.mark.parametrize("text", [
    "南库的包裹重量并没有定为六公斤。", "南库的包裹重量未实测为六公斤。",
    "南库的包裹重量不会恰为六公斤。", "南库的包裹重量暂定为六公斤。",
    "南库的包裹重量预定为六公斤。", "南库的包裹重量预约为六公斤。",
    "南库的包裹重量相差恰为六公斤。", "南库的包裹重量每周增加恰为六公斤。",
    "从五月开始以后南库的包裹重量约为六公斤。", "南库的周均包裹重量恰为六公斤。",
    "南库的包裹重量依供方确认恰为六公斤。", "南库的包裹重量昨天恰为六公斤。",
    "南库的包裹重量开门后恰为六公斤。", "从零月起南库的包裹重量定为六公斤。",
    "从十三月起，南库的包裹重量定为六公斤。",
    "南库的包裹重量及货架重量恰为六公斤。", "南库的运输距离换算时长恰为四公里。",
    "从五月开始往后南库的包裹重量约为六公斤。", "南库的包裹重量不含包装重量恰为六公斤。",
    "南库的包裹重量参考上月重量恰为六公斤。",
])
def test_equality_repair_does_not_absorb_operator_or_time_qualifiers(candidates, text):
    old, proposed = candidates
    raw = RawTurn(text, "equality-guards", 1, 0, 1)
    assert proposed.parse(raw) == old.parse(raw)
