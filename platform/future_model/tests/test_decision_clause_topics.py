from hashlib import sha256
from pathlib import Path

import pytest

from psychohistory.decision_parser_registry import RawTurn, _ground
from psychohistory.decision_structured_language import load_candidate


MANIFEST = Path(__file__).resolve().parents[1] / "models" / "v15_clause_topic_fusion_zh.json"


@pytest.fixture(scope="module")
def model():
    return load_candidate(MANIFEST, sha256(MANIFEST.read_bytes()).hexdigest())


def readings(model, text):
    return _ground(text, model.parse(RawTurn(text, "test-topic", 1, 0, 1)))


@pytest.mark.parametrize(("source", "subject", "metric", "reading"), [
    ("至于恒湿耗时，谁也说不准是否达到三小时。", None, "恒湿耗时", "unknown"),
    ("关于蒲蓝航站的备降等待，不确定能否达到十八分钟。", "蒲蓝航站", "备降等待", "unknown"),
    ("说到雨桐台的换班间隔，大概为十三分钟。", "雨桐台", "换班间隔", "estimated"),
    ("关于东埠队的夜间复位时间，是十五分钟吗？", "东埠队", "夜间复位时间", "question"),
    ("至于零件盘的回温用时，请改为二十分钟。", "零件盘", "回温用时", "direct"),
])
def test_unique_explicit_topic_gives_a_quantity_roles_without_changing_assertion_status(model, source, subject, metric, reading):
    [candidate] = readings(model, source)
    parts = candidate["parts"]
    assert candidate["reading"] == reading and parts["topic"]["source"] == source.split("，")[0]
    assert parts.get("subject", {}).get("source") == subject and parts["metric"]["source"] == metric
    if reading == "direct":
        assert (candidate["kind"], parts["revision_target"]["source"]) == ("revision", f"{subject}的{metric}")
    else:
        assert candidate["kind"] == "none"


@pytest.mark.parametrize("source", [
    "关于晴廊站的误差值，工作人员说是三秒。",
    "关于蒲蓝航站的备降等待。大概为十三分钟。",
    "关于蒲蓝航站的备降等待，另外灯塔站实际花了十五分钟。",
    "关于蒲蓝航站的备降等待，其他情况未明，是十五分钟吗？",
    "关于蒲蓝航站的备降等待，是十五分钟还是三十分钟？",
    "关于如果临时开放的备降等待，是十五分钟吗？",
    "以下仅供参考。至于零件盘的回温用时，请改为二十分钟。",
    "关于蒲蓝航站的备降等待，同事说不确定是否达到三小时。",
    "「关于东埠队的夜间复位时间，是十五分钟吗？」",
])
def test_topic_does_not_cross_report_clause_explicit_conflicting_owner_or_multiple_values(model, source):
    assert all("topic" not in item["parts"] for item in readings(model, source))
