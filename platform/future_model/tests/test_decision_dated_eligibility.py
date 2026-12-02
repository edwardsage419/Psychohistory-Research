from datetime import UTC, datetime
from hashlib import sha256

import pytest

from psychohistory.decision_conversation import ConversationHub
from psychohistory.decision_conversation_api import invoke


RULE = "如果我错过「蓝桥申请」的截止日期，就会失去申请资格。"
DEADLINE = "「蓝桥申请」的截止日期为2026年12月10日（含当天）。"
SUBMISSION = "我在2026年12月10日提交了「蓝桥申请」。"
OPERATION = "evaluate_eligibility_consequence"


def request(hub, operation, view=None, **body):
    if view:
        body.update({key: view[key] for key in ("session_id", "session_instance", "revision")})
    return invoke(hub, operation, body, release=True)


def selector(view):
    proof = view["semantic"]["deadline_eligibility"]
    return {key: proof[key] for key in ("candidate_id", "source_revision")}


@pytest.mark.parametrize(("deadline", "submission", "status", "operator"), [
    (DEADLINE, SUBMISSION, "DOES_NOT_APPLY", "<="),
    (DEADLINE.replace("含当天", "不含当天"), SUBMISSION, "APPLIES", "<"),
    (DEADLINE, SUBMISSION.replace("10日", "11日"), "APPLIES", "<="),
    (DEADLINE, SUBMISSION.replace("10日", "09日"), "DOES_NOT_APPLY", "<="),
])
def test_named_deadline_and_submission_recompute_the_actual_consequence(deadline, submission, status, operator):
    hub = ConversationHub(clock=lambda: datetime(2026, 12, 12, tzinfo=UTC))
    first = request(hub, "start", question=RULE)
    second = request(hub, "turn", first, text=deadline)
    assert not second["semantic"].get("deadline_eligibility")
    third = request(hub, "turn", second, text=submission)
    proof = third["semantic"]["deadline_eligibility"]
    assert proof["authority"] == "NONE" and third["analysis"] is None and not third["claims"]
    assert proof["preliminary"]["status"] == status and proof["preliminary"]["basis"] == "RAW_SOURCE_CONDITIONAL"
    assert third["summary"]["conclusion"].startswith("按原文暂算")
    for role, text, view in zip(("rule", "deadline", "submission"), (RULE, deadline, submission),
                                (first, second, third), strict=True):
        origin = proof[role]
        assert origin["revision"] == view["revision"] and origin["raw_sha256"] == sha256(text.encode()).hexdigest()
        assert origin["task"]["source"] == "蓝桥申请"
        span = origin["source"]["span"]
        assert text[span["start"]:span["end"]] == origin["source"]["source"]
    with pytest.raises(PermissionError):
        request(hub, OPERATION, third, **selector(third))
    receipt = request(hub, OPERATION, third, confirmed=True, **selector(third))
    assert (receipt["status"], receipt["operator"], receipt["authority"]) == (status, operator, "NONE")
    assert receipt["basis"] == "USER_CONFIRMED_INPUTS" and receipt["method"] == "c028_interval_feasibility@1.0.0"
    fourth = request(hub, "turn", third, text="我还要问别的问题。")
    with pytest.raises(ValueError):
        request(hub, OPERATION, fourth, confirmed=True, **selector(third))


@pytest.mark.parametrize(("deadline", "submission"), [
    (DEADLINE.replace("（含当天）", ""), SUBMISSION),
    (DEADLINE, SUBMISSION.replace("蓝桥申请", "青鸟申请")),
    (DEADLINE, "朋友说，" + SUBMISSION),
    (DEADLINE, SUBMISSION.replace("。", "！？")),
    (DEADLINE + DEADLINE.replace("10日", "11日"), SUBMISSION),
    (DEADLINE.replace("12月10日", "11月31日"), SUBMISSION),
])
def test_unspecified_mismatched_or_conflicting_evidence_has_no_evaluation_candidate(deadline, submission):
    hub = ConversationHub(clock=lambda: datetime(2026, 12, 12, tzinfo=UTC))
    result = request(hub, "start", question=RULE + deadline + submission)
    assert not result["semantic"].get("deadline_eligibility")
    assert result["analysis"] is None and not result["state"]["constraints"]


