from hashlib import sha256

import pytest

from psychohistory.decision_conversation import ConversationHub
from psychohistory.decision_conversation_api import invoke


STATION = "任何一套都必须离车站步行十五分钟以内。"
S02_BEFORE = "看中东边和西边两套房。" + STATION
S02_CHANGE = "步行上限改为十二分钟，其他条件保留。"
CLINIC = "任何一套都必须离诊所步行二十分钟以内。"


def request(hub, operation, view=None, **body):
    if view:
        body.update({key: view[key] for key in ("session_id", "session_instance", "revision")})
    return invoke(hub, operation, body, release=True)


def latest(view):
    return view["semantic"]["turns"][-1]


def assert_anchor(anchor, text, expected):
    start, end = anchor["span"]["start"], anchor["span"]["end"]
    digest = sha256(text.encode()).hexdigest()
    assert anchor["source"] == text[start:end] == expected
    assert anchor["id"] == sha256(f"{digest}:{start}:{end}".encode()).hexdigest()[:24]


def test_s02_receipt_preserves_the_exact_route_without_granting_confirmation():
    hub = ConversationHub()
    before = request(hub, "start", question=S02_BEFORE)
    [frame] = [item for item in latest(before)["frames"] if item.get("destination_bound")]
    confirmed = request(hub, "confirm_destination_bound", before, candidate_id=frame["id"], confirmed=True)
    after = request(hub, "turn", confirmed, text=S02_CHANGE)
    receipt = latest(after)["route_scope_review"]
    assert receipt["outcome"] == "PRIOR_ROUTE_SCOPE_REVIEW" and receipt["authority"] == "NONE"
    assert (receipt["prior_revision"], receipt["source_revision"]) == (before["revision"], after["revision"])
    assert receipt["prior_frame_id"] == frame["id"]
    assert_anchor(receipt["prior_source"], S02_BEFORE, STATION.rstrip("。"))
    assert_anchor(receipt["prior"]["destination"], S02_BEFORE, "车站")
    assert_anchor(receipt["prior"]["scope"], S02_BEFORE, "任何一套都")
    assert_anchor(receipt["prior"]["duration"]["anchor"], S02_BEFORE, "十五分钟")
    current = receipt["current"]
    assert all(current[key] is None for key in ("destination", "time_scope", "option_scope"))
    assert current["duration"]["lower"] == "12" and current["operator"] == "<="
    assert_anchor(current["target"], S02_CHANGE, "步行上限改为十二分钟")
    assert_anchor(current["duration"]["anchor"], S02_CHANGE, "十二分钟")
    assert any(item["source"] == STATION.rstrip("。") for item in after["semantic"]["blocking_obligations"])
    assert not latest(after).get("destination_edit_candidates")
    route, generic = after["claims"]
    assert route["status"] == "USER_CONFIRMED" and route["value"] == "15"
    assert generic["field"] == "duration_walk_max" and generic["status"] == "PROVISIONAL" and not generic["prior_ids"]
    with pytest.raises(ValueError, match="当前轮唯一的路线候选"):
        request(hub, "confirm_destination_bound", after, candidate_id=current["target"]["id"],
                prior_claim_id=route["id"], confirmed=True)
    ack = request(hub, "turn", after, text="对。")
    assert "route_scope_review" not in latest(ack)
    assert [claim["status"] for claim in ack["claims"]] == ["USER_CONFIRMED", "PROVISIONAL"]
    with pytest.raises(ValueError, match="此会话已更新"):
        request(hub, "confirm_destination_bound", after, candidate_id=current["target"]["id"], confirmed=True)


def test_explicit_time_selects_the_matching_prior_and_keeps_other_dimensions_unknown():
    hub = ConversationHub()
    before = request(hub, "start", question="周末" + STATION + "工作日" + CLINIC)
    change = "周末步行上限改为十二分钟。预算最多400元。"
    after = request(hub, "turn", before, text=change)
    receipt = latest(after)["route_scope_review"]
    assert receipt["prior"]["destination"]["source"] == "车站"
    assert_anchor(receipt["current"]["time_scope"], change, "周末")
    assert receipt["current"]["destination"] is None and receipt["current"]["option_scope"] is None
    assert any(claim["field"] == "cost_max" and claim["value"] == "400" for claim in after["claims"])


@pytest.mark.parametrize(("before", "change"), [
    (STATION + CLINIC, S02_CHANGE),
    (STATION + "步行最多二十分钟。", S02_CHANGE),
    (STATION + "周末" + STATION, "周末" + S02_CHANGE),
    (STATION + "这是朋友转述的。", S02_CHANGE),
    (STATION, "如果下雨\n" + S02_CHANGE),
    (STATION, "朋友说；" + S02_CHANGE),
    (STATION, "「例句。" + S02_CHANGE + "」"),
    (STATION, "步行上限改为少于十二分钟。"),
    (STATION, "步行上限改为十二分钟。前提是地铁开通。"),
    (STATION, "步行上限改为十二分钟。步行时间最多十分钟。"),
])
def test_route_review_rejects_ambiguous_or_dependent_sources(before, change):
    hub = ConversationHub()
    view = request(hub, "start", question=before)
    view = request(hub, "turn", view, text=change)
    assert "route_scope_review" not in latest(view)


def test_route_review_does_not_suggest_a_withdrawn_route():
    hub = ConversationHub()
    before = request(hub, "start", question=STATION)
    [frame] = latest(before)["frames"]
    view = request(hub, "confirm_destination_bound", before, candidate_id=frame["id"], confirmed=True)
    [claim] = view["claims"]
    view = request(hub, "withdraw_evidence", view, claim_ids=[claim["id"]], confirmed=True)
    view = request(hub, "turn", view, text=S02_CHANGE)
    assert "route_scope_review" not in latest(view)
    assert view["claims"][0]["status"] == "WITHDRAWN"


def test_route_review_does_not_reach_back_past_another_user_turn():
    hub = ConversationHub()
    before = request(hub, "start", question=STATION)
    next_turn = request(hub, "turn", before, text="预算最多400元。")
    after = request(hub, "turn", next_turn, text=S02_CHANGE)
    assert "route_scope_review" not in latest(after)


def test_v08_does_not_publish_route_scope_review():
    hub = ConversationHub()
    before = hub.start(STATION, current=True)
    after = hub.turn(before["session_id"], before["revision"], S02_CHANGE, session_instance=before["session_instance"])
    assert "route_scope_review" not in latest(after)
