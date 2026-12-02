from pathlib import Path

import pytest

from psychohistory.decision_language import interpret


FIXTURE = Path(__file__).resolve().parents[1] / "data/cg02_resource_availability.tsv"
CASES = [line.split("\t") for line in FIXTURE.read_text().splitlines() if line and not line.startswith("#")]


@pytest.mark.parametrize(("family", "resource", "amount", "unit", "cycle", "raw"), CASES,
                         ids=[f"{index}-{row[0]}" for index, row in enumerate(CASES)])
def test_resource_availability_requires_exact_quantity_scope_and_assertion(family, resource, amount, unit, cycle, raw):
    semantic = interpret(raw, compose=True)["semantic"]
    facts = [frame["availability"] for frame in semantic["frames"] if frame.get("availability")]
    if resource == "-":
        assert not facts
        return
    [fact] = facts
    assert (fact["resource"]["source"], fact["amount"]["lower"], fact["amount"]["upper"], fact["amount"]["unit"]) == (
        resource, amount, amount, unit,
    )
    period = fact["period"]
    assert (period["kind"], period["cycle"], period["direction"]) == ("CALENDAR_WINDOW", cycle, "current")
    assert fact["operator"] == "<=" and fact["authority"] == "NONE"
    assert not semantic["claim_candidates"]
    for anchor in (fact["resource"], fact["owner"], fact["predicate"], fact["amount"]["anchor"], period["anchor"]):
        span = anchor["span"]
        assert raw[span["start"]:span["end"]] == anchor["source"]


@pytest.mark.parametrize("raw", [
    "原文写着，我本月只有两天年假。",
    "老板回复，我本月只有两天年假。",
    "我本月只有两天年假，这是经理的说法。",
    "我本月只有两天年假，如果排班不变。",
    "排班不变的情况下，我本月只有两天年假。",
    "我本月只剩两天年假，不一定。",
    "我本月只有两天年假，这说法不对。",
    "我本月只有两天年假。那只是估计。",
    "原文写着。我本月只有两天年假。",
    "上文是引用。我本月只有两天年假。",
    "下周一做模型。这天我只有三公斤木料。",
    "2019年春节回老家。这年我只有两天年假。",
    "是明年一月份。这个月我只有两天年假。",
    "本月我只有两天年假，本月我只有三天调休，这两条只是示例。",
    "本月我只有两天年假，实际上是下个月。",
    "本月我只有两天年假。实际上是下个月。",
    "本月我只有两天年假。如果排班不变。",
    "排班不变的情况下。我本月只有两天年假。",
])
def test_owned_resource_roles_do_not_erase_adjacent_attribution_or_qualification(raw):
    frames = interpret(raw, compose=True)["semantic"]["frames"]
    assert not any(frame.get("availability") for frame in frames)
