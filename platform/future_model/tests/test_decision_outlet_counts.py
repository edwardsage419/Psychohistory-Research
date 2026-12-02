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
    assert [item["status"] for item in after["claims"]] == ["REVIEW_REQUIRED", "REVIEW_REQUIRED"]
    assert after["analysis"] is None
    assert any(obligation["source"] == "我们两个人都得能用厨房"
               for obligation in after["semantic"]["blocking_obligations"])
    ident = sha256(new["anchor"]["id"].encode()).hexdigest()[:32]
    with pytest.raises(ValueError, match="仅可核对本会话中显示的项目"):
        request(hub, "confirm", after, claim_ids=[ident])
    ack = request(hub, "turn", after, text="对。")
    assert [item["status"] for item in ack["claims"]] == ["OBSOLETE", "OBSOLETE"]
    assert "outlet_count_revision" not in latest(ack)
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
    if prior == "家里一共有一个插座。":
        assert [item["status"] for item in after["claims"]] == ["REVIEW_REQUIRED", "REVIEW_REQUIRED"]
    else:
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


def outlet_pair(view):
    receipt = latest(view)["outlet_count_revision"]
    return {
        "source": {"candidate_id": receipt["current"]["anchor"]["id"], "source_revision": receipt["source_revision"]},
        "prior_source": {"candidate_id": receipt["prior"]["anchor"]["id"], "source_revision": receipt["prior_revision"]},
    }


@pytest.mark.parametrize(("original", "revision", "location", "availability", "expected"), [
    (S04_PRIOR, S04_CHANGE, "家里", "FREE", ("空插座数量", "1", "2")),
    ("办公室一共有四个插座。", "办公室插座总数改为零个。", "办公室", "TOTAL", ("插座总数", "4", "0")),
])
def test_exact_pair_confirms_revised_inventory_without_affirming_the_old_value(original, revision, location, availability, expected):
    hub = ConversationHub()
    prior = request(hub, "start", question=original)
    upcoming = request(hub, "turn", prior, text=revision)
    pair = outlet_pair(upcoming)
    [preview] = upcoming["semantic"]["pending_outlet_confirmations"]
    assert preview["location"] == location and preview["availability"] == availability
    assert preview["prior_source"]["source"] in original and preview["source"]["source"] in revision
    body = {**pair, "location": location, "availability": availability, "confirmed": True}
    for wrong in ({"location": "书房"}, {"availability": "TOTAL" if availability == "FREE" else "FREE"},
                  {"prior_source": {**pair["prior_source"], "candidate_id": "0" * 24}}):
        with pytest.raises(ValueError):
            request(hub, "confirm_outlet_revision", upcoming, **(body | wrong))
    with pytest.raises(PermissionError):
        request(hub, "confirm_outlet_revision", upcoming, **(body | {"confirmed": False}))
    assert [item["status"] for item in open_claims(upcoming)] == ["REVIEW_REQUIRED", "REVIEW_REQUIRED"]
    checked = request(hub, "confirm_outlet_revision", upcoming, **body)
    earlier, current = open_claims(checked)
    field, before, after = expected
    assert {(item["field"], item["subject"], item["unit"]) for item in (earlier, current)} == {
        (f"open_quantity:{field}", location, "item"),
    }
    assert [(item["value"], item["status"]) for item in (earlier, current)] == [(before, "OBSOLETE"), (after, "USER_CONFIRMED")]
    assert earlier["confirmed_at"] is None and current["supersedes"] is None
    assert current["replaces_proposal"] == earlier["id"]
    assert [item["metadata"]["observation_source"]["raw_sha256"] for item in (earlier, current)] == [
        sha256(text.encode()).hexdigest() for text in (original, revision)]
    assert not checked["semantic"].get("pending_outlet_confirmations")
    assert not checked["state"]["constraints"]
    with pytest.raises(ValueError):
        request(hub, "confirm_outlet_revision", checked, **body)
    withdrawn = request(hub, "withdraw_evidence", checked, claim_ids=[current["id"]], confirmed=True)
    assert not withdrawn["semantic"].get("pending_outlet_confirmations")
    with pytest.raises(ValueError):
        request(hub, "confirm_outlet_revision", withdrawn, **body)


@pytest.mark.parametrize(("original", "revision"), [
    ("只有一个空插座。", CHANGE),
    ("家里只有一个空插座。这条数字只是练习。", CHANGE),
    (PRIOR, CHANGE + "这条校对暂时作废。"),
    (PRIOR, "家里空插座数量改为两个，仅统计一层。"),
    ("这只是一次练习。家里只有一个空插座。", CHANGE),
    ("停电的时候，家里只有一个空插座。", CHANGE),
    ("这张表只统计二楼，家里只有一个空插座。", CHANGE),
    ("有人回答，家里只有一个空插座。", CHANGE),
    ("不要当成实测，家里只有一个空插座。", CHANGE),
    ("这个数字不能确认，家里只有一个空插座。", CHANGE),
    ("数值不得外推，家里只有一个空插座。", CHANGE),
])
def test_outlet_scope_confirmation_requires_complete_qualified_raw_sources(original, revision):
    hub = ConversationHub()
    prior = request(hub, "start", question=original)
    upcoming = request(hub, "turn", prior, text=revision)
    assert not upcoming["semantic"].get("pending_outlet_confirmations") and not open_claims(upcoming)
    if latest(upcoming).get("outlet_count_revision"):
        with pytest.raises(ValueError):
            request(hub, "confirm_outlet_revision", upcoming, **outlet_pair(upcoming),
                    location="家里", availability="FREE", confirmed=True)


