"""Synthetic development probes for the shared conversation host."""
from hashlib import sha256

import pytest

from psychohistory.contracts import canonical
from psychohistory.decision_conversation import ConversationHub
from psychohistory.decision_conversation_api import Correction


def start(hub, question):
    return hub.start(question, release=True)


def follow(hub, view, text):
    return hub.turn(view["session_id"], view["revision"], text, session_instance=view["session_instance"])


def test_duration_enters_existing_native_gate():
    hub = ConversationHub()
    view = start(hub, "步行最多十五分钟。方案甲：步行一刻钟。方案乙：步行十六分钟。")
    assert view["analysis"] is None
    assert any(m["method"] == "c028_interval_feasibility@1.0.0" for m in view["knowledge"]["methods"])
    reviewed = hub.confirm(
        view["session_id"], view["revision"], session_instance=view["session_instance"], accept_context=True,
        claim_ids=[c["id"] for c in view["claims"] if c["status"] == "PROVISIONAL"],
        option_ids=[o["id"] for o in view["options"]],
    )
    assert {r["label"]: r["status"] for r in reviewed["analysis"]["feasibility"]} == {
        "方案甲": "ACCEPT", "方案乙": "REJECT",
    }


def test_guard_and_owner_are_retained_without_promoting_reported_quantity():
    view = start(ConversationHub(), "如果场地开放，我就参加；教练的训练时间最多四十分钟。")
    turn = view["semantic"]["turns"][-1]
    assert any(o["condition"] == "如果场地开放" and not o["hard"] for o in turn["obligations"])
    assert any(o["subject"] == "教练" for o in turn["obligations"])
    assert not any(c["field"].startswith("duration") for c in view["claims"])


def test_edit_suggests_exact_prior_semantic_anchor():
    hub = ConversationHub()
    before = start(hub, "候车最多二十分钟。")
    after = follow(hub, before, "候车上限改为十二分钟。")
    old, new = after["semantic"]["turns"]
    [link] = new["edits"]
    assert link["status"] == "PROPOSED_TARGET"
    assert link["prior_ids"] == [old["frames"][0]["id"]]
    assert not after["analysis"]


@pytest.mark.parametrize("original,change", [
    ("我每周工时最多四十小时。", "如果项目获批，每周工时上限改为三十五小时。"),
    ("如果项目获批，每周工时最多四十小时。", "如果客户确认，每周工时上限改为三十五小时。"),
    ("如果项目获批，每周工时最多四十小时。", "每周工时上限改为三十五小时。"),
    ("预算最多四百元。", "下个月预算改为三百元。"),
    ("本月预算最多四百元。", "下个月预算改为三百元。"),
    ("本月预算最多四百元。", "预算改为三百元。"),
    ("每月预算最多四百元。", "每周预算上限改为三百元。"),
])
def test_edit_does_not_propose_a_prior_frame_from_another_guard_or_horizon(original, change):
    hub = ConversationHub()
    before = start(hub, original)
    after = follow(hub, before, change)
    [edit] = after["semantic"]["turns"][-1]["edits"]
    assert edit["status"] == "UNRESOLVED_TARGET"
    assert not edit.get("prior_ids")
    assert after["analysis"] is None
    assert not any(item["status"] == "USER_CONFIRMED" for item in after["claims"])


@pytest.mark.parametrize("original,change", [
    ("如果项目获批，每周工时最多四十小时。", "如果项目获批，每周工时上限改为三十五小时。"),
    ("本月预算最多四百元。", "本月预算改为三百元。"),
    ("我每周工时最多四十小时。", "每周工时上限改为三十五小时。"),
])
def test_same_scope_edits_keep_the_original_proposal_identity(original, change):
    hub = ConversationHub()
    before = start(hub, original)
    after = follow(hub, before, change)
    old, new = after["semantic"]["turns"]
    [edit] = new["edits"]
    assert edit["status"] == "PROPOSED_TARGET"
    assert edit["prior_ids"] == [old["frames"][0]["id"]]
    assert edit["prior_source_revision"] == before["revision"]
    assert edit["authority"] == "NONE" and after["analysis"] is None


