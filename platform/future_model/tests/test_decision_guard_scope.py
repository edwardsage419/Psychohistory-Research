from hashlib import sha256
from pathlib import Path

import pytest

from psychohistory.decision_parser_registry import RawTurn, _ground
from psychohistory.decision_scope_boundaries import reconcile_guard_speakers
from psychohistory.decision_sequence_language import _quantity_span
from psychohistory.decision_structured_language import hypotheses, load_candidate


MODEL = Path(__file__).resolve().parents[1] / "models/v15_closed_unit_sources_fusion_zh.json"


@pytest.fixture(scope="module")
def baseline():
    return load_candidate(MODEL, sha256(MODEL.read_bytes()).hexdigest())


def reconcile(baseline, text):
    original = baseline.parse(RawTurn(text, "guard-boundary", 1, 0, 1))
    structured = hypotheses(text, qualify_unit_tails=True, extended_dimensions=True, complete_quantity_frames=True)
    frames = {_quantity_span({"parts": item.parts}): item for item in structured}
    result = reconcile_guard_speakers(text, original, frames)
    _ground(text, result)
    return original, result


@pytest.mark.parametrize(("source", "guard", "relation"), [
    ("倘若许可证延后，禾仓的送达费用上限四百元。", "倘若许可证延后", "upper_inclusive"),
    ("倘若样品开封，青斜台的包裹重量必须低于两公斤。", "倘若样品开封", "upper_strict"),
    ("倘若访客分流，晚桥馆的等候时间不得超过十分钟。", "倘若访客分流", "upper_inclusive"),
    ("倘若供电中断，北湾站的转乘等待起码十六分钟。", "倘若供电中断", "lower_inclusive"),
])
def test_guard_opening_cannot_supply_a_speaker_and_keeps_the_exact_consequent(baseline, source, guard, relation):
    [prior], [current] = reconcile(baseline, source)
    assert prior["kind"] == "none" and prior["reading"] == "reported"
    assert current["kind"] == relation and current["reading"] == "conditional"
    expected = {key: part for key, part in prior["parts"].items() if key != "speaker"}
    assert current["parts"] == expected and current["parts"]["guard"]["source"] == guard
    assert current["scopes"] == [item for item in prior["scopes"] if item["kind"] != "speaker"]


@pytest.mark.parametrize("source", [
    "倘若北端停用，复印费至少低于五十元。",
    "倘若库房积水，报关员说明大禾港的等待时间起码二十分钟。",
    "倘若棋具破损，云帆教室的单次时长至少两小时。",
    "倘若库房封闭，北湾站的转乘等待起码十六分钟，这只是推测。",
    "倘若司机说故障，松下村的等待至少两分钟。",
    "“倘若供电中断”，北湾站的转乘等待起码十六分钟。",
    "倘若供电中断，北湾站的转乘等待起码十六分钟吗？",
    "据船长说明，倘若回程满载，柳湾船的换船间隔起码十一分钟。",
    "若是门窗关好，西栈的等待时间起码二十分钟。",
    "万一托运延误，西栈的等待时间起码二十分钟。",
    "倘若供电中断，北湾站的转乘等待起码十六分钟，这是站长通知的。",
    "倘若供电中断，北湾站的转乘等待起码十六分钟（站长通知）。",
    "倘若供电中断，北湾站的转乘等待起码十六分钟，周末不适用。",
    "倘若供电中断，北湾站的转乘等待起码十六分钟，另有独立要求。",
    "倘若供电中断，北湾站的转乘等待只在晴天起码十六分钟。",
    "倘若当初供电中断，北湾站的转乘等待起码十六分钟。",
    "倘若书社，北湾站的转乘等待起码十六分钟。",
    "倘若供电中断，前者的转乘等待起码十六分钟。",
    "倘若供电中断，北湾站的转乘等待起码增加十六分钟。",
    "倘若供电中断，北湾站的转乘等待起码十六分钟每人。",
    "倘若供电中断，北湾站的转乘等待起码十六分钟吧。",
    "倘若供电中断，北湾站的转乘等待似乎起码十六分钟。",
    "倘若供电中断，北湾站的转乘等待恐怕起码十六分钟。",
    "倘若供电中断，北湾站的转乘等待建议不超过十六分钟。",
    "倘若供电中断，北湾站的转乘等待按公告起码十六分钟。",
    "倘若供电中断，北湾站的转乘等待雨天才起码十六分钟。",
    "倘若供电中断，北湾站的转乘等待在雨天起码十六分钟。",
    "倘若供电中断，北湾站的转乘等待起码十六到二十分钟。",
])
def test_report_questions_and_other_material_scope_remain_intact(baseline, source):
    prior, current = reconcile(baseline, source)
    assert current == prior
