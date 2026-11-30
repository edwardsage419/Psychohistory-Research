from datetime import UTC, datetime

import pytest

from psychohistory.decision_conversation import ConversationHub
from psychohistory.decision_conversation_api import invoke


ORIGINAL = "我想理解统计推断。周三去图书馆复习，或者周五参加答疑。"
CONDITIONAL = "如果周五需要加班，周五答疑就取消。"
QUESTION = "我想在「方案甲」和「方案乙」之间选一个。方案甲：费用400元。方案乙：费用600元。预算最多500元。"
KEY = "conditional_cancellation_review"
EVALUATE = "evaluate_conditional_cancellation"


def call(hub, operation, view=None, **body):
    if view:
        body.update({key: view[key] for key in ("session_id", "session_instance", "revision")})
    return invoke(hub, operation, body, release=True)


def latest(view):
    return view["semantic"]["turns"][-1]


def test_fixed_condition_links_to_original_action_without_removing_it():
    hub = ConversationHub()
    original = call(hub, "start", question=ORIGINAL)
    updated = call(hub, "turn", original, text=CONDITIONAL)
    result = latest(updated)[KEY]
    assert result["source_revision"] == updated["revision"]
    assert result["prior"]["revision"] == original["revision"]
    assert result["prior"]["anchor"]["source"] == "周五参加答疑"
    assert (result["predicate"]["weekday"], result["predicate"]["calendar_date"]) == ("周五", None)
    assert result["predicate"]["status"] == "UNKNOWN" and result["authority"] == "NONE"
    assert result["polarity"] == "when_true"
    assert updated["semantic"]["turns"][0] == latest(original)
    assert {item["source"] for item in latest(original)["frames"]} == {"周三去图书馆复习", "或者周五参加答疑"}
    assert updated["options"] == original["options"] and updated["claims"] == original["claims"]
    assert updated["analysis"] is None
    acknowledged = call(hub, "turn", updated, text="对。")
    assert KEY not in latest(acknowledged) and acknowledged["analysis"] is None
    assert acknowledged["options"] == original["options"] and acknowledged["claims"] == original["claims"]


@pytest.mark.parametrize("previous, intervening, current", [
    ("周五参加数学答疑。周五参加统计答疑。", None, CONDITIONAL),
    ("如果有空，周五参加答疑。", None, CONDITIONAL),
    ("老师说：周五参加答疑。", None, CONDITIONAL),
    ("周五参加答疑。这个安排仅本周有效。", None, CONDITIONAL),
    ("周五参加过答疑。", None, CONDITIONAL),
    ("周五参加的答疑。", None, CONDITIONAL),
    ("这是上周的安排。周五参加答疑。", None, CONDITIONAL),
    ("这是去年的计划。周五参加答疑。", None, CONDITIONAL),
    ("周五参加答疑。那是上周的安排。", None, CONDITIONAL),
    ("举个例子。周五参加答疑。", None, CONDITIONAL),
    ("周五参加答疑。这个安排只是一个设想。", None, CONDITIONAL),
    ("周五参加答疑。周五答疑我已经取消了。", None, CONDITIONAL),
    ("周五参加统计答疑，或周五去数学答疑。", None, CONDITIONAL),
    ("周五去数学答疑，或周五参加统计答疑。", None, CONDITIONAL),
    ("或者周五参加答疑。", None, CONDITIONAL),
    (ORIGINAL, "周五答疑已经取消了。", CONDITIONAL),
    (ORIGINAL, "答疑已经取消了。", CONDITIONAL),
    (ORIGINAL, "我不会参加了。", CONDITIONAL),
    (ORIGINAL, "周五不去了。", CONDITIONAL),
    (ORIGINAL, "我把这项已经取消了。", CONDITIONAL),
    (ORIGINAL, "已经取消了。", CONDITIONAL),
    (ORIGINAL, "改成周六参加答疑。", CONDITIONAL),
    (ORIGINAL, "周五上午参加物理答疑。", CONDITIONAL),
    (ORIGINAL, None, "老师说，如果周五需要加班，周五答疑就取消。"),
    (ORIGINAL, None, "如果周五需要加班，周五答疑就取消吗？"),
    (ORIGINAL, None, "如果周五不需要加班，周五答疑就取消。"),
    (ORIGINAL, None, "如果周五需要加班，周三答疑就取消。"),
])
def test_withholds_ambiguous_or_qualified_sources(previous, intervening, current):
    hub = ConversationHub()
    original = call(hub, "start", question=previous)
    if intervening:
        original = call(hub, "turn", original, text=intervening)
    view = call(hub, "turn", original, text=current)
    assert KEY not in latest(view)


