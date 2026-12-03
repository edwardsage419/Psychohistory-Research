from itertools import product

import pytest

from psychohistory.decision_parser_registry import ParserRegistry, RawTurn
from psychohistory.decision_sequence_language import (
    SequenceModel, decode, decode_paths, register_sequence, tagged_spans,
)


def test_sequence_never_starts_or_switches_to_an_inside_tag():
    assert decode([{"I:subject": 9, "B:metric": 4}, {"I:subject": 9, "I:metric": 4}], {}) == [
        "B:metric", "I:metric",
    ]


def test_anchored_paths_equal_exhaustive_bio_scores_and_never_split_quantity():
    emissions = [{"I:metric": 12, "B:metric": 3, "O": 1}, {"B:quantity": 3},
                 {"I:quantity": 2, "O": 17}, {"B:metric": 1, "I:metric": 5, "B:quantity": 25}]
    transitions = {"^": {"O": 0.25}, "I:quantity": {"B:metric": 0.5}}
    anchors = ((1, 3),)
    expected = []
    for path in product(("O", "B:metric"), ("B:quantity",), ("I:quantity",), ("O", "B:metric")):
        score = sum(emissions[index].get(tag, 0) + transitions.get(parent, {}).get(tag, 0)
                    for index, (parent, tag) in enumerate(zip(("^", *path), path)))
        expected.append((score, list(path)))
    assert decode_paths(emissions, transitions, quantity_spans=anchors, width=3) == sorted(expected, reverse=True)[:3]
    for _, path in decode_paths(emissions, transitions, quantity_spans=anchors):
        assert [(lo, hi) for role, lo, hi in tagged_spans(path) if role == "quantity"] == list(anchors)


def test_anchored_search_is_bounded_and_deterministic():
    model = SequenceModel({"0:等": {"B:metric": 2}, "0:待": {"I:metric": 1}}, {}, {}, "test")
    expected = [("metric", 0, 2), ("quantity", 2, 5)]
    [(_, tags)] = model.tag_variants("等待五分钟", [(2, 5)], width=1)
    assert list(tagged_spans(tags)) == expected
    with pytest.raises(ValueError, match="overlap"):
        model.tag_variants("等待五分钟", [(2, 5), (3, 4)])
    with pytest.raises(ValueError, match="width"):
        model.tag_variants("等待五分钟", [(2, 5)], width=20)
    assert model.tag_variants("量" * 801, ()) == []


def test_mixed_role_constraints_keep_exact_edges_even_with_favored_inside_tags():
    emissions = [
        {"B:metric": 3}, {"I:metric": 2}, {"I:metric": 20, "B:uncertainty": 3},
        {"I:uncertainty": 4}, {"I:uncertainty": 30, "B:operator": 5}, {"B:quantity": 2},
    ]
    some_roles = (("metric", 0, 2), ("uncertainty", 2, 4))
    expected = [
        (19, ["B:metric", "I:metric", "B:uncertainty", "I:uncertainty", "B:operator", "B:quantity"]),
        (14, ["B:metric", "I:metric", "B:uncertainty", "I:uncertainty", "O", "B:quantity"]),
    ]
    assert decode_paths(emissions, {}, quantity_spans=[(5, 6)], role_spans=some_roles, width=3) == expected
    with pytest.raises(ValueError, match="overlap"):
        decode_paths(emissions, {}, quantity_spans=[(5, 6)], role_spans=[("metric", 4, 6)])
    with pytest.raises(ValueError, match="role"):
        decode_paths(emissions, {}, role_spans=[("unregistered", 0, 1)])
    with pytest.raises(ValueError, match="role"):
        decode_paths(emissions, {}, role_spans=[("quantity", 0, 1)])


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
