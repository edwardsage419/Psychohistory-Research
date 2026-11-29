from datetime import UTC, datetime
from hashlib import sha256

import pytest

from psychohistory.decision_conversation import ConversationHub
from psychohistory.decision_conversation_api import invoke
from psychohistory.decision_semantics import source_anchor


L03_PRIOR = "这课报名花了两千，反正钱退不了。继续还要交八百，能学到多少没谱。要不要撑完？"
L03_CHANGE = "刚发现停课还能退五百，前面说退不了不对。"


def request(hub, operation, view=None, **body):
    if view:
        body.update({key: view[key] for key in ("session_id", "session_instance", "revision")})
    return invoke(hub, operation, body, release=True)


def latest(view):
    return view["semantic"]["turns"][-1]


def assert_anchor(anchor, text, source):
    start = text.index(source)
    assert anchor == source_anchor(source, start, sha256(text.encode()).hexdigest())


def test_public_refund_reversal_preserves_the_exact_prior_and_requires_scope_review():
    hub = ConversationHub()
    before = request(hub, "start", question=L03_PRIOR)
    [old] = latest(before)["refund_candidates"]
    assert_anchor(old["anchor"], L03_PRIOR, "反正钱退不了")
    assert old["kind"] == "ELIGIBILITY" and old["polarity"] == "DENIED"
    assert old["action"] is None and old["amount"] is None and old["authority"] == "NONE"

    interposed = request(hub, "confirm", before, accept_context=True)
    after = request(hub, "turn", interposed, text=L03_CHANGE)
    [new] = latest(after)["refund_candidates"]
    assert_anchor(new["anchor"], L03_CHANGE, "刚发现停课还能退五百")
    assert (new["action"], new["polarity"], new["amount"], new["currency"]) == ("停课", "POSSIBLE", "500", None)
    receipt = latest(after)["refund_revision"]
    assert receipt["outcome"] == "PRIOR_SCOPE_REVIEW" and receipt["authority"] == "NONE"
    assert receipt["prior_revision"] == before["revision"] and receipt["source_revision"] == after["revision"]
    assert receipt["prior"]["action"] is None and receipt["current"]["subject"] == "这课"
    assert receipt["current_subject_reference"]["revision"] == before["revision"]
    assert_anchor(receipt["current_subject_reference"]["anchor"], L03_PRIOR, "这课")
    assert_anchor(receipt["revision_notice"], L03_CHANGE, "前面说退不了不对")
    assert not after["claims"] and after["analysis"] is None and after["resources"] is None

    confirmed = request(hub, "turn", after, text="对。")
    assert not confirmed["claims"] and confirmed["analysis"] is None
    assert "refund_revision" not in latest(confirmed)
    readonly_identity = sha256(new["anchor"]["id"].encode()).hexdigest()[:32]
    with pytest.raises(ValueError, match="仅可核对本会话中显示的项目"):
        request(hub, "confirm", confirmed, claim_ids=[readonly_identity])


@pytest.mark.parametrize(("first", "change", "amount", "currency"), [
    ("甲课停课不能退款。", "甲课停课可退款五百元，之前说不能退款不对。", "500", "CNY"),
    ("酒店订单取消预订无法退款。", "酒店订单取消预订可退款500美元，之前说无法退款不对。", "500", "USD"),
    ("甲课停课可以退款500元。", "甲课停课现在不能退款，之前说可以退款不对。", None, None),
])
def test_exact_scoped_refund_reversal_is_descriptive(first, change, amount, currency):
    hub = ConversationHub()
    before = request(hub, "start", question=first)
    after = request(hub, "turn", before, text=change)
    receipt = latest(after)["refund_revision"]
    assert receipt["outcome"] == "EXACT_SCOPE_REVERSAL" and receipt["authority"] == "NONE"
    assert receipt["prior"]["action"] == receipt["current"]["action"]
    assert (receipt["current"]["amount"], receipt["current"]["currency"]) == (amount, currency)
    assert not after["claims"] and not after["analysis"]


