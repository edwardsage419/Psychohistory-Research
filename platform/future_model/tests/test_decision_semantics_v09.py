import pytest

from psychohistory.decision_conversation import ConversationHub
from psychohistory.decision_conversation_math import evidence_number
from psychohistory.decision_evidence import ClaimInput
from psychohistory.decision_language import interpret


def _confirm(hub, view):
    return hub.confirm(
        view["session_id"], view["revision"], accept_context=True,
        claim_ids=[item["id"] for item in view["claims"] if item["status"] == "PROVISIONAL"],
        option_ids=[item["id"] for item in view["options"] if item["status"] == "PROVISIONAL"],
    )


@pytest.mark.parametrize(("language", "field", "operator"), [
    ("预算不要超过3000元", "cost_max", "<="),
    ("月薪别低于三千元", "income_min", ">="),
    ("每周工时不应高于４０小时", "hours_max", "<="),
    ("每周到岗切勿少于两天", "onsite_min", ">="),
    ("预算必须低于3000元", "cost_max", "<"),
    ("预算不可少于3000元", "cost_min", ">="),
    ("预算不准超过3000元", "cost_max", "<="),
    ("预算请勿超过3000元", "cost_max", "<="),
    ("每周工时不得多于40小时", "hours_max", "<="),
    ("每周到岗须多于两天", "onsite_min", ">"),
    ("预算小于或等于3000元", "cost_max", "<="),
    ("每周工时大于等于40小时", "hours_min", ">="),
])
def test_comparison_polarity_and_strictness_are_part_of_the_proposal(language, field, operator):
    result = interpret(language)
    [claim] = result["claims"]
    [obligation] = result["semantic"]["obligations"]
    assert (claim["field"], claim["operator"]) == (field, operator)
    assert (obligation["source"], obligation["operator"]) == (language, operator)


def test_inclusive_budget_reaches_native_feasibility_after_review():
    hub = ConversationHub()
    question = "我该选「方案甲」，还是「方案乙」？方案甲花3000.25元，方案乙花3000.26元。预算不要超过3000.25元。"
    started = hub.start(question)
    assert started["analysis"] is None
    checked = _confirm(hub, started)
    [limit] = checked["state"]["constraints"]
    assert (limit["id"], limit["operator"], limit["threshold"]) == ("talk-cost_max", "<=", "3000.25")
    assert {item["label"]: item["status"] for item in checked["analysis"]["feasibility"]} == {
        "方案甲": "ACCEPT", "方案乙": "REJECT",
    }


def test_review_prompt_names_the_hard_comparison_and_exact_amount():
    view = ConversationHub().start("预算不要超过3000.25元。")
    prompt = view["summary"]["question"]
    assert "预算不要超过3000.25元" in prompt
    assert "≤ 3000.25 元" in prompt and "必须满足" in prompt


def test_a_composed_negative_candidate_keeps_its_source_negation():
    [candidate] = interpret("预算不要超过3000元")["semantic"]["claim_candidates"]
    assert candidate["operator"] == "<=" and candidate["negation"] is True


@pytest.mark.parametrize("language", [
    "预算最好别超过3000元", "我希望预算最多3000元", "最好每周工时少于40小时",
    "每周到岗尽量少于两天",
])
def test_explicit_preferences_do_not_create_hard_bounds(language):
    result = interpret(language)
    assert any(item["field"] == "preference" and item["source"] == language for item in result["claims"])
    assert not any(item["field"].endswith(("_max", "_min")) for item in result["claims"])
    assert not result["semantic"]["obligations"]


@pytest.mark.parametrize("language", [
    "预算不一定要超过3000元", "预算并非不能超过3000元", "预算不必超过3000元",
    "预算可以超过3000元吗", "预算可以超过3000元", "是否每周最多到岗三天",
    "每周工时不得安排超过40小时", "预算别设置成超过3000元",
])
def test_uncertain_modal_scope_does_not_propose_a_numeric_bound(language):
    result = interpret(language)
    assert not result["claims"]
    [obligation] = result["semantic"]["obligations"]
    assert obligation["reason"] == "VERIFY_EXPRESSION"


@pytest.mark.parametrize(("language", "reason"), [
    ("预算不得超过三千五元", "VERIFY_NUMBER"),
    ("预算不得超过3千5元", "VERIFY_NUMBER"),
    ("预算不得超过3,00元", "VERIFY_NUMBER"),
    ("预算不得超过1.000000001元", "VERIFY_NUMBER"),
    ("预算不得超过99999999999.12345678元", "VERIFY_NUMBER"),
    ("预算不得超过1e3元", "VERIFY_NUMBER"),
    ("下月预算不得超过3000元", "VERIFY_PERIOD"),
    ("预算不得超过3000元每月", "VERIFY_PERIOD"),
    ("预算不得超过3000元本月", "VERIFY_PERIOD"),
    ("预算不得超过3000元/人", "VERIFY_PERIOD"),
    ("每人预算不得超过3000元", "VERIFY_PERIOD"),
    ("本周每周工时不得超过40小时", "VERIFY_PERIOD"),
])
def test_ambiguous_number_or_time_scope_stays_a_blocking_obligation(language, reason):
    result = interpret(language)
    assert not result["claims"]
    [obligation] = result["semantic"]["obligations"]
    assert (obligation["source"], obligation["reason"]) == (language, reason)


