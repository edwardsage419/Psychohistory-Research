from datetime import UTC, datetime

import pytest

from psychohistory.decision_conversation import ConversationHub
from psychohistory.decision_conversation_api import create_conversation_root, invoke


PRIOR = "2024年二月选择了骑车上班，实际有三天迟到。坐公交会怎样我不知道。"
CHANGE = "记录更正一下，实际是两天迟到。"
SUBJECT = "2024-02骑车上班"
FIELD = "open_quantity:迟到天数"
DECISION = "我该选「方案甲」，还是「方案乙」？方案甲每周到岗1天，方案乙每周到岗4天。我每周最多到岗2天。"


def request(hub, op, view=None, **body):
    if view:
        body.update({key: view[key] for key in ("session_id", "session_instance", "revision")})
    return invoke(hub, op, body, release=True)


def turn(view):
    return view["semantic"]["turns"][-1]


def candidate(item):
    return {"candidate_id": item["observation"]["id"], "source_revision": item["source_revision"]}


def approve(hub, view, item, **fields):
    return request(hub, "confirm_tardiness_observation", view, **candidate(item), confirmed=True, **fields)


def facts(view):
    return [c for c in view["claims"] if c["field"] == FIELD]


def test_source_confirmation_and_repeated_replacements_preserve_exact_chain():
    hub = ConversationHub(clock=lambda: datetime(2026, 11, 29, tzinfo=UTC))
    before = request(hub, "start", question=PRIOR)
    [observation] = turn(before)["historical_tardiness_observations"]
    with pytest.raises(PermissionError):
        request(hub, "confirm_tardiness_observation", before, **candidate(observation))
    found = approve(hub, before, observation)
    [first] = facts(found)
    assert (first["subject"], first["unit"], first["value"], first["status"]) == (SUBJECT, "day", "3", "USER_CONFIRMED")
    assert first["source"] == "2024年二月选择了骑车上班，实际有三天迟到"
    assert first["metadata"]["tardiness"]["basis_candidate_id"] == observation["observation"]["id"]
    change = request(hub, "turn", found, text=CHANGE)
    receipt = turn(change)["historical_tardiness_revision"]["current"]
    with pytest.raises(ValueError, match="原记录"):
        approve(hub, change, receipt)
    with pytest.raises(ValueError, match="会话已更新"):
        approve(hub, found, receipt, prior_claim_id=first["id"])
    done = approve(hub, change, receipt, prior_claim_id=first["id"])
    first, second = facts(done)
    assert (first["status"], second["value"], second["supersedes"]) == ("SUPERSEDED", "2", first["id"])

    follow = request(hub, "turn", done, text="记录更正一下，实际有四天迟到。")
    linked = turn(follow)["historical_tardiness_revision"]
    assert linked["prior"]["observation"] == receipt["observation"]
    with pytest.raises(ValueError, match="原记录"):
        approve(hub, follow, linked["current"], prior_claim_id=first["id"])
    final = approve(hub, follow, linked["current"], prior_claim_id=second["id"])
    first, second, third = facts(final)
    assert [c["status"] for c in (first, second, third)] == ["SUPERSEDED", "SUPERSEDED", "USER_CONFIRMED"]
    assert third["metadata"]["tardiness"]["basis_candidate_id"] == observation["observation"]["id"]
    withdrawn = request(hub, "withdraw_evidence", final, claim_ids=[third["id"]], confirmed=True)
    assert [c["status"] for c in facts(withdrawn)] == ["SUPERSEDED", "SUPERSEDED", "WITHDRAWN"]
    with pytest.raises(ValueError, match="原文已经使用"):
        approve(hub, withdrawn, linked["current"], prior_claim_id=second["id"])
    next_turn = request(hub, "turn", withdrawn, text=CHANGE)
    assert turn(next_turn)["historical_tardiness_revision"]["outcome"] == "NO_EXACT_PRIOR"


