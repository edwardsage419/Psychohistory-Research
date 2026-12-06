"""Development regression of B04 against the fixed, public repository corpus."""
from pathlib import Path
import shutil

import pytest


ROOT = Path(__file__).resolve().parents[3]
MANIFEST = Path("research/decision_hub/2026-11-24-method-corpus-index/corpus_index.json")
POLICY = Path("docs/PUBLICATION_POLICY.md")
GATE_SOURCE = Path("research/decision_methods/C028_INTERVAL_HARD_CONSTRAINT_FEASIBILITY_2026-11-20.md")


def test_all_154_fixed_sources_are_indexed_from_verified_bytes():
    from psychohistory.decision_knowledge import KnowledgeIndex

    report = KnowledgeIndex(ROOT).report()
    assert report["manifest"]["actual_blob"] == "6862d5a2cd3c7eb3f2da9a85d79c8b3386f2a102"
    assert report["counts"]["indexed"] == 154
    assert report["counts"]["identity_verified"] == 154
    assert report["counts"]["byte_duplicates"] == 0
    assert report["counts"]["documented_duplicate_supplements"] == 1
    assert report["counts"]["historical_source_changes"] == 1
    assert len({row["path"] for row in report["documents"]}) == 154
    gate = next(row for row in report["documents"] if row["path"] == GATE_SOURCE.as_posix())
    assert gate["actual_blob"] == "7cb8d5e3631dd17c0650cec06139d88b5bfcc700"
    assert gate["licence"]["status"] == "NO_OPEN_LICENCE_DECLARED"


def test_full_text_search_finds_a_body_only_term_without_admitting_evidence():
    from psychohistory.decision_knowledge import KnowledgeIndex

    index = KnowledgeIndex(ROOT)
    result = index.search("CERTAIN_PASS point-estimate midpoint", 5)
    gate = next(hit for hit in result["hits"] if hit["card"]["path"] == GATE_SOURCE.as_posix())
    assert gate["relevance"] > 0
    assert "point-estimate midpoint" in gate["snippet"].lower()
    assert gate["card"]["fact_type"] == "PROJECT_RESEARCH_NOTE"
    assert gate["card"]["evidence_qualification"] == "RESEARCH_REFERENCE_ONLY"
    assert gate["card"]["applicability_boundary"]
    assert result["authority"] == "NONE"
    assert index.search("qasgfjuwxkz")["hits"] == []


def test_unverified_missing_symlink_and_unlisted_content_stay_out_of_search(tmp_path):
    from psychohistory.decision_knowledge import KnowledgeIndex

    for relative in (MANIFEST, POLICY, GATE_SOURCE):
        target = tmp_path / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT / relative, target)
    (tmp_path / GATE_SOURCE).write_text("<script>poisonlexicalx</script>", encoding="utf-8")
    scope = (tmp_path / GATE_SOURCE).parent
    (scope / "VOI_FOUR_SIGNAL_POLICIES_MAXIMIN_CERTIFICATE_2026-11-21.md").symlink_to(
        ROOT / GATE_SOURCE
    )
    (scope / "unlisted.md").write_text("poisonlexicalx", encoding="utf-8")

    index = KnowledgeIndex(tmp_path)
    report = index.report()
    assert report["status"] == "UNAVAILABLE"
    assert report["counts"]["identity_verified"] == 0
    assert report["counts"]["missing"] == 152
    assert report["counts"]["changed"] == 1
    assert report["counts"]["unreadable"] == 1
    assert report["unlisted_paths"] == ["research/decision_methods/unlisted.md"]
    assert index.search("poisonlexicalx")["hits"] == []


def test_modified_manifest_and_missing_publication_policy_fail_closed(tmp_path):
    from psychohistory.decision_knowledge import KnowledgeIndex

    for relative in (MANIFEST, GATE_SOURCE):
        target = tmp_path / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT / relative, target)
    assert KnowledgeIndex(tmp_path).report()["status"] == "UNAVAILABLE"
    with (tmp_path / MANIFEST).open("ab") as manifest:
        manifest.write(b" ")
    result = KnowledgeIndex(tmp_path).report()
    assert result["manifest"]["status"] == "CHANGED"
    assert result["counts"]["indexed"] == 0


