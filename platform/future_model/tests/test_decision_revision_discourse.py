from hashlib import sha256
from pathlib import Path

import pytest

from psychohistory.decision_parser_registry import RawTurn, _ground
from psychohistory.decision_structured_language import load_candidate


ROOT = Path(__file__).resolve().parents[1]
AUTHOR_CASES = [line.split("\t") for line in (ROOT / "data/cg02_revision_discourse_families.tsv").read_text().splitlines()
                if not line.startswith("#")]


@pytest.fixture(scope="module")
def candidates():
    paths = [ROOT / f"models/{name}.json" for name in ("v15_guard_sources_fusion_zh", "v15_revision_discourse_fusion_zh")]
    return [load_candidate(path, sha256(path.read_bytes()).hexdigest()) for path in paths]


@pytest.mark.parametrize(("family", "kind", "reading", "quantity", "marker", "target", "text"), AUTHOR_CASES)
def test_replacement_intent_requires_closed_source_and_exact_target(candidates, family, kind, reading,
                                                            quantity, marker, target, text):
    old, proposed = candidates
    raw = RawTurn(text, "revision-families", 1, 1, 0)
    before, after = (_ground(text, candidate.parse(raw)) for candidate in (old, proposed))
    if kind == "-":
        assert after == before, family
        return
    selected = [item for item in after if item["kind"] == kind and item["reading"] == reading
                and item["parts"]["quantity"]["source"] == quantity]
    [frame] = selected
    assert frame["parts"]["revision_marker"]["source"] == marker
    assert frame["parts"]["revision_target"]["source"] == target


@pytest.mark.parametrize("text", [
    "水间的冲洗时长以三十秒为准，旧值无效，但是稍后再确认。",
    "水间的冲洗时长以三十秒为准，已有合同作废。",
    "供水量旧值无效，请替换成四十五升之前先取得批准。",
    "据日志，供水量以二十五升为准，原数作废。",
    "如果供水量按旧值无效的情形处理，改成四十五升。",
    "供水量用二十九升作为更新值。这个提议没有核准。",
    "供水量以二十五升为准，旧值只是本月无效。",
    "并非要将过滤仓的供水量以二十五升为准，前值作废。",
    "无需将过滤仓的供水量以二十五升为准，前值作废。",
    "能否将过滤仓的供水量以二十五升为准，前值作废。",
    "合同载明过滤仓的供水量以二十五升为准，前值作废。",
    "东仓或西仓的供水量以二十五升为准，前值作废。",
    "东仓和西仓的供水量以二十五升为准，前值作废。",
    "蓝厅的美元物资费用拿三百加元当替代金额。",
    "供水量用二十九分钟作为更新值。",
    "过滤仓的供水量用五十公斤作为更新值。",
    "仓北的照明时长用四十公斤作为更新值。",
    "东仓的板材厚度用二十分钟作为更新值。",
    "仅用于演练的供水量以二十五升为准，旧值无效。",
    "尚待审核的供水量以二十五升为准，前值作废。",
    "仅限周末的供水量以二十五升为准，前值作废。",
    "过滤仓的日均供水量以二十五升为准，前值作废。",
    "把过滤仓的供水量以二十五升为准，前值作废。",
])
def test_revision_attachment_does_not_cross_disjoint_acts(candidates, text):
    old, proposed = candidates
    raw = RawTurn(text, "revision-controls", 1, 1, 0)
    assert proposed.parse(raw) == old.parse(raw)


def test_nested_ownership_keeps_a_distinct_subject_and_the_entire_target(candidates):
    _, proposed = candidates
    text = "东仓的涂层的生产费用拿三百加元当替代金额。"
    [frame] = _ground(text, proposed.parse(RawTurn(text, "nested-revision", 1, 1, 0)))
    assert frame["kind"] == "revision"
    assert {role: frame["parts"][role]["source"] for role in ("subject", "metric", "revision_target")} == {
        "subject": "东仓", "metric": "涂层的生产费用", "revision_target": "东仓的涂层的生产费用",
    }