def test_named_activity_does_not_need_unrelated_activity_identity():
    hub = ConversationHub()
    original = call(hub, "start", question="周五参加统计答疑，或周五去数学答疑。")
    updated = call(hub, "turn", original, text="若周五要加班，周五统计答疑就取消。")
    assert latest(updated)[KEY]["prior"]["anchor"]["source"] == "周五参加统计答疑"


def test_descriptive_condition_does_not_change_an_independent_budget_comparison():
    hub = ConversationHub()
    initial = call(hub, "start", question=QUESTION)
    original = call(hub, "turn", initial, text="周五参加答疑。")
    confirmed = call(hub, "confirm", original, accept_context=True, claim_ids=[item["id"] for item in original["claims"]],
                     option_ids=[item["id"] for item in original["options"]])
    updated = call(hub, "turn", confirmed, text=CONDITIONAL)
    assert latest(updated)[KEY]["authority"] == "NONE"
    checked = call(hub, "confirm", updated, accept_context=True)

    def feasibility(view):
        return {item["label"]: item["status"] for item in view["analysis"]["feasibility"]}

    assert feasibility(checked) == feasibility(confirmed) == {"方案甲": "ACCEPT", "方案乙": "REJECT"}
    assert checked["claims"] == confirmed["claims"] and checked["options"] == confirmed["options"]


def dated_fixture():
    hub = ConversationHub(clock=lambda: datetime(2026, 12, 2, 12, tzinfo=UTC))
    initial = call(hub, "start", question=ORIGINAL)
    view = call(hub, "turn", initial, text=CONDITIONAL)
    review = latest(view)[KEY]
    request = {"source_revision": review["source_revision"], "prior_source_revision": review["prior"]["revision"],
               "action_id": review["prior"]["anchor"]["id"], "guard_id": review["predicate"]["anchor"]["id"],
               "target_id": review["consequence"]["anchor"]["id"], "occurrence_date": "2026-12-04"}
    return hub, view, request


def observation(required, on="2026-12-04"):
    return {"date": on, "required": required, "source": "本人核对的排班"}


@pytest.mark.parametrize("evidence, expected, reason", [
    ([], "UNKNOWN", "VERIFY_CURRENT_OVERTIME"),
    ([observation(True)], "APPLIES", "DATED_OVERTIME"),
    ([observation(False)], "DOES_NOT_APPLY", "DATED_OVERTIME"),
    ([observation(True, "2026-12-11")], "UNKNOWN", "VERIFY_CURRENT_OVERTIME"),
    ([observation(True), observation(False)], "UNKNOWN", "CONFLICTING_OVERTIME"),
    ([observation(False), observation(True)], "UNKNOWN", "CONFLICTING_OVERTIME"),
])
def test_dated_evaluation_is_bound_and_read_only(evidence, expected, reason):
    hub, view, request = dated_fixture()
    body = {**request, "evidence": evidence, "confirmed": True}
    result = call(hub, EVALUATE, view, **body)
    assert (result["status"], result["reason"], result["authority"]) == (expected, reason, "NONE")
    assert result["session_instance"] == view["session_instance"] and result["revision"] == view["revision"]
    assert result == call(hub, EVALUATE, view, **body)
    after = call(hub, "turn", view, text="对。")
    assert after["analysis"] is None and after["options"] == view["options"] and after["claims"] == view["claims"]


@pytest.mark.parametrize("date, reason", [
    ("2026-12-05", "VERIFY_WEEKDAY"),
    ("2026-11-27", "OCCURRENCE_EXPIRED"),
])
def test_wrong_weekday_or_expired_date_never_triggers_condition(date, reason):
    hub, view, request = dated_fixture()
    result = call(hub, EVALUATE, view, **{**request, "occurrence_date": date, "confirmed": True,
                                       "evidence": [observation(True, date)]})
    assert (result["status"], result["reason"]) == ("UNKNOWN", reason)


def test_rejects_unacknowledged_mismatched_or_no_longer_current_link():
    hub, view, request = dated_fixture()
    with pytest.raises(PermissionError):
        call(hub, EVALUATE, view, **request)
    with pytest.raises(ValueError):
        call(hub, EVALUATE, view, **{**request, "action_id": request["target_id"], "confirmed": True})
    after = call(hub, "turn", view, text="答疑已经取消了。")
    with pytest.raises(ValueError):
        call(hub, EVALUATE, view, **request, confirmed=True)
    with pytest.raises(ValueError):
        call(hub, EVALUATE, after, **request, confirmed=True)


def test_editing_direct_query_response_does_not_change_the_session_source():
    hub, view, request = dated_fixture()
    result = call(hub, EVALUATE, view, **request, confirmed=True)
    result["source"]["prior"]["anchor"]["source"] = "修改回执时的显示文字"
    current = call(hub, EVALUATE, view, **request, confirmed=True)
    assert current["source"]["prior"]["anchor"]["source"] == "周五参加答疑"
