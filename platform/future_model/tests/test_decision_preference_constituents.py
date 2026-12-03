from hashlib import sha256
from pathlib import Path

import pytest

from psychohistory.decision_parser_registry import RawTurn, _ground
from psychohistory.decision_structured_language import load_candidate


ROOT = Path(__file__).resolve().parents[1]
ROWS = [line.split("\t") for line in (ROOT / "data/cg02_preference_constituent_families.tsv").read_text().splitlines()
        if line and not line.startswith("#")]


@pytest.fixture(scope="module")
def candidates():
    names = ("v15_equality_constituents_fusion_zh", "v15_preference_constituents_fusion_zh")
    paths = [ROOT / f"models/{name}.json" for name in names]
    return [load_candidate(path, sha256(path.read_bytes()).hexdigest()) for path in paths]


@pytest.mark.parametrize(("family", "reading", "quantity", "metric", "operator", "modal", "guard", "text"), ROWS)
def test_preference_predicate_keeps_its_target_without_extending_authority(candidates, family, reading, quantity,
                                                                          metric, operator, modal, guard, text):
    old, proposed = candidates
    raw = RawTurn(text, "preference-constituents", 1, 0, 1)
    before, after = (_ground(text, model.parse(raw)) for model in (old, proposed))
    if reading == "-":
        assert after == before, family
        return
    [frame] = [item for item in after if item["parts"]["quantity"]["source"] == quantity]
    assert (frame["kind"], frame["reading"]) == ("preference", reading)
    assert tuple(frame["parts"].get(role, {}).get("source", "-") for role in ("metric", "operator", "modal", "guard")) == (
        metric, operator, modal, guard,
    )
    if family == "self_target":
        assert frame["parts"]["owner"]["source"] in {"我", "我们", "本人"}


@pytest.mark.parametrize("text", [
    "旁白写着候审时长若能保持十分钟也不错。", "依供方确认候审时长若能保持十分钟也不错。",
    "等候时间和候审时长若能达到十分钟也不错。", "我更希望把路程和等待时间控制在十分钟左右。",
    "我更希望把场馆开放后的候审时长控制在十分钟左右。", "我更希望把去年的候审时长控制在十分钟左右。",
    "禁止候审时长若能保持十分钟也不错。", "如果当初场馆开放，候审时长若能保持十分钟也不错。",
    "我不赞成候审时长若能保持十分钟也不错。", "请问候审时长若能保持十分钟也不错。",
    "同事坦言候审时长若能保持十分钟也不错。", "仅作对照候审时长若能保持十分钟也不错。",
    "如果我在替别人发言，我希望把候审时长保持在十分钟左右。",
    "如果我照脚本念，我希望把候审时长保持在十分钟左右。",
    "仅当场馆开放时的候审时长若能保持十分钟也不错。",
    "通电后候审时长若能保持十分钟也不错。", "我希望把开机后候审时长保持在十分钟左右。",
    "按会议纪要候审时长若能保持十分钟也不错。", "同事推荐候审时长若能保持十分钟也不错。",
    "想确认候审时长若能保持十分钟也不错。", "本例候审时长若能保持十分钟也不错。",
    "如果如果场馆开放，我希望把候审时长保持在十分钟左右。",
    "店主留言候审时长若能保持十分钟也不错。", "纪要原文是候审时长若能保持十分钟也不错。",
    "口播台词是候审时长若能保持十分钟也不错。", "我反对候审时长若能保持十分钟也不错。",
    "如果这是测试样例并且设备恢复，我希望把候审时长保持在十分钟左右。",
    "如果剧本中场馆开放，我希望把候审时长保持在十分钟左右。",
])
def test_preference_repair_does_not_absorb_attribution_scope_or_other_metrics(candidates, text):
    old, proposed = candidates
    raw = RawTurn(text, "preference-guard-controls", 1, 0, 1)
    assert proposed.parse(raw) == old.parse(raw)
