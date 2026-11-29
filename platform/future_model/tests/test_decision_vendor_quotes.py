from hashlib import sha256

import pytest

from psychohistory.decision_conversation import ConversationHub
from psychohistory.decision_conversation_api import invoke


PRIOR = "修旧相机大约五百，买二手相机费用还未知。想把拍摄质量维持住。"
REPORT = "维修店说要七百，但还没有书面报价。"


def request(hub, operation, view=None, **body):
    if view:
        body.update({key: view[key] for key in ("session_id", "session_instance", "revision")})
    return invoke(hub, operation, body, release=True)


def receipts(view):
    return view["semantic"]["turns"][-1].get("vendor_quote_candidates", [])


def check_anchor(anchor, text, expected):
    start, end = anchor["span"]["start"], anchor["span"]["end"]
    assert anchor["source"] == text[start:end] == expected
    digest = sha256(text.encode()).hexdigest()
    assert anchor["id"] == sha256(f"{digest}:{start}:{end}".encode()).hexdigest()[:24]


def test_public_s12_keeps_offer_denomination_and_adoption_open():
    hub = ConversationHub()
    before = request(hub, "start", question=PRIOR)
    after = request(hub, "turn", before, text=REPORT)
    [quote] = receipts(after)
    assert quote["amount"]["value"] == "700" and quote["amount"]["currency"] is None
    assert quote["authority"] == "NONE" and quote["evidence"] == "NO_WRITTEN_QUOTE_REPORTED"
    assert quote["target"]["origin"] == "PRIOR_UNIQUE" and quote["target"]["source_revision"] == before["revision"]
    assert "VERIFY_CURRENCY" in quote["needs_review"]
    check_anchor(quote["actor"], REPORT, "维修店")
    check_anchor(quote["amount"]["number"], REPORT, "七百")
    check_anchor(quote["document_status"], REPORT, "但还没有书面报价")
    check_anchor(quote["target"]["anchor"], PRIOR, "修旧相机")
    assert not after["claims"] and after["analysis"] is None
    fabricated_id = sha256(quote["anchor"]["id"].encode()).hexdigest()[:32]
    with pytest.raises(ValueError, match="仅可核对本会话中显示的项目"):
        request(hub, "confirm", after, claim_ids=[fabricated_id])
    ack = request(hub, "turn", after, text="对。")
    assert not ack["claims"] and not receipts(ack)


@pytest.mark.parametrize(("report", "evidence", "currency", "origin", "status"), [
    ("维修店口头报价七百元。", "ORAL_QUOTE_REPORTED", "CNY", "PRIOR_UNIQUE", "REPORTED"),
    ("维修店给了书面报价七百美元。", "WRITTEN_QUOTE_REPORTED", "USD", "PRIOR_UNIQUE", "REPORTED"),
    ("维修店说修旧相机要人民币七百美元。", "UNSPECIFIED", None, "EXPLICIT", "REPORTED"),
    ("如果有配件，维修店说要七百元。", "UNSPECIFIED", "CNY", None, "CONDITIONAL"),
    ("维修店说要七百元吗？", "UNSPECIFIED", "CNY", None, "QUESTION"),
    ("维修店说可能要七百元。", "UNSPECIFIED", "CNY", None, "UNCERTAIN"),
    ("朋友说；维修店说要七百元。", "UNSPECIFIED", "CNY", None, "UNCERTAIN"),
    ("维修店说要七百元；如果有配件。", "UNSPECIFIED", "CNY", None, "CONDITIONAL"),
    ("维修店给了书面报价七百元；没有书面报价。", "CONFLICTING_DOCUMENT_REPORTS", "CNY", "PRIOR_UNIQUE", "REPORTED"),
    ("维修店说要七百元，预算是多少？", "UNSPECIFIED", "CNY", "PRIOR_UNIQUE", "REPORTED"),
    ("维修店说要七百元，如果下雨我就不买。", "UNSPECIFIED", "CNY", "PRIOR_UNIQUE", "REPORTED"),
    ("维修店说要七百元，但没有书面报价，仍未核实。", "NO_WRITTEN_QUOTE_REPORTED", "CNY", None, "UNCERTAIN"),
])
def test_reported_quote_evidence_remains_descriptive(report, evidence, currency, origin, status):
    hub = ConversationHub()
    before = request(hub, "start", question=PRIOR)
    after = request(hub, "turn", before, text=report)
    [quote] = receipts(after)
    assert (quote["evidence"], quote["amount"]["currency"], quote["scope"]) == (evidence, currency, status)
    assert (quote["target"] and quote["target"]["origin"]) == origin
    assert quote["authority"] == "NONE" and not after["claims"]


