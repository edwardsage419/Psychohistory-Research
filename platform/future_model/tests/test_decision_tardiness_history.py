from datetime import UTC, datetime
from hashlib import sha256

import pytest

from psychohistory.decision_conversation import ConversationHub
from psychohistory.decision_conversation_api import invoke


S08_PRIOR = "上个月选择了骑车上班，实际有三天迟到。坐公交会怎样我不知道。"
S08_CHANGE = "记录更正一下，实际是两天迟到。"
NOW = datetime(2026, 11, 29, 12, tzinfo=UTC)


def request(hub, operation, view=None, **body):
    if view:
        body.update({key: view[key] for key in ("session_id", "session_instance", "revision")})
    return invoke(hub, operation, body, release=True)


def latest(view):
    return view["semantic"]["turns"][-1]


def check_anchor(anchor, text, expected):
    start, end = anchor["span"]["start"], anchor["span"]["end"]
    assert anchor["source"] == text[start:end] == expected
    digest = sha256(text.encode()).hexdigest()
    assert anchor["id"] == sha256(f"{digest}:{start}:{end}".encode()).hexdigest()[:24]


def test_public_s08_locates_the_past_selected_mode_and_observed_days():
    hub = ConversationHub(clock=lambda: NOW)
    before = request(hub, "start", question=S08_PRIOR)
    [prior] = latest(before)["historical_tardiness_observations"]
    after = request(hub, "turn", before, text=S08_CHANGE)
    correction = latest(after)["historical_tardiness_revision"]
    assert correction["outcome"] == "PRIOR_SCOPE_REVIEW" and correction["authority"] == "NONE"
    assert correction["prior"] == prior and correction["current"]["value"] == "2"
    assert (prior["month"], prior["mode"], prior["value"], prior["measure"]) == ("2026-10", "BICYCLE", "3", "LATE_DAYS")
    assert prior["source_revision"] == before["revision"]
    assert correction["source_revision"] == after["revision"]
    check_anchor(prior["period"], S08_PRIOR, "上个月")
    check_anchor(prior["selected_mode"], S08_PRIOR, "骑车上班")
    check_anchor(prior["observation"], S08_PRIOR, "实际有三天迟到")
    check_anchor(correction["current"]["amount"], S08_CHANGE, "两")
    check_anchor(correction["notice"], S08_CHANGE, "记录更正一下")
    assert not after["claims"] and not after["analysis"]
    ref = sha256(correction["current"]["observation"]["id"].encode()).hexdigest()[:32]
    with pytest.raises(ValueError, match="仅可核对本会话中显示的项目"):
        request(hub, "confirm", after, claim_ids=[ref])
    ack = request(hub, "turn", after, text="对。")
    assert not ack["claims"] and "historical_tardiness_revision" not in latest(ack)
    with pytest.raises(ValueError, match="此会话已更新"):
        request(hub, "confirm", after, claim_ids=[ref])


@pytest.mark.parametrize(("report", "reason"), [
    ("记录更正一下，实际是迟到两天。", "MEASURE_MISMATCH"),
    ("记录更正一下，实际是迟到两分钟。", "MEASURE_MISMATCH"),
    ("记录更正一下，实际是迟到两次。", "MEASURE_MISMATCH"),
    ("记录更正一下，实际是两次迟到。", "MEASURE_MISMATCH"),
    ("记录更正一下，实际有三十二天迟到。", "INVALID_DAY_COUNT"),
    ("记录更正一下，实际是两天迟到吗？", "SOURCE_REVIEW"),
    ("朋友说，记录更正一下，实际是两天迟到。", "SOURCE_REVIEW"),
    ("小林说他核过签到表，记录更正一下，实际是两天迟到。", "SOURCE_REVIEW"),
    ("记录更正一下，实际是两天迟到。这条记录更正是朋友说的。", "SOURCE_REVIEW"),
    ("记录更正一下，实际是两天迟到。这只是估计。", "SOURCE_REVIEW"),
    ("记录更正一下，实际是两天迟到，还没核实。", "SOURCE_REVIEW"),
    ("如果核对过了，记录更正一下，实际是两天迟到。", "SOURCE_REVIEW"),
    ("如果刚才核对过了，记录更正一下，实际是两天迟到。", "SOURCE_REVIEW"),
    ("如果公交站就近有签到表，记录更正一下，实际是两天迟到。", "SOURCE_REVIEW"),
    ("记录更正一下，实际是两天迟到；前提是同事核对。", "SOURCE_REVIEW"),
    ("纠正上个月坐公交上班的实际记录，有两天迟到。", "NO_EXACT_PRIOR"),
    ("选择了坐公交上班。记录更正一下，实际是两天迟到。", "CONFLICTING_CURRENT_SCOPE"),
    ("2024年二月选择了骑车上班。记录更正一下，实际是两天迟到。", "CONFLICTING_CURRENT_SCOPE"),
    ("更正2026年十点零月骑车上班的记录，有两天迟到。", "INVALID_PERIOD"),
    ("更正2026年10.0月骑车上班的记录，有两天迟到。", "INVALID_PERIOD"),
])
def test_unqualified_revisions_keep_the_prior_fact_untouched(report, reason):
    hub = ConversationHub(clock=lambda: NOW)
    before = request(hub, "start", question=S08_PRIOR)
    after = request(hub, "turn", before, text=report)
    review = latest(after)["historical_tardiness_revision"]
    assert review["outcome"] == reason and review["prior"] is None
    assert review["authority"] == "NONE" and not after["claims"]


