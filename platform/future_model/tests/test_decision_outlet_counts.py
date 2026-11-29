from hashlib import sha256

import pytest

from psychohistory.decision_conversation import ConversationHub
from psychohistory.decision_conversation_api import invoke
from psychohistory.decision_evidence import EvidenceLedger, confirm_claim, draft_claims
from psychohistory.decision_open_quantity import open_quantity_command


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


def open_claims(view):
    return [claim for claim in view["claims"] if claim["field"].startswith("open_quantity:")]


@pytest.mark.parametrize(("name", "amount"), [
    ("空插座数量", "1.5个"), ("空闲插座数", "1个半"), ("插座总量", "两人"),
    ("插座数", "两公里"), ("可用插座数量", "-1个"), ("插座总数", "两到三个"),
])
def test_named_outlet_record_requires_nonnegative_integer_items(name, amount):
    view = request(ConversationHub(), "start", question=f"记录「家里」的「{name}」为{amount}。")
    assert not open_claims(view)
    assert "非负整数" in view["summary"]["question"] and "个" in view["summary"]["question"]


@pytest.mark.parametrize("text", [
    "把「家里」的「空插座数量」改为1.5个。", "把家里的空插座数量改成两人。", "改成1.5个。", "改成1.5。",
])
def test_invalid_outlet_replacement_cannot_be_confirmed_by_short_ack(text):
    hub = ConversationHub()
    view = request(hub, "start", question="记录「家里」的「空插座数量」为一个。")
    [draft] = open_claims(view)
    confirmed = request(hub, "confirm", view, claim_ids=[draft["id"]])
    edit = request(hub, "turn", confirmed, text=text)
    [original] = open_claims(edit)
    assert original["id"] == draft["id"] and original["status"] == "UNKNOWN"
    assert latest(edit)["edits"][-1]["status"] == "UNRESOLVED_VALUE"
    assert "非负整数" in edit["summary"]["question"] and edit["summary"]["focus"] is None
    ack = request(hub, "turn", edit, text="对。")
    assert not any(claim["kind"] == "revision" for claim in open_claims(ack))


def test_zero_outlets_can_replace_a_count_after_current_explicit_confirmation():
    hub = ConversationHub()
    view = request(hub, "start", question="记录家里的插座总数为2.0个。")
    [draft] = open_claims(view)
    assert draft["value"] == "2"
    confirmed = request(hub, "confirm", view, claim_ids=[draft["id"]])
    edit = request(hub, "turn", confirmed, text="改为零。")
    original, replacement = open_claims(edit)
    assert (replacement["value"], replacement["unit"], replacement["prior_ids"]) == ("0", "item", [original["id"]])
    pair = [{"claim_id": replacement["id"], "supersedes": original["id"]}]
    with pytest.raises(ValueError, match="此会话已更新"):
        request(hub, "confirm", confirmed, corrections=pair)
    with pytest.raises(ValueError, match="请选择要替换的原条件"):
        request(hub, "confirm", edit, claim_ids=[replacement["id"]])
    checked = request(hub, "confirm", edit, corrections=pair)
    assert [item["status"] for item in open_claims(checked)] == ["SUPERSEDED", "USER_CONFIRMED"]


def test_other_open_quantities_still_accept_fractions_and_continuous_measurements():
    hub = ConversationHub()
    measured = request(hub, "start", question="记录「试验台」的「插座离地高度」为1.5米。")
    [draft] = open_claims(measured)
    assert (draft["field"], draft["value"], draft["unit"]) == ("open_quantity:插座离地高度", "1.5", "meter")
    confirmed = request(hub, "confirm", measured, claim_ids=[draft["id"]])
    edit = request(hub, "turn", confirmed, text="改成1.25。")
    assert (open_claims(edit)[-1]["value"], open_claims(edit)[-1]["unit"]) == ("1.25", "meter")
    other = request(hub, "start", question="记录「苗圃」的「育苗盒」为1.5个。")
    assert open_claims(other)[0]["value"] == "1.5"


def test_legacy_same_unit_fractional_ledger_can_be_explicitly_corrected():
    metadata = {"source_identity": "current_user", "channel": "user_self_report"}
    legacy = draft_claims(EvidenceLedger(), [{
        "kind": "fact", "role": "open_quantity", "field": "open_quantity:空插座数量", "subject": "家里",
        "value": "1.5", "unit": "item", "source": "记录「家里」的「空插座数量」为1.5个", "metadata": metadata,
    }], source_revision=1)
    original_id = legacy.entries[0].claim_id
    legacy = confirm_claim(legacy, original_id)
    reloaded = EvidenceLedger.model_validate_json(legacy.model_dump_json())
    [original] = reloaded.entries
    assert original.claim.value == "1.5"
    readback = {
        **original.claim.model_dump(), "id": original_id, "confirmed_at": original.confirmed_at,
        "source_revision": original.source_revision, "status": "USER_CONFIRMED",
    }
    [proposed] = open_quantity_command("把「家里」的「空插座数量」改为两个。", {}, [readback])
    proposed["metadata"].update(metadata)
    staged = draft_claims(reloaded, [proposed], source_revision=3)
    replacement_id = staged.entries[-1].claim_id
    corrected = confirm_claim(staged, replacement_id, mode="correct", supersedes=original_id)
    assert corrected.entries[0].claim.value == "1.5"
    assert corrected.entries[-1].claim.value == "2" and corrected.entries[-1].supersedes == original_id
