from hashlib import sha256
from pathlib import Path

import pytest

from psychohistory.decision_parser_registry import RawTurn, _ground
from psychohistory.decision_structured_language import load_candidate


MODELS = Path(__file__).resolve().parents[1] / "models"


@pytest.fixture(scope="module")
def models():
    paths = [MODELS / f"{name}.json" for name in ("v15_declared_unit_fusion_zh", "v15_estimate_roles_fusion_zh")]
    return [load_candidate(path, sha256(path.read_bytes()).hexdigest()) for path in paths]


@pytest.mark.parametrize(("text", "metric", "operator", "estimate"), [
    ("休息厅的降噪费用预估着是四百元。", "降噪费用", "是", "预估着"),
    ("隔声板的吸水量估算着有二十克。", "吸水量", "有", "估算着"),
    ("庭院灌溉的蓄水量估摸着为三升。", "蓄水量", "为", "估摸着"),
    ("大约包装容量最多两升。", "包装容量", "最多", "大约"),
    ("大概通行附加费只要十九美元。", "通行附加费", "只要", "大概"),
])
def test_exact_estimate_phrase_and_metric_are_disjoint_without_promoting_authority(models, text, metric, operator, estimate):
    old, new = models
    raw = RawTurn(text, "test-estimate", 1, 0, 1)
    [before], [after] = (_ground(text, model.parse(raw)) for model in (old, new))
    assert after["kind"] == "none" and after["reading"] == "estimated"
    assert after["parts"]["quantity"] == before["parts"]["quantity"]
    assert after["parts"].get("subject") == before["parts"].get("subject")
    assert after["parts"]["metric"]["source"] == metric and after["parts"]["operator"]["source"] == operator
    [cue] = [scope for scope in after["scopes"] if scope["kind"] == "uncertainty"]
    location = after["parts"]["metric"]["span"]
    assert cue["source"] == estimate
    assert cue["span"]["end"] <= location["start"] or location["end"] <= cue["span"]["start"]


@pytest.mark.parametrize("text", [
    "费用估摸着有三百元，这是采购员说的。",
    "「大约光学」的耗材费有五百元。",
    "河岸社团的预算估算有三百元。",
    "可能性评估成本有二百元。",
    "若管道堵塞，料箱泡水量估摸着有六升。",
    "隔声板的吸水量粗略估算着有二十克。",
    "隔声板的吸水量暂且估算着有二十克。",
    "隔声板的吸水量据工头估算着有二十克。",
    "据传隔声板的吸水量估算着有二十克。",
    "隔声板的吸水量估算着有二十克仅适用于湿天。",
    "大约光学耗材费有五百元。",
    "大约包装容量最多“两升”。",
    "预计隔声板的吸水量估算着有二十克。",
    "大概通行附加费若十九美元就能通关。",
    "大概通行附加费只要十九美元才准进站。",
    "也许常温测试费只有三百元吗？",
    "乙馆的清洁费用估算着有十元，相机电池预计有五十克。",
])
def test_boundary_recovery_withholds_cross_scope_quotes_and_ambiguous_nominals(models, text):
    raw = RawTurn(text, "test-estimate-controls", 1, 0, 1)
    old, new = models
    assert new.parse(raw) == old.parse(raw)