def test_explicit_period_and_selected_mode_can_resolve_competing_observations():
    hub = ConversationHub(clock=lambda: NOW)
    text = "上个月选择了骑车上班，实际有三天迟到。上个月选择了坐公交上班，实际有三天迟到。"
    before = request(hub, "start", question=text)
    after = request(hub, "turn", before, text=S08_CHANGE)
    assert latest(after)["historical_tardiness_revision"]["outcome"] == "AMBIGUOUS_PRIOR"

    other = request(hub, "start", question=text)
    report = "纠正上个月骑车上班的实际记录，有两天迟到。"
    after = request(hub, "turn", other, text=report)
    correction = latest(after)["historical_tardiness_revision"]
    assert correction["outcome"] == "EXACT_SCOPE_REVISION"
    assert (correction["prior"]["mode"], correction["prior"]["value"]) == ("BICYCLE", "3")
    check_anchor(correction["current"]["period"], report, "上个月")


def test_relative_month_is_frozen_at_its_own_source_turn():
    current = NOW
    hub = ConversationHub(clock=lambda: current)
    before = request(hub, "start", question=S08_PRIOR)
    current = datetime(2026, 12, 1, 12, tzinfo=UTC)
    after = request(hub, "turn", before, text="纠正上个月骑车上班的实际记录，有两天迟到。")
    review = latest(after)["historical_tardiness_revision"]
    assert review["outcome"] == "NO_EXACT_PRIOR" and review["current"]["month"] == "2026-11"
    assert latest(before)["historical_tardiness_observations"][0]["month"] == "2026-10"


def test_current_month_tardiness_cannot_exceed_elapsed_days():
    hub = ConversationHub(clock=lambda: NOW)
    before = request(hub, "start", question="本月骑车上班，实际有三天迟到。")
    after = request(hub, "turn", before, text="记录更正一下，实际有三十天迟到。")
    assert latest(after)["historical_tardiness_revision"]["outcome"] == "INVALID_DAY_COUNT"


def test_historical_correction_preserves_an_independent_budget():
    hub = ConversationHub(clock=lambda: NOW)
    before = request(hub, "start", question=S08_PRIOR)
    after = request(hub, "turn", before, text=S08_CHANGE + "预算最多六百元。")
    assert latest(after)["historical_tardiness_revision"]["outcome"] == "PRIOR_SCOPE_REVIEW"
    [budget] = after["claims"]
    confirmed = request(hub, "confirm", after, claim_ids=[budget["id"]])
    assert [(item["field"], item["value"], item["status"]) for item in confirmed["claims"]] == [
        ("cost_max", "600", "USER_CONFIRMED"),
    ]


def test_hypothetical_prior_and_conflicting_tardiness_notices_do_not_bind():
    hub = ConversationHub(clock=lambda: NOW)
    uncertain = request(hub, "start", question="上个月选择了骑车上班，实际有三天迟到，只是假设。")
    after = request(hub, "turn", uncertain, text=S08_CHANGE)
    assert latest(after)["historical_tardiness_revision"]["outcome"] == "NO_EXACT_PRIOR"
    before = request(hub, "start", question=S08_PRIOR)
    after = request(hub, "turn", before, text=S08_CHANGE + "记录更正一下。迟到天数还不知道。")
    assert "historical_tardiness_revision" not in latest(after)


@pytest.mark.parametrize("text", [
    "上个月选择了骑车上班，实际有三天迟到，实际有四天迟到。",
    "上个月选择了骑车上班，实际有三天迟到。实际有四天迟到。",
    "仅供举例，上个月选择了坐公交上班，实际有一天迟到。",
])
def test_competing_or_example_observations_cannot_become_predecessors(text):
    hub = ConversationHub(clock=lambda: NOW)
    before = request(hub, "start", question=text)
    assert not latest(before).get("historical_tardiness_observations")
    after = request(hub, "turn", before, text=S08_CHANGE)
    assert latest(after)["historical_tardiness_revision"]["outcome"] == "NO_EXACT_PRIOR"


def test_same_scope_multiple_counts_and_correction_of_a_new_option_do_not_create_observations():
    hub = ConversationHub(clock=lambda: NOW)
    before = request(hub, "start", question=S08_PRIOR)
    rival = request(hub, "turn", before, text="记录更正一下，实际是两天迟到，实际是四天迟到。")
    assert not latest(rival).get("historical_tardiness_revision")
    prior = request(hub, "start", question=S08_PRIOR)
    bus = request(hub, "turn", prior, text="记录更正一下，上个月坐公交上班，实际是两天迟到。")
    assert not latest(bus).get("historical_tardiness_observations")
    assert latest(bus)["historical_tardiness_revision"]["outcome"] == "NO_EXACT_PRIOR"
    later = request(hub, "turn", bus, text=S08_CHANGE)
    assert latest(later)["historical_tardiness_revision"]["outcome"] == "NO_EXACT_PRIOR"
