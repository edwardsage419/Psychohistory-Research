from hashlib import sha256
from pathlib import Path

import pytest

from psychohistory.decision_parser_registry import RawTurn, _ground
from psychohistory.decision_structured_language import load_candidate


MANIFEST = Path(__file__).resolve().parents[1] / "models" / "v15_declared_unit_fusion_zh.json"


@pytest.fixture(scope="module")
def model():
    return load_candidate(MANIFEST, sha256(MANIFEST.read_bytes()).hexdigest())


def readings(model, text):
    return _ground(text, model.parse(RawTurn(text, "test-declared-unit", 1, 0, 1)))


@pytest.mark.parametrize(("source", "value", "unit", "period"), [
    ("网架安装费用每月最多四千，币种为港元。", "4000", "HKD", "month"),
    ("物资箱的换料用时不得超过十二，计量单位为分钟。", "12", "minute", None),
    ("背景纸的宽度最少三，计量单位为厘米。", "3", "centimeter", None),
    ("木舱团的备用油量至少六十五，单位为升。", "65", "liter", None),
    ("电子元件采购费最多四百，币种为港元。", "400", "HKD", None),
    ("关于水桐岛的备件预留费用，预计是九千，币种为日元。", "9000", "JPY", None),
    ("关于旧渠的每周清理费用，预计是四千，币种为加元。", "4000", "CAD", "week"),
])
def test_explicit_unit_binds_the_value_and_period_with_independent_anchors(model, source, value, unit, period):
    [frame] = readings(model, source)
    assert frame["qualified_quantity"] == {"value": value, "unit": unit, "period": period}
    assert frame["parts"]["unit_declaration"]["source"] == source.split("，")[-1].removesuffix("。")
    assert frame["parts"]["unit"]["span"]["start"] > frame["parts"]["quantity"]["span"]["end"]
    assert frame["parts"].get("period", {}).get("source") == {"month": "每月", "week": "每周", None: None}[period]
    if "关于" in source:
        assert frame["parts"]["topic"]["source"] == source.split("，")[0]
        assert (frame["kind"], frame["reading"]) == ("none", "estimated")


@pytest.mark.parametrize("source", [
    "清理费用上限是四千，币种可能是加元。",
    "清理费用上限是四千美元，币种为加元。",
    "清理费用上限是负四千，币种为加元。",
    "按美元计价的耗材费最高四千，币种为加元。",
    "旧渠清理费用最多四千「美元」，币种为加元。",
    "旧渠清理费用最多四千 ＵＳＤ，币种为加元。",
    "旧渠清理费用最多「负」4000，币种为港元。",
    "旧渠清理费用最多“4800.5”，币种为港元。",
    "关于美元计价的旧渠清理费，预计是四千，币种为加元。",
    "旧渠清理费用最多四千每季度，币种为港元。",
    "旧渠清理费用最多四千每人，币种为港元。",
    "旧渠清理费用最多四千「每月」，币种为港元。",
    "关于旧渠的每周清理费，预计是每月四千，币种为加元。",
    "仓库费用未来三个月最多四千，币种为人民币。",
    "清理费用上限是四千，币种为元。",
    "清理费用上限是四千，单位为分钟。",
    "海平面的水温最多四十，币种为加元。",
    "清理费用上限是四千。币种为人民币。",
    "同事说清理费用上限是四千，币种为人民币。",
    "房租和接送费分别为六千和二千，币种为人民币。",
    "关于一家人的花销，预计是四千，另一笔款的币种为日元。",
])
def test_missing_conflicting_or_foreign_units_do_not_enter_the_proposal(model, source):
    assert all("qualified_quantity" not in item for item in readings(model, source))


def test_registry_rederives_the_declared_unit_and_period_from_raw_sources(model):
    text = "网架安装费用每月最多四千，币种为港元。"
    [frame] = model.parse(RawTurn(text, "forged-unit", 1, 0, 1))
    for change in ({"value": "400"}, {"unit": "USD"}, {"period": "week"}):
        forged = {**frame, "qualified_quantity": {**frame["qualified_quantity"], **change}}
        with pytest.raises(ValueError, match="anchored value, unit and period"):
            _ground(text, [forged])


def test_registry_rejects_a_real_subspan_of_the_original_decimal(model):
    text = "旧渠清理费每月最多4800.5，币种为港元。"
    [frame] = model.parse(RawTurn(text, "clipped-value", 1, 0, 1))
    original = frame["parts"]["quantity"]["start"]
    for source, offset in (("4800", 0), ("8", 1), ("5", 5)):
        anchored = {"source": source, "start": original + offset, "end": original + offset + len(source)}
        forged = {**frame, "parts": {**frame["parts"], "quantity": anchored},
                  "qualified_quantity": {**frame["qualified_quantity"], "value": source}}
        with pytest.raises(ValueError, match="requires its source"):
            _ground(text, [forged])