def review(hub, view, **kwargs):
    return hub.confirm(
        view["session_id"], view["revision"], session_instance=view["session_instance"], accept_context=True,
        claim_ids=[c["id"] for c in view["claims"] if c["status"] == "PROVISIONAL"],
        option_ids=[o["id"] for o in view["options"]],
        **kwargs,
    )


def test_interval_meets_strictness_without_midpoint_shortcut():
    hub = ConversationHub()
    view = start(hub, "等候必须在18分钟以内。方案甲：等待十到二十分钟。方案乙：等候十分钟。")
    checked = review(hub, view)
    assert {row["label"]: row["status"] for row in checked["analysis"]["feasibility"]} == {
        "方案甲": "UNRESOLVED", "方案乙": "ACCEPT",
    }


def test_revision_rechecks_same_metric_and_preserves_original():
    hub = ConversationHub()
    original = review(hub, start(hub, "走路最多15分钟。方案甲：步行15分钟。方案乙：步行12分钟。"))
    old = next(c for c in original["claims"] if c["field"] == "duration_walk_max")
    revised = follow(hub, original, "步行上限改为十二分钟。")
    new = next(c for c in revised["claims"] if c["kind"] == "revision")
    assert revised["analysis"] is None and new["prior_ids"] == [old["id"]]
    corrected = review(hub, revised, corrections=[Correction(claim_id=new["id"], supersedes=old["id"])])
    assert {row["label"]: row["status"] for row in corrected["analysis"]["feasibility"]} == {
        "方案甲": "REJECT", "方案乙": "ACCEPT",
    }
    assert {c["id"]: c["status"] for c in corrected["claims"]}[old["id"]] == "SUPERSEDED"


def test_calculation_evidence_identifies_installed_method_and_exact_revised_input():
    hub = ConversationHub()
    question = "走路最多15分钟。方案甲：步行15分钟。方案乙：步行12分钟。"
    original = review(hub, start(hub, question))
    old = next(item for item in original["claims"] if item["field"] == "duration_walk_max")
    first = original["analysis"]["calculation_evidence"]
    gate = next(item for item in first["methods"] if item["method"] == "c028_interval_feasibility@1.0.0")
    assert gate["source_status"] == "MATCHED_REFERENCE_ONLY" and gate["authority"] == "NONE"
    assert gate["sources"][0]["current_verification"] == "VERIFIED"
    assert gate["sources"][0]["path"].endswith("C028_INTERVAL_HARD_CONSTRAINT_FEASIBILITY_2026-11-20.md")
    assert first["input_sha256"] == sha256(canonical(original["state"]).encode()).hexdigest()
    [constraint] = original["state"]["constraints"]
    loops = gate["checks"]
    assert len(loops) == 2 and all(item["constraint_id"] == constraint["id"] for item in loops)
    assert loops[0]["constraint_sha256"] == sha256(canonical(constraint).encode()).hexdigest()
    measured = original["state"]["options"][0]["measurements"][constraint["id"]]
    assert loops[0]["measurement_sha256"] == sha256(canonical(measured).encode()).hexdigest()
    assert loops[0]["status"] == "CERTAIN_PASS"

    draft = follow(hub, original, "步行上限改为十二分钟。")
    assert draft["analysis"] is None
    new = next(item for item in draft["claims"] if item["kind"] == "revision")
    final = review(hub, draft, corrections=[Correction(claim_id=new["id"], supersedes=old["id"])])
    second = final["analysis"]["calculation_evidence"]
    revised = next(item for item in second["methods"] if item["method"] == gate["method"])
    assert second["input_sha256"] != first["input_sha256"]
    assert revised["checks"][0]["constraint_sha256"] != loops[0]["constraint_sha256"]
    assert revised["checks"][0]["measurement_sha256"] == loops[0]["measurement_sha256"]
    assert revised["checks"][0]["status"] == "CERTAIN_FAIL"