@pytest.mark.parametrize(("first", "change", "mode"), [
    ("甲课停课不能退款。", "同学说甲课停课可退款500元，之前说不能退款不对。", "REPORTED"),
    ("甲课停课不能退款。", "甲课停课可能能退500元，之前说不能退款不对。", "UNCERTAIN"),
    ("甲课停课不能退款。", "甲课停课可退款500元？之前说不能退款不对。", "QUESTION"),
    ("甲课停课不能退款。", "如果交回教材，甲课停课可退款500元，之前说不能退款不对。", "CONDITIONAL"),
    ("甲课停课不能退款。", "如果交回教材\n甲课停课可退款500元，之前说不能退款不对。", "CONDITIONAL"),
    ("甲课停课不能退款。", "甲课停课可退款500元，前提是交回教材，之前说不能退款不对。", "CONDITIONAL"),
    ("甲课停课不能退款。", "甲课停课可退款500元。前提是交回教材。之前说不能退款不对。", "CONDITIONAL"),
    ("甲课停课不能退款。", "乙课停课可退款500元，之前说不能退款不对。", "ASSERTED"),
    ("甲课停课不能退款。甲课停课可以退款400元。", "甲课停课可退款500元，之前说不能退款不对。", "ASSERTED"),
    ("甲课已报名。", "甲课停课可退款500元，之前说不能退款不对。", "ASSERTED"),
])
def test_refund_scope_or_epistemic_limits_prevent_a_reversal(first, change, mode):
    hub = ConversationHub()
    before = request(hub, "start", question=first)
    after = request(hub, "turn", before, text=change)
    turn = latest(after)
    [candidate] = turn["refund_candidates"]
    assert candidate["modality"] == mode and candidate["authority"] == "NONE"
    assert "refund_revision" not in turn
    if mode == "CONDITIONAL":
        condition = "如果交回教材" if "如果" in change else "前提是交回教材"
        assert_anchor(candidate["guard"], change, condition)


@pytest.mark.parametrize(("opening", "closing"), [("「", "」"), ("'", "'")])
def test_refund_candidates_do_not_extract_a_quoted_example(opening, closing):
    hub = ConversationHub()
    view = request(hub, "start", question="甲课停课不能退款。")
    view = request(hub, "turn", view, text=f"{opening}示例。甲课停课可退款500元。之前说不能退款不对。{closing}")
    assert "refund_candidates" not in latest(view) and "refund_revision" not in latest(view)


def test_only_an_explicit_linked_refund_changes_cash():
    hub = ConversationHub()
    day = datetime.now(UTC).date().isoformat()
    paid = {"id": "paid", "kind": "actual_expense", "amount": "2000", "date": day, "source": "合成课程付款"}
    refund = {"id": "refund", "kind": "actual_refund", "amount": "500", "date": day,
              "source": "合成到账凭证", "refund_of": "paid"}
    view = request(hub, "start", question=L03_PRIOR)
    view = request(hub, "update_resources", view, confirmed=True, resources={
        "as_of": day, "cash": {"currency": "CNY", "opening_balance": "3000", "opening_date": day,
                              "covered_through": day, "events": [paid]},
    })
    cash = view["resources"]["result"]["cash"]
    view = request(hub, "turn", view, text=L03_CHANGE)
    assert view["resources"]["result"]["cash"] == cash
    view = request(hub, "turn", view, text="这笔500元退款已到账。")
    [arrival] = latest(view)["refund_candidates"]
    assert (arrival["kind"], arrival["amount"], arrival["currency"], arrival["authority"]) == (
        "ARRIVAL_REPORT", "500", "CNY", "NONE",
    )
    assert "refund_revision" not in latest(view) and view["resources"]["result"]["cash"] == cash
    with pytest.raises(PermissionError):
        request(hub, "record_cash_event", view, event=refund, confirmed=False)
    with pytest.raises(ValueError, match="退款关联"):
        request(hub, "record_cash_event", view, event={**refund, "refund_of": "wrong"}, confirmed=True)
    view = request(hub, "record_cash_event", view, event=refund, confirmed=True)
    result = view["resources"]["result"]["cash"]
    assert result["balance"] == "1500.00" and result["applied_event_ids"] == ["paid", "refund"]


def test_v08_does_not_publish_release_refund_candidates():
    hub = ConversationHub()
    view = hub.start(L03_PRIOR, current=True)
    assert "refund_candidates" not in latest(view) and "refund_revision" not in latest(view)
