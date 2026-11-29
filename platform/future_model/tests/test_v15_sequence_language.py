from psychohistory.decision_parser_registry import ParserRegistry, RawTurn
from psychohistory.decision_sequence_language import (
    SequenceModel, decode, register_sequence,
)


def test_sequence_never_starts_or_switches_to_an_inside_tag():
    assert decode([{"I:subject": 9, "B:metric": 4}, {"I:subject": 9, "I:metric": 4}], {}) == [
        "B:metric", "I:metric",
    ]


def test_combined_scope_readback_is_source_grounded_and_has_no_authority():
    text = "若停业，下月费用大约三元"
    roles = {
        "若": "B:guard", "停": "I:guard", "业": "I:guard",
        "下": "B:time", "月": "I:time", "费": "B:metric", "用": "I:metric",
        "大": "B:uncertainty", "约": "I:uncertainty", "三": "B:quantity", "元": "I:quantity",
    }
    model = SequenceModel({f"0:{c}": {tag: 10} for c, tag in roles.items()}, {}, {}, "test")
    registry = ParserRegistry()
    register_sequence(registry, model)
    [parser] = registry.propose(RawTurn(text, "s", 1, 1, 0))
    [proposal] = parser["candidates"]
    assert parser["authority"] == "NONE"
    assert [(node["kind"], node["source"]) for node in proposal["scopes"]] == [
        ("guard", "若停业"), ("time", "下月"), ("uncertainty", "大约"),
    ]
    assert proposal["kind"] == "none"
    assert proposal["parts"]["metric"]["source"] == "费用"


def test_inline_condition_stays_in_composed_scope_when_grounded():
    text = "若停业耗时三"
    roles = {"若": "B:guard", "停": "I:guard", "业": "I:guard", "耗": "B:metric", "时": "I:metric",
             "三": "B:quantity"}
    model = SequenceModel({f"0:{c}": {tag: 10} for c, tag in roles.items()}, {}, {}, "test")
    registry = ParserRegistry()
    register_sequence(registry, model)
    [parser] = registry.propose(RawTurn(text, "s", 1, 1, 0))
    [item] = parser["candidates"]
    assert item["scopes"][0]["source"] == "若停业"
    assert item["reading"] == "conditional"