def test_calculation_evidence_exposes_missing_catalog_and_missing_measurement(tmp_path):
    from psychohistory.decision_knowledge import KnowledgeIndex
    from psychohistory.decision_knowledge_planning import calculation_evidence
    from psychohistory.decision_v05 import DecisionStateV05

    hub = ConversationHub()
    question = "我该选「方案甲」，还是「方案乙」？步行最多十五分钟。方案甲：步行十二分钟。"
    view = review(hub, start(hub, question))
    evidence = calculation_evidence(DecisionStateV05.model_validate(view["state"]), view["analysis"],
                                    hub.hub.registry, KnowledgeIndex(tmp_path))
    gate = next(item for item in evidence["methods"] if item["method"] == "c028_interval_feasibility@1.0.0")
    assert gate["source_status"] == "REVIEW_REQUIRED" and gate["sources"] == []
    missing = next(item for item in gate["checks"] if item["option_id"] == view["state"]["options"][1]["id"])
    assert missing["status"] == "UNKNOWN" and missing["measurement_sha256"] is None


def test_calculation_evidence_binds_each_executed_methods_actual_scope_and_dependencies(tmp_path):
    from copy import deepcopy
    from psychohistory.decision_conversation_api import create_conversation_root, invoke

    hub = create_conversation_root(tmp_path)
    initial = start(hub, "比较可用方案的跨情景后悔和行动时机。")

    def score(value):
        return {"lower": value, "upper": value, "unit": "分", "kind": "synthetic", "source": "作者合成对照"}

    def cutoff(at, inclusive=True):
        return {"at": at, "inclusive": inclusive, "kind": "synthetic", "source": "作者合成期限"}

    amounts = {"a": 10, "b": 5, "c": 4}
    state = {**initial["state"], "confirmed": True, "constraints_confirmed": True, "deadline": "今天",
             "objectives": [{"id": "quality", "label": "分数", "unit": "分", "direction": "max"}],
             "options": [{"id": key, "label": key, "scores": {"quality": score(value)}} for key, value in amounts.items()],
             "scenario_basis": "同量纲效用", "scenarios": [{"id": "one", "label": "日间场景", "kind": "synthetic",
                "source": "作者合成对照", "utilities": {key: score(value) for key, value in amounts.items()}}],
             "timing": {"confirmed": True, "time_unit": "日", "time_origin": "现在", "horizon": cutoff(1),
                        "actions": {"a": {"cutoff": cutoff(0, False)}, "b": {}, "c": {}}}}

    def analyze(view, advanced):
        return invoke(hub, "analyze", {**{key: view[key] for key in ("session_id", "session_instance", "revision")},
                                      "state": advanced, "confirmed": True}, release=True)

    def save(view, epoch):
        return invoke(hub, "save", {**{key: view[key] for key in ("session_id", "session_instance", "revision")},
                                   "epoch": epoch, "save_confirmed": True}, release=True)

    def check(view, current):
        receipt = view["analysis"]["calculation_evidence"]
        attempted = {f'{method["model_id"]}@{method["version"]}': method for method in view["analysis"]["methods"]}
        executed = {key: value for key, value in attempted.items() if value["status"] == "EXECUTED"}
        traces = {method["method"]: method for method in receipt["methods"]}
        assert traces.keys() == executed.keys()
        assert receipt["version"] == "1.1.0" and receipt["authority"] == "NONE"
        assert receipt["input_sha256"] == sha256(canonical(view["state"]).encode()).hexdigest()
        for key, proof in traces.items():
            context = proof["arguments"]
            assert context["state_sha256"] == receipt["input_sha256"]
            assert proof["arguments_sha256"] == sha256(canonical({"method": key, **context}).encode()).hexdigest()
            assert context["prerequisite_results"] == {dependence: traces[dependence]["result_sha256"]
                                                       for dependence in executed[key].get("depends_on", ())}
        assert traces["c028_interval_feasibility@1.0.0"]["arguments"]["candidate_ids"] == ["a", "b", "c"]
        assert traces["timing_actions@1.0.0"]["arguments"]["candidate_ids"] == ["a", "b", "c"]
        for key in ("C029@1.0.0", "C030@1.0.0", "pareto@1.0.0"):
            assert traces[key]["arguments"]["candidate_ids"] == current
        assert executed["C029@1.0.0"]["result"]["leaders"] == [max(current, key=amounts.__getitem__)]
        return traces

    first = analyze(initial, state)
    assert first["analysis"]["temporal_scope"]["a"] == "EXPIRED"
    previous = check(first, ["b", "c"])
    epoch = hub.records.grant()["epoch"]
    saved = save(first, epoch)
    revised = deepcopy(first["state"])
    revised["timing"]["actions"]["a"]["cutoff"] = cutoff(1)
    after = analyze(first, revised)
    latest = check(after, ["a", "b", "c"])
    gate = "c028_interval_feasibility@1.0.0"
    regret = "C029@1.0.0"
    assert previous[gate]["result_sha256"] == latest[gate]["result_sha256"]
    assert previous[regret]["arguments_sha256"] != latest[regret]["arguments_sha256"]
    assert previous[regret]["result_sha256"] != latest[regret]["result_sha256"]
    assert save(after, epoch)["decision_id"] == saved["decision_id"]
    snapshots = hub.records.get(epoch, saved["decision_id"])["snapshots"]
    assert [item["analysis"]["calculation_evidence"] for item in snapshots] == [
        item["analysis"]["calculation_evidence"] for item in (first, after)
    ]