def test_original_can_be_confirmed_separately_from_review_without_implicit_replacement():
    hub = ConversationHub()
    before = request(hub, "start", question=PRIOR)
    after = request(hub, "turn", before, text=CHANGE)
    review = turn(after)["historical_tardiness_revision"]
    with pytest.raises(ValueError, match="原记录"):
        approve(hub, after, review["current"])
    assert not facts(after)
    accepted = approve(hub, after, review["prior"])
    [original] = facts(accepted)
    assert (original["value"], original["status"]) == ("3", "USER_CONFIRMED")
    done = approve(hub, accepted, review["current"], prior_claim_id=original["id"])
    assert [(c["value"], c["status"]) for c in facts(done)] == [("3", "SUPERSEDED"), ("2", "USER_CONFIRMED")]


def test_published_observation_cannot_change_the_source_bound_month_or_value():
    hub = ConversationHub()
    view = request(hub, "start", question=PRIOR)
    [item] = turn(view)["historical_tardiness_observations"]
    item.update(month="2024-03", value="12")
    result = approve(hub, view, item)
    [claim] = facts(result)
    assert (claim["subject"], claim["value"]) == (SUBJECT, "3")


def test_repeated_spans_and_equal_values_in_other_scopes_cannot_select_an_original():
    hub = ConversationHub()
    first = request(hub, "start", question=PRIOR)
    [stale] = turn(first)["historical_tardiness_observations"]
    repeated = request(hub, "turn", first, text=PRIOR)
    [current] = turn(repeated)["historical_tardiness_observations"]
    assert stale["observation"]["id"] == current["observation"]["id"]
    with pytest.raises(ValueError, match="当前"):
        approve(hub, repeated, stale)
    own = approve(hub, repeated, current)
    other = request(hub, "turn", own, text="2024年二月坐公交上班，实际有三天迟到。")
    [bus] = turn(other)["historical_tardiness_observations"]
    accepted = approve(hub, other, bus)
    bicycle, bus_claim = facts(accepted)
    correction = request(hub, "turn", accepted, text=CHANGE)
    item = turn(correction)["historical_tardiness_revision"]["current"]
    with pytest.raises(ValueError, match="原记录"):
        approve(hub, correction, item, prior_claim_id=bicycle["id"])
    result = approve(hub, correction, item, prior_claim_id=bus_claim["id"])
    assert [(c["subject"], c["status"]) for c in facts(result)] == [
        (SUBJECT, "USER_CONFIRMED"), ("2024-02坐公交上班", "SUPERSEDED"), ("2024-02坐公交上班", "USER_CONFIRMED"),
    ]


def test_pending_manual_entry_cannot_compete_with_the_same_source_bound_scope():
    hub = ConversationHub()
    manual = request(hub, "start", question=f"记录「{SUBJECT}」的「迟到天数」为三天。")
    [pending] = facts(manual)
    narrative = request(hub, "turn", manual, text=PRIOR)
    [observation] = turn(narrative)["historical_tardiness_observations"]
    with pytest.raises(ValueError, match="待核对"):
        approve(hub, narrative, observation)
    cleared = request(hub, "confirm", narrative, dismiss_claim_ids=[pending["id"]])
    original = approve(hub, cleared, observation)
    dismissed, first = facts(original)
    assert (dismissed["id"], dismissed["status"], first["status"]) == (pending["id"], "DISMISSED", "USER_CONFIRMED")
    generic = request(hub, "turn", original, text=f"把「{SUBJECT}」的「迟到天数」改为两天。")
    assert facts(generic) == [dismissed, first]
    assert "历史回执" in turn(generic)["open_quantity_question"]


@pytest.mark.parametrize("value", ["三十天", "1.5天", "两分钟"])
def test_manual_calendar_month_accepts_only_possible_whole_days(value):
    hub = ConversationHub()
    view = request(hub, "start", question=f"记录「{SUBJECT}」的「迟到天数」为{value}。")
    assert not facts(view)
    assert "整天" in turn(view)["open_quantity_question"]


