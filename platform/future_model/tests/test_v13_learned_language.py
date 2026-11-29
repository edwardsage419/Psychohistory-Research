from hashlib import sha256

import pytest

from psychohistory.decision_learned_language import (
    LABELS, load_model, model_document, register_candidate, sites,
)
from psychohistory.decision_parser_registry import RawTurn, compositional_registry
from psychohistory.decision_semantics import source_anchor


def test_learned_open_measurement_is_grounded_and_outside_authority(tmp_path):
    text = "苗圃的温室湿度上限定在百分之六十。"
    site, = sites(text)
    assert site.quantity["unit"] == "ratio"
    assert site.quantity["lower"] == "0.6"
    model = tmp_path / "model.json"
    model.write_bytes(model_document({"1:上": {"upper_inclusive": 4.0}}, "0" * 64))
    registry = compositional_registry()
    register_candidate(registry, load_model(model, sha256(model.read_bytes()).hexdigest()))
    old, learned = registry.propose(RawTurn(text, "test", 0, 0, 0))
    assert old["candidates"] == []
    assert learned["authority"] == "NONE"
    candidate, = learned["candidates"]
    assert candidate["kind"] == "upper_inclusive"
    assert candidate["parts"]["quantity"]["source"] == "百分之六十"
    assert "none" in LABELS

    with pytest.raises(ValueError, match="digest"):
        load_model(model, "0" * 64)


def test_quantity_sites_do_not_guess_ambiguous_currency_or_cross_clause_scope():
    assert sites("报价是$50。") == []
    text = "租金3000元，实际到账5000元。"
    quantity = sites(text)[1].quantity
    assert quantity["lower"] == "5000"
    assert quantity["anchor"] == source_anchor("5000元", text.index("5000元"), sha256(text.encode()).hexdigest())
    assert sites("好的。") == []
