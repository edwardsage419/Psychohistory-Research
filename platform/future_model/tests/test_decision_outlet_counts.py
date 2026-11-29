from hashlib import sha256

import pytest

from psychohistory.decision_conversation import ConversationHub
from psychohistory.decision_conversation_api import invoke


S04_PRIOR = "我们两个人都得能用厨房。想买电饭煲或者买小烤箱，家里只有一个空插座。"
S04_CHANGE = "插座数量刚核实是两个，之前那个数字不准。"
PRIOR = "家里只有一个空插座。"
CHANGE = "家里空插座数量刚核实是两个，之前那个数字不准。"


def request(hub, operation, view=None, **body):
    if view:
        body.update({key: view[key] for key in ("session_id", "session_instance", "revision")})
    return invoke(hub, operation, body, release=True)


def latest(view):
    return view["semantic"]["turns"][-1]


def assert_anchor(anchor, text, source):
    start, end = anchor["span"]["start"], anchor["span"]["end"]
    assert anchor["source"] == source == text[start:end]
    raw_digest = sha256(text.encode()).hexdigest()
    assert anchor["id"] == sha256(f"{raw_digest}:{start}:{end}".encode()).hexdigest()[:24]


def test_s04_publishes_review_with_actual_scope_and_no_confirmation_authority():
    hub = ConversationHub()
    before = request(hub, "start", question=S04_PRIOR)
    intervening_confirmation = request(hub, "confirm", before, accept_context=True)
    after = request(hub, "turn", intervening_confirmation, text=S04_CHANGE)
    old, = latest(before)["outlet_count_candidates"]
    new, = latest(after)["outlet_count_candidates"]
    receipt = latest(after)["outlet_count_revision"]
    assert (old["location"], old["availability"], old["value"], old["unit"]) == ("家里", "FREE", "1", "item")
    assert (new["location"], new["availability"], new["value"], new["unit"]) == (None, None, "2", "item")
    assert receipt["outcome"] == "PRIOR_SCOPE_REVIEW" and receipt["authority"] == "NONE"
    assert (receipt["prior"], receipt["current"]) == (old, new)
    assert (receipt["prior_revision"], receipt["source_revision"]) == (before["revision"], after["revision"])
    assert_anchor(old["anchor"], S04_PRIOR, "家里只有一个空插座")
    assert_anchor(old["location_anchor"], S04_PRIOR, "家里")
    assert_anchor(old["availability_anchor"], S04_PRIOR, "空插座")
    assert_anchor(old["quantity"], S04_PRIOR, "一个")
    assert_anchor(new["quantity"], S04_CHANGE, "两个")
    assert_anchor(receipt["revision_notice"], S04_CHANGE, "之前那个数字不准")
    assert new["location_anchor"] is None and new["availability_anchor"] is None
    assert not after["claims"] and after["analysis"] is None
    assert any(obligation["source"] == "我们两个人都得能用厨房"
               for obligation in after["semantic"]["blocking_obligations"])
    ident = sha256(new["anchor"]["id"].encode()).hexdigest()[:32]
    with pytest.raises(ValueError, match="仅可核对本会话中显示的项目"):
        request(hub, "confirm", after, claim_ids=[ident])
    ack = request(hub, "turn", after, text="对。")
    assert not ack["claims"] and "outlet_count_revision" not in latest(ack)
    with pytest.raises(ValueError, match="此会话已更新"):
        request(hub, "confirm", after, claim_ids=[ident])


@pytest.mark.parametrize(("prior", "change", "outcome", "value"), [
    (PRIOR + "家里一共有四个插座。", CHANGE, "EXACT_SCOPE_REVISION", "2"),
    ("家里一共有一个插座。", "家里插座总数改为零个。", "EXACT_SCOPE_REVISION", "0"),
    ("只有一个空插座。", CHANGE, "PRIOR_SCOPE_REVIEW", "2"),
])
def test_outlet_count_revision_can_select_a_unique_matching_observation(prior, change, outcome, value):
    hub = ConversationHub()
    before = request(hub, "start", question=prior)
    after = request(hub, "turn", before, text=change)
    receipt = latest(after)["outlet_count_revision"]
    assert receipt["outcome"] == outcome
    assert receipt["prior"]["value"] == "1" and receipt["current"]["value"] == value
    assert receipt["prior"]["availability"] == receipt["current"]["availability"]
    assert not after["claims"]


@pytest.mark.parametrize(("prior", "change", "has_candidate"), [
    (PRIOR, "办公室空插座数量刚核实是两个，之前那个数字不准。", True),
    (PRIOR, "家里插座总数刚核实是两个，之前那个数字不准。", True),
    (PRIOR, "家里空插座数量刚核实是两个，之前的三个不准。", True),
    (PRIOR, "家里空插座数量改为两个，之前的-1个不准。", True),
    (PRIOR, "家里空插座数量改为两个，之前的两人不准。", True),
    (PRIOR + PRIOR, CHANGE, True),
    (PRIOR, "家里空插座数量刚核实是两个，预算最多400元，之前那个数字不准。", True),
    (PRIOR, "家里空插座数量刚核实是1.5个，之前那个数字不准。", False),
    (PRIOR, "家里空插座数量刚核实是两人，之前那个数字不准。", False),
    (PRIOR, "如果拔掉烤箱\n" + CHANGE, False),
    (PRIOR, "物业说；" + CHANGE, False),
    (PRIOR, "'示例。" + CHANGE + "'", False),
    (PRIOR, "家里空插座数量改为两个，前提是拔掉烤箱。", False),
    (PRIOR, "家里空插座数量改为两个。前提是拔掉烤箱。", False),
    (PRIOR, "家里空插座数量改为两个，这是物业说的。", False),
    (PRIOR, "家里空插座数量改为两个。这条插座更正是小林转述的。", False),
    ("只有一个空插座，才考虑换烤箱。", CHANGE, True),
])
def test_outlet_count_revision_rejects_conflicting_or_dependent_sources(prior, change, has_candidate):
    hub = ConversationHub()
    before = request(hub, "start", question=prior)
    after = request(hub, "turn", before, text=change)
    assert bool(latest(after).get("outlet_count_candidates")) is has_candidate
    assert "outlet_count_revision" not in latest(after)


def test_outlet_revision_never_reaches_back_past_an_intervening_user_turn():
    hub = ConversationHub()
    before = request(hub, "start", question=PRIOR)
    unrelated = request(hub, "turn", before, text="预算最多400元。")
    after = request(hub, "turn", unrelated, text=CHANGE)
    assert "outlet_count_revision" not in latest(after)


def test_previous_protocol_does_not_publish_outlet_count_receipts():
    before = ConversationHub().start(PRIOR, current=True)
    assert "outlet_count_candidates" not in latest(before)