def test_nested_failed_method_cannot_replace_completed_outer_scope_receipts():
    from dataclasses import replace
    from psychohistory.decision_conversation_api import invoke
    from psychohistory.decision_feasibility import METHOD
    from psychohistory.decision_registry import DecisionRegistry
    from psychohistory.decision_v05 import DecisionHubV05

    class Inner(DecisionHubV05):
        def comparison_scope(self, state, feasible):
            return tuple(reversed(feasible)), []

    class Outer(DecisionHubV05):
        def analyze(self, state):
            self.original = state
            return super().analyze(state)

    shared = replace(METHOD, model_id="scope_probe", depends_on=(METHOD.key,), validate=lambda context: [],
                     execute=lambda context: {"summary": "合成执行探针", "order": [option.id for option in context.feasible]})
    inner_registry = DecisionRegistry()
    inner_registry.register(METHOD)
    inner_registry.register(shared)
    inner = Inner(registry=inner_registry)

    def fail_after_nested(context):
        inner.analyze(outer.original)
        raise ValueError("合成失败验证")

    outer_registry = DecisionRegistry()
    outer_registry.register(METHOD)
    outer_registry.register(shared)
    outer_registry.register(replace(shared, model_id="nested_failure", depends_on=(shared.key,), execute=fail_after_nested))
    outer = Outer(registry=outer_registry)
    hub = ConversationHub(hub=outer)
    view = start(hub, "核对已选方案。")
    state = {**view["state"], "confirmed": True, "constraints_confirmed": True, "deadline": "今天",
             "objectives": [{"id": "quality", "label": "分数", "unit": "分", "direction": "max"}],
             "options": [{"id": key, "label": key} for key in ("b", "a", "c")]}
    result = invoke(hub, "analyze", {**{key: view[key] for key in ("session_id", "session_instance", "revision")},
                                    "state": state, "confirmed": True}, release=True)["analysis"]
    attempted = {item["model_id"]: item for item in result["methods"]}
    assert attempted["nested_failure"]["status"] == "FAILED"
    receipts = {item["method"]: item for item in result["calculation_evidence"]["methods"]}
    assert set(receipts) == {METHOD.key, shared.key}
    assert receipts[shared.key]["arguments"]["candidate_ids"] == attempted["scope_probe"]["result"]["order"] == ["b", "a", "c"]