def test_a_future_submission_is_not_a_completed_event():
    hub = ConversationHub(clock=lambda: datetime(2026, 12, 9, tzinfo=UTC))
    view = request(hub, "start", question=RULE + DEADLINE + SUBMISSION)
    result = request(hub, OPERATION, view, confirmed=True, **selector(view))
    assert result["status"] == "UNKNOWN" and result["reason"] == "SUBMISSION_IN_FUTURE"


@pytest.mark.parametrize("qualification", ["以下是同事的示例。", "以下转述另一组的申请规则。", "请只当成示例。"])
def test_a_previous_turn_can_qualify_the_whole_dated_sequence(qualification):
    hub = ConversationHub(clock=lambda: datetime(2026, 12, 12, tzinfo=UTC))
    before = request(hub, "start", question=qualification)
    for text in (RULE, DEADLINE, SUBMISSION):
        before = request(hub, "turn", before, text=text)
    assert not before["semantic"].get("deadline_eligibility") and before["analysis"] is None


@pytest.mark.parametrize("different_scope", ["报名截止日期", "交付截止时间", "截止时点", "截止"])
def test_a_submission_date_cannot_be_reused_for_another_event_or_time_resolution(different_scope):
    hub = ConversationHub(clock=lambda: datetime(2026, 12, 12, tzinfo=UTC))
    rule = RULE.replace("截止日期", different_scope)
    result = request(hub, "start", question=rule + DEADLINE + SUBMISSION)
    assert not result["semantic"].get("deadline_eligibility")
    assert any(item["type"] == "eligibility_loss" for item in result["semantic"]["turns"][-1]["hard_consequences"])


def test_a_blank_quoted_task_cannot_bind_the_evidence():
    hub = ConversationHub()
    result = request(hub, "start", question=(RULE + DEADLINE + SUBMISSION).replace("蓝桥申请", " "))
    assert not result["semantic"].get("deadline_eligibility")


def test_chinese_civil_dates_normalize_without_losing_the_literal_source():
    raw_date = "二〇二六年十二月十日"
    echo = (RULE + DEADLINE + SUBMISSION).replace("2026年12月10日", raw_date)
    hub = ConversationHub(clock=lambda: datetime(2026, 12, 12, tzinfo=UTC))
    view = request(hub, "start", question=echo)
    result = request(hub, OPERATION, view, confirmed=True, **selector(view))
    assert result["status"] == "DOES_NOT_APPLY"
    assert {result["sources"][role]["day"] for role in ("deadline", "submission")} == {"2026-12-10"}
    assert {result["sources"][role]["date"]["source"] for role in ("deadline", "submission")} == {raw_date}


@pytest.mark.parametrize(("title", "delimiters"), [("教练说", "「」"), ("溪谷申请", "《》"), ("冬桥项目", "『』")])
def test_exact_named_task_is_preserved_in_the_three_sources(title, delimiters):
    raw = (RULE + DEADLINE + SUBMISSION).replace("蓝桥申请", title).replace("「", delimiters[0]).replace("」", delimiters[1])
    hub = ConversationHub(clock=lambda: datetime(2026, 12, 12, tzinfo=UTC))
    view = request(hub, "start", question=raw)
    result = request(hub, OPERATION, view, confirmed=True, **selector(view))
    assert result["task"] == title and result["status"] == "DOES_NOT_APPLY"


def test_public_preview_and_query_cannot_mutate_the_source_evidence():
    hub = ConversationHub(clock=lambda: datetime(2026, 12, 12, tzinfo=UTC))
    view = request(hub, "start", question=RULE + DEADLINE + SUBMISSION)
    chosen = selector(view)
    view["semantic"]["deadline_eligibility"]["rule"]["task"]["source"] = "青鸟申请"
    receipt = request(hub, OPERATION, view, confirmed=True, **chosen)
    assert receipt["task"] == "蓝桥申请"
    receipt["sources"]["deadline"]["task"]["source"] = "青鸟申请"
    assert request(hub, OPERATION, view, confirmed=True, **chosen)["task"] == "蓝桥申请"