@pytest.mark.parametrize(("language", "guard", "target"), [
    ("预算最多3000元，前提是拿到补贴", "前提是拿到补贴", "预算最多3000元"),
    ("预算最多3000元。前提是拿到补贴", "前提是拿到补贴", "预算最多3000元"),
    ("预算最多3000元，仅用于设备更换", "仅用于设备更换", "预算最多3000元"),
    ("如获批准，预算不得超过3000元", "如获批准", "预算不得超过3000元"),
    ("预算最多3000元（仅在获补贴时有效）", "仅在获补贴时有效", "预算最多3000元"),
])
def test_postposed_or_shortened_condition_cannot_become_unconditional(language, guard, target):
    result = interpret(language)
    assert all(item["kind"] == "conditional" for item in result["claims"])
    [relation] = result["semantic"]["relations"]
    assert (relation["guard"]["source"], relation["target"]["source"]) == (guard, target)
    for anchor in (relation["guard"], relation["target"]):
        assert language[anchor["span"]["start"]:anchor["span"]["end"]] == anchor["source"]
    assert any(item["reason"] == "VERIFY_CONDITION" for item in result["semantic"]["obligations"])


def test_explicit_personal_consequence_does_not_inherit_guard_option():
    language = "如果方案甲每周工时少于30小时，那么我每周工时不得超过40小时"
    result = interpret(language, known_options=("方案甲", "方案乙"))
    [claim] = [row for row in result["claims"] if row["field"] == "hours_max"]
    assert claim["kind"] == "conditional" and claim["subject"] == ""
    [obligation] = [row for row in result["semantic"]["obligations"] if row["field"] == "hours_max"]
    assert obligation["reason"] == "VERIFY_CONDITION" and obligation["subject"] == ""


def test_inline_personal_consequence_keeps_a_distinct_hard_obligation():
    language = "如果方案甲确认到账那么预算不得超过3000元"
    result = interpret(language, known_options=("方案甲", "方案乙"))
    [claim] = result["claims"]
    assert (claim["kind"], claim["field"], claim["subject"]) == ("conditional", "cost_max", "")
    [obligation] = result["semantic"]["obligations"]
    assert obligation["condition"] == "如果方案甲确认到账" and obligation["reason"] == "VERIFY_CONDITION"


def test_gross_salary_does_not_satisfy_a_take_home_salary_floor():
    hub = ConversationHub()
    question = (
        "我该选「方案甲」，还是「方案乙」？方案甲月薪税前9000元，方案乙月薪税后7900元。"
        "每月税后收入至少8000元。"
    )
    checked = _confirm(hub, hub.start(question))
    assert {item["label"]: item["status"] for item in checked["analysis"]["feasibility"]} == {
        "方案甲": "UNRESOLVED", "方案乙": "REJECT",
    }
    assert not any(item["id"] == "talk-income" for item in checked["state"]["objectives"])


def test_legacy_claim_with_reversed_direction_remains_unusable():
    old = {
        "kind": "strict_constraint", "field": "cost_min", "subject": "", "value": "3000", "unit": "yuan",
        "source": "预算不要超过3000元",
    }
    assert evidence_number(old) is None


def test_inclusive_source_cannot_silently_change_an_old_strict_claim():
    old = {
        "kind": "strict_constraint", "field": "cost_max", "subject": "", "value": "3000", "unit": "yuan",
        "source": "预算不得超过3000元",
    }
    assert evidence_number(old) is None


def test_optional_operator_preserves_preexisting_ledger_identity():
    old = {
        "kind": "fact", "role": "strict_constraint", "field": "cost_max", "subject": "", "value": "3000",
        "unit": "yuan", "source": "预算低于3000元",
        "metadata": {"channel": "user_self_report", "version": "0.8.0", "source_identity": "current_user"},
    }
    assert ClaimInput.model_validate(old).content_sha256() == (
        "1fe182a21dd075ada6a217986d90b36db1bfaef7a217680697a5a1b7697e84d9"
    )
    assert ClaimInput.model_validate({**old, "operator": "<"}).content_sha256() != (
        ClaimInput.model_validate(old).content_sha256()
    )