@pytest.mark.parametrize(("location", "label"), [
    ("家里", "可用插座数"), ("我家", "可用插座数"), ("家里", "可用插座个数"),
    ("家里", "空余插座数"), ("家里", "空置插座数"),
])
def test_active_alias_of_same_outlet_scope_cannot_be_retired_as_an_unconfirmed_origin(location, label):
    hub = ConversationHub()
    first = request(hub, "start", question=f"记录「{location}」的「{label}」为三个。")
    [existing] = open_claims(first)
    verified = request(hub, "confirm", first, claim_ids=[existing["id"]])
    before = request(hub, "turn", verified, text=PRIOR)
    after = request(hub, "turn", before, text=CHANGE)
    assert latest(after)["outlet_count_revision"]["authority"] == "NONE"
    assert not after["semantic"].get("pending_outlet_confirmations")
    with pytest.raises(ValueError):
        request(hub, "confirm_outlet_revision", after, **outlet_pair(after), location="家里", availability="FREE", confirmed=True)
    [current] = open_claims(after)
    assert (current["id"], current["value"], current["status"]) == (existing["id"], "3", "USER_CONFIRMED")


def test_outlet_confirmation_closes_only_its_exact_edit_and_allows_scoped_readback(tmp_path):
    from psychohistory.decision_conversation_api import create_conversation_root

    hub = create_conversation_root(tmp_path)
    original = request(hub, "start", question=(
        "我想在「方案甲」和「方案乙」之间选一个。方案甲费用200元。方案乙费用300元。预算不能超过250元。"
    ))
    original = request(hub, "confirm", original, accept_context=True, claim_ids=[x["id"] for x in original["claims"]],
                       option_ids=[x["id"] for x in original["options"]])
    original = request(hub, "turn", original, text=PRIOR)
    correction = request(hub, "turn", original, text=S04_CHANGE)
    assert [item["source"] for item in correction["semantic"]["blocking_obligations"]] == ["之前那个数字不准"]
    current = request(hub, "confirm_outlet_revision", correction, **outlet_pair(correction),
                      location="家里", availability="FREE", confirmed=True)
    assert not current["semantic"]["blocking_obligations"]
    verified = request(hub, "confirm", current, accept_context=True)
    assert [item["status"] for item in verified["analysis"]["feasibility"]] == ["ACCEPT", "REJECT"]
    assert [constraint["threshold"] for constraint in verified["state"]["constraints"]] == ["250"]
    epoch = hub.records.grant()["epoch"]
    saved = request(hub, "save", verified, epoch=epoch, save_confirmed=True)
    observations = [item for item in saved["analysis"]["conversation"]["evidence_history"]
                    if item["field"] == "open_quantity:空插座数量"]
    assert [item["status"] for item in observations] == ["OBSOLETE", "USER_CONFIRMED"]
    reader = request(hub, "start", question="查看以前的家用记录。")
    recalled = request(hub, "recall_open_quantity", reader, epoch=epoch, decision_id=saved["decision_id"], confirmed=True,
                       text="查前次记录的「家里」的「空插座数量」。")
    assert recalled["authority"] == "NONE" and [item["value"] for item in recalled["values"]] == ["2"]
    [pair] = saved["observation_replacements"]
    assert [pair[key]["proof"] for key in ("prior", "current")] == [
        item["metadata"]["observation_source"] for item in observations
    ]
    assert pair["prior"]["confirmed_at"] is None and pair["prior"]["status"] == "OBSOLETE"
    assert pair["current"]["replaces_proposal"] == pair["prior"]["id"]
    backup = hub.records.export(epoch)
    assert backup["backup_version"] == "1.9.0"
    local = hub.records.root / "records.sqlite3"
    local.rename(tmp_path / "before-restore.sqlite3")
    hub = create_conversation_root(tmp_path)
    preview = hub.records.restore(epoch, backup)
    assert preview["eligible"] and not local.exists()
    assert hub.records.restore(epoch, backup, confirm=True)["decision_count"] == 1
    restored = hub.records.get(epoch, saved["decision_id"])["snapshots"][-1]
    assert restored["observation_replacements"] == [pair]
    assert restored["analysis_status"] == "RECOMPUTE_REQUIRED" and restored["analysis"] is None
    reader = request(hub, "start", question="查看以前的家用记录。")
    recalled = request(hub, "recall_open_quantity", reader, epoch=epoch, decision_id=saved["decision_id"], confirmed=True,
                       text="查前次记录的「家里」的「空插座数量」。")
    assert recalled["authority"] == "NONE" and [item["value"] for item in recalled["values"]] == ["2"]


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