def test_competing_repair_actions_need_an_explicit_target():
    hub = ConversationHub()
    prior = "修甲相机大约五百。修乙相机大约六百。"
    before = request(hub, "start", question=prior)
    after = request(hub, "turn", before, text=REPORT)
    [quote] = receipts(after)
    assert quote["target"] is None and "VERIFY_SUBJECT" in quote["needs_review"]
    explicit = "维修店说修甲相机要七百元。"
    next_view = request(hub, "turn", after, text=explicit)
    [quote] = receipts(next_view)
    assert quote["target"]["source_revision"] == next_view["revision"]
    check_anchor(quote["target"]["anchor"], explicit, "修甲相机")


def test_quote_preserves_existing_budget_and_an_independent_new_requirement():
    hub = ConversationHub()
    before = request(hub, "start", question=PRIOR + "预算最多六百元。")
    [budget] = [item for item in before["claims"] if item["field"] == "cost_max"]
    before = request(hub, "confirm", before, claim_ids=[budget["id"]])
    after = request(hub, "turn", before, text=REPORT + "步行最多20分钟。")
    [quote] = receipts(after)
    assert quote["authority"] == "NONE"
    assert [(item["field"], item["value"], item["status"]) for item in after["claims"]] == [
        ("cost_max", "600", "USER_CONFIRMED"), ("duration_walk_max", "20", "PROVISIONAL"),
    ]


@pytest.mark.parametrize(("prior", "report"), [
    ("修甲相机。", "考虑修乙相机，维修店说要七百元。"),
    ("修甲相机。", "考虑修乙相机。维修店说要七百元。"),
    ("修旧相机；前提是有配件。", "维修店说要七百元。"),
])
def test_quote_does_not_inherit_a_competing_or_conditional_repair(prior, report):
    hub = ConversationHub()
    before = request(hub, "start", question=prior)
    after = request(hub, "turn", before, text=report)
    [quote] = receipts(after)
    assert quote["target"] is None
    assert "VERIFY_SUBJECT" in quote["needs_review"]


@pytest.mark.parametrize("report", ["维修店说要七百元吗？", "维修店说要七百元吧。", "维修店说要七百元，对吗？"])
def test_quote_question_does_not_implicitly_confirm_the_pending_budget(report):
    hub = ConversationHub()
    before = request(hub, "start", question="修旧相机。预算最多六百元。")
    [budget] = before["claims"]
    after = request(hub, "turn", before, text=report)
    [quote] = receipts(after)
    assert quote["scope"] == "QUESTION"
    assert after["summary"]["focus"] is None
    ack = request(hub, "turn", after, text="对。")
    assert [(item["id"], item["status"]) for item in ack["claims"]] == [(budget["id"], "PROVISIONAL")]
    checked = request(hub, "confirm", ack, claim_ids=[budget["id"]])
    assert [(item["id"], item["status"]) for item in checked["claims"]] == [(budget["id"], "USER_CONFIRMED")]


def test_vendor_quote_neither_revises_known_costs_nor_blocks_a_user_supplied_cost():
    hub = ConversationHub()
    initial = request(hub, "start", question="甲：费用为五百元。乙：费用为六百元。修甲相机。")
    before = request(hub, "confirm", initial, claim_ids=[item["id"] for item in initial["claims"]])
    after = request(hub, "turn", before, text="维修店说修甲相机要七百元。")
    [quote] = receipts(after)
    assert quote["authority"] == "NONE" and after["claims"] == before["claims"]
    own = request(hub, "turn", after, text="甲：费用为七百元。")
    assert not receipts(own)
    [draft] = [item for item in own["claims"] if item["value"] == "700"]
    assert draft["status"] == "PROVISIONAL"
    checked = request(hub, "confirm", own, claim_ids=[draft["id"]])
    assert any(item["id"] == draft["id"] and item["confirmed_at"] for item in checked["claims"])