@pytest.mark.parametrize("change", [
    "纠正2024年三月骑车上班的记录，有两天迟到。",
    "记录更正一下，如果骑车上班，实际是两天迟到。",
    "记录更正一下，实际是两天迟到吗？",
    "记录更正一下，实际迟到两次。",
    "记录更正一下，实际是两天迟到。这是小林说的。",
    "记录更正一下，实际是两天迟到。只统计上半月。",
])
def test_unsupported_review_cannot_replace_confirmed_original(change):
    hub = ConversationHub()
    view = request(hub, "start", question=PRIOR)
    [original] = turn(view)["historical_tardiness_observations"]
    view = approve(hub, view, original)
    [first] = facts(view)
    view = request(hub, "turn", view, text=change)
    review = turn(view).get("historical_tardiness_revision")
    with pytest.raises(ValueError, match="当前回执"):
        approve(hub, view, review["current"] if review else original, prior_claim_id=first["id"])
    assert facts(view) == [first]


@pytest.mark.parametrize("qualification", ["只统计上半月", "这只是第一周数据", "这不是我的记录", "以上是假设"])
def test_qualified_raw_observation_cannot_be_selected_for_a_full_month(qualification):
    hub = ConversationHub()
    original = request(hub, "start", question=PRIOR)
    [candidate] = turn(original)["historical_tardiness_observations"]
    view = request(hub, "start", question=f"2024年二月选择了骑车上班，实际有三天迟到。{qualification}。")
    assert not turn(view).get("historical_tardiness_observations")
    with pytest.raises(ValueError, match="当前回执"):
        approve(hub, view, candidate)


def test_saved_readback_uses_the_confirmed_historical_source_and_local_grant(tmp_path):
    hub = create_conversation_root(tmp_path)
    view = request(hub, "start", question=DECISION)
    view = request(hub, "turn", view, text=PRIOR)
    [original] = turn(view)["historical_tardiness_observations"]
    view = approve(hub, view, original)
    [first] = facts(view)
    view = request(hub, "turn", view, text=CHANGE)
    view = approve(hub, view, turn(view)["historical_tardiness_revision"]["current"], prior_claim_id=first["id"])
    view = request(hub, "confirm", view, claim_ids=[c["id"] for c in view["claims"] if c["status"] == "PROVISIONAL"],
                   option_ids=[o["id"] for o in view["options"]], accept_context=True)
    epoch = hub.records.grant()["epoch"]
    saved = request(hub, "save", view, epoch=epoch, save_confirmed=True)
    reader = request(hub, "start", question="查看以前的通勤记录。")
    options = {"epoch": epoch, "decision_id": saved["decision_id"], "text": f"查前次记录的「{SUBJECT}」的「迟到天数」。"}
    with pytest.raises(PermissionError):
        request(hub, "recall_open_quantity", reader, **options)
    recall = request(hub, "recall_open_quantity", reader, confirmed=True, **options)
    [value] = recall["values"]
    assert (recall["status"], recall["authority"], value["value"], value["source"]) == (
        "HISTORICAL_READBACK", "NONE", "2", CHANGE.removesuffix("。"),
    )
    history = saved["analysis"]["conversation"]["evidence_history"]
    assert [c["status"] for c in history if c["field"] == FIELD] == ["SUPERSEDED", "USER_CONFIRMED"]
    [corrected] = [c for c in facts(view) if c["status"] == "USER_CONFIRMED"]
    withdrawn = request(hub, "withdraw_evidence", view, claim_ids=[corrected["id"]], confirmed=True)
    assert request(hub, "recall_open_quantity", reader, confirmed=True, **options)["values"] == [value]
    saved_again = request(hub, "save", withdrawn, epoch=epoch, save_confirmed=True)
    assert saved_again["decision_id"] == saved["decision_id"]
    assert request(hub, "recall_open_quantity", reader, confirmed=True, **options)["status"] == "NO_CONFIRMED_MATCH"
    hub.records.revoke(epoch)
    with pytest.raises(PermissionError):
        request(hub, "recall_open_quantity", reader, confirmed=True, **options)