def test_receipt_snapshots_the_prerequisite_before_dependent_execution():
    from dataclasses import replace
    from psychohistory.decision_conversation_api import invoke
    from psychohistory.decision_feasibility import METHOD
    from psychohistory.decision_registry import DecisionRegistry
    from psychohistory.decision_v05 import DecisionHubV05

    returned = {"summary": "合成前置结果", "value": 1}
    source = replace(METHOD, model_id="receipt_source", depends_on=(METHOD.key,), validate=lambda context: [],
                     execute=lambda context: returned)

    def dependent(context):
        actual = context.results[source.key]["value"]
        returned["value"] = 2
        return {"summary": "合成下游结果", "observed": actual}

    registry = DecisionRegistry()
    registry.register(METHOD)
    registry.register(source)
    registry.register(replace(source, model_id="receipt_dependent", depends_on=(source.key,), execute=dependent))
    hub = ConversationHub(hub=DecisionHubV05(registry=registry))
    view = start(hub, "核对两个合成方案。")
    state = {**view["state"], "confirmed": True, "constraints_confirmed": True, "deadline": "今天",
             "objectives": [{"id": "quality", "label": "分数", "unit": "分", "direction": "max"}],
             "options": [{"id": key, "label": key} for key in ("a", "b")]}
    answer = invoke(hub, "analyze", {**{key: view[key] for key in ("session_id", "session_instance", "revision")},
                                    "state": state, "confirmed": True}, release=True)["analysis"]
    actual = {item["model_id"]: item["result"] for item in answer["methods"]}
    proofs = {item["method"]: item for item in answer["calculation_evidence"]["methods"]}
    assert returned["value"] == 2 and actual["receipt_source"]["value"] == actual["receipt_dependent"]["observed"] == 1
    assert proofs["receipt_dependent@1.0.0"]["arguments"]["prerequisite_results"] == {
        source.key: sha256(canonical(actual["receipt_source"]).encode()).hexdigest(),
    }


def test_ratio_reuses_same_gate_with_two_surface_units():
    hub = ConversationHub()
    view = start(hub, "准确率必须不低于九成。方案甲：准确率百分之九十一。方案乙：准确率89％。")
    checked = review(hub, view)
    assert {row["label"]: row["status"] for row in checked["analysis"]["feasibility"]} == {
        "方案甲": "ACCEPT", "方案乙": "REJECT",
    }


def test_interval_inherits_scale_along_with_display_unit():
    hub = ConversationHub()
    view = start(hub, "等候最多二十分钟。甲：排队两到三刻钟。乙：排队一刻钟。")
    checked = review(hub, view)
    assert {row["label"]: row["status"] for row in checked["analysis"]["feasibility"]} == {
        "甲": "REJECT", "乙": "ACCEPT",
    }


def test_brief_answer_binds_to_the_missing_option_and_metric():
    hub = ConversationHub()
    checked = review(hub, start(hub, "排队最多18分钟。甲：等候十五分钟。备选是甲、乙。"))
    assert checked["summary"]["focus"] == "duration_wait:乙"
    answered = follow(hub, checked, "二十分钟")
    [claim] = [c for c in answered["claims"] if c["source"] == "二十分钟"]
    assert (claim["subject"], claim["field"], claim["value"]) == ("乙", "duration_wait", "20")
    assert answered["analysis"] is None
    assert dict((r["label"], r["status"]) for r in review(hub, answered)["analysis"]["feasibility"]) == {
        "甲": "ACCEPT", "乙": "REJECT",
    }


def test_clock_edges_do_not_acquire_an_unstated_date():
    view = start(ConversationHub(), "必须在十一点半前签到，最早九点入场。")
    turn = view["semantic"]["turns"][-1]
    assert {(f["operator"], f["clock"]["local_time"]) for f in turn["frames"] if f.get("clock")} == {
        ("<", "11:30"), (">=", "09:00"),
    }
    assert not any(c["field"].startswith("duration_") for c in view["claims"])
    assert view["analysis"] is None


def test_invalid_sign_cannot_be_consumed_as_glue():
    hub = ConversationHub()
    view = start(hub, "步行最多-10分钟。甲：步行4分钟。乙：步行6分钟。")
    assert not any(c["field"] == "duration_walk_max" for c in view["claims"])
    assert review(hub, view)["analysis"] is None