@pytest.mark.parametrize("goal", ["我不需要判断方案是否违反底线", "猜出我的未来收入", "<script>confirm()</script>"])
def test_unclear_negated_and_injected_goals_never_select_a_method(goal):
    from psychohistory.decision_knowledge import discover_knowledge

    result = discover_knowledge(goal)
    assert result["authority"] == "NONE"
    assert result["methods"] == []


def test_goal_backchains_to_evidence_and_native_gate_before_comparison():
    from psychohistory.decision_knowledge import discover_knowledge

    result = discover_knowledge("比较各目标的优势", limit=1)
    assert result["status"] == "CANDIDATE"
    assert len(result["search"]["hits"]) == 1
    method, = result["methods"]
    assert method["method"] == "pareto@1.0.0"
    assert method["status"] == "NEEDS_SCOPE"
    assert method["frontier"][0]["id"] == "scope"
    tasks = {item["id"]: item for item in method["requirements"]}
    assert tasks["scores"]["category"] == "QUALIFIED_EVIDENCE"
    assert "gateReceipt" in tasks["scores"]["after"]
    assert method["authority"] == "NONE"


def test_changed_historical_source_requires_timing_method_review():
    from psychohistory.decision_knowledge import discover_knowledge

    result = discover_knowledge("比较现在行动和等待")
    method, = result["methods"]
    assert method["method"] == "timing_actions@1.0.0"
    assert method["status"] == "REVIEW_REQUIRED"
    assert method["frontier"][0]["id"] == "reviewSources"
    assert method["authority"] == "NONE"


def test_compositional_goal_keeps_concept_spans_and_compares_interval_regret():
    from psychohistory.decision_knowledge import discover_knowledge

    goal = "想看看各个情景里的效用上下界会怎样影响最坏后悔"
    method, = discover_knowledge(goal)["methods"]
    assert method["method"] == "C030@1.0.0"
    assert method["status"] == "NEEDS_SCOPE"
    assert method["authority"] == "NONE"
    assert "intervalUtilities" in {item["id"] for item in method["requirements"]}
    for anchor in method["discovery"]["concepts"]:
        assert goal[anchor["span"]["start"]:anchor["span"]["end"]] == anchor["source"]
    reference, = [card for card in method["reference_cards"] if "C030_INTERVAL" in card["path"]]
    assert reference["decision_evidence"] == "NOT_QUALIFIED"


def test_compositional_goals_disambiguate_methods_with_shared_sources():
    from psychohistory.decision_knowledge import discover_knowledge

    result = discover_knowledge("我想对比多项指标的取舍；再看偏好权重变化会不会换一个首选")
    assert [row["method"] for row in result["methods"]] == ["pareto@1.0.0", "weight_sensitivity@1.0.0"]


def test_timing_question_retains_source_review_when_asked_as_a_choice():
    from psychohistory.decision_knowledge import discover_knowledge

    method, = discover_knowledge("要不要现在办理，还是晚点办理？")["methods"]
    assert method["method"] == "timing_actions@1.0.0"
    assert method["status"] == "REVIEW_REQUIRED"
    assert method["authority"] == "NONE"


def test_goal_can_reference_quoted_option_labels_without_using_quoted_concepts():
    from psychohistory.decision_knowledge import discover_knowledge

    goal = "请比较「马上等一等」和「后来」的各项目标取舍"
    assert [row["method"] for row in discover_knowledge(goal)["methods"]] == ["pareto@1.0.0"]


def test_interval_goal_requires_a_range_of_utilities_and_keeps_time_range_separate():
    from psychohistory.decision_knowledge import discover_knowledge

    goal = "请比较接下来一年的时间范围内最糟情景的后悔值"
    assert [row["method"] for row in discover_knowledge(goal)["methods"]] == ["C029@1.0.0"]


@pytest.mark.parametrize("goal", [
    "同事说：『请列一下。比较各目标的优势。』",
    "同事说：`请列一下。比较各目标的优势。`",
    "暂时不用看权重改变后会不会换首选",
    "如果获批，就帮我比较现在办还是等一等",
    "工会的报告提到各个情景里的最坏后悔",
])
def test_compositional_discovery_respects_negated_quoted_and_conditional_goals(goal):
    from psychohistory.decision_knowledge import discover_knowledge

    assert discover_knowledge(goal)["methods"] == []