def test_sentence_qualification_blocks_incomplete_typed_measurement():
    hub = ConversationHub()
    for qualification in ("不包括走到车站", "前提是晴天", "但只是估计"):
        view = start(hub, f"步行最多15分钟。甲：步行10分钟，{qualification}。乙：步行20分钟。")
        outcome = review(hub, view)
        assert not any(c["field"] == "duration_walk" and c["subject"] == "甲" for c in view["claims"])
        assert {r["label"]: r["status"] for r in outcome["analysis"]["feasibility"]}["甲"] == "UNRESOLVED"


def test_reported_actor_scope_carries_over_comma_to_options():
    hub = ConversationHub()
    view = start(hub, "步行最多15分钟。教练说，甲：步行10分钟，乙：步行20分钟。")
    checked = review(hub, view)
    assert not any(c["field"] == "duration_walk" for c in view["claims"])
    assert not checked["analysis"] or all(r["status"] == "UNRESOLVED" for r in checked["analysis"]["feasibility"])


def test_labeled_guard_prevents_unconditional_projection():
    hub = ConversationHub()
    view = start(hub, "步行最多15分钟。甲：如果天气好，步行10分钟。乙：步行20分钟。")
    assert dict((r["label"], r["status"]) for r in review(hub, view)["analysis"]["feasibility"]) == {
        "甲": "UNRESOLVED", "乙": "REJECT",
    }


def test_observation_challenge_revokes_use_of_stale_typed_fact():
    hub = ConversationHub()
    view = review(hub, start(hub, "步行最多15分钟。甲：步行10分钟。乙：步行20分钟。"))
    for update in ("甲：步行不是10分钟。", "甲：步行时间还没核实。"):
        challenged = follow(hub, view, update)
        result = review(hub, challenged)
        assert dict((r["label"], r["status"]) for r in result["analysis"]["feasibility"])["甲"] == "UNRESOLVED"
        view = result


def test_adjacent_colloquial_digits_do_not_turn_into_twenty_three():
    hub = ConversationHub()
    view = start(hub, "步行最多两三分钟。甲：步行10分钟。乙：步行20分钟。")
    assert not any(c["field"] == "duration_walk_max" for c in view["claims"])
    assert review(hub, view)["analysis"] is None


def test_repeated_constraint_then_explicit_revision_has_one_lineage():
    hub = ConversationHub()
    view = review(hub, start(hub, "步行最多15分钟。甲：步行10分钟。乙：步行20分钟。"))
    view = review(hub, follow(hub, view, "步行最多15分钟。"))
    view = follow(hub, view, "步行上限改为十二分钟。")
    [edit] = view["semantic"]["turns"][-1]["edits"]
    assert edit["status"] == "PROPOSED_TARGET"
    new = next(c for c in view["claims"] if c["kind"] == "revision")
    [prior] = new["prior_ids"]
    checked = review(hub, view, corrections=[Correction(claim_id=new["id"], supersedes=prior)])
    assert dict((r["label"], r["status"]) for r in checked["analysis"]["feasibility"]) == {
        "甲": "ACCEPT", "乙": "REJECT",
    }


def test_required_activity_of_one_option_is_not_a_personal_requirement():
    hub = ConversationHub()
    view = start(hub, "我不能搬家。方案甲：不需要搬家。方案乙：必须搬家。")
    result = review(hub, view)
    assert dict((r["label"], r["status"]) for r in result["analysis"]["feasibility"]) == {
        "方案甲": "ACCEPT", "方案乙": "REJECT",
    }


def test_clock_recognizer_keeps_decimal_duration_and_explicit_meridiem_distinct():
    hub = ConversationHub()
    view = start(hub, "步行最多四点五分钟。最晚下午三点到。")
    assert any(c["field"] == "duration_walk_max" and c["value"] == "4.5" for c in view["claims"])
    turn = view["semantic"]["turns"][-1]
    [clock] = [f for f in turn["frames"] if f.get("clock")]
    assert clock["clock"]["source"] == "下午三点"
    assert (clock["clock"]["local_time"], clock["operator"]) == ("15:00", "<=")
    assert not any(f.get("clock") for f in start(hub, "最晚123点签到。")["semantic"]["turns"][-1]["frames"])
