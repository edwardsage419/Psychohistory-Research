"""Author development probes for scope-preserving conversational revisions."""
import pytest

from psychohistory.decision_conversation import ConversationHub
from psychohistory.decision_conversation_api import Correction


def revise(hub, view, text):
    return hub.turn(view["session_id"], view["revision"], text, session_instance=view["session_instance"])


def check(hub, view, correction=None):
    return hub.confirm(
        view["session_id"], view["revision"], session_instance=view["session_instance"], accept_context=True,
        claim_ids=[c["id"] for c in view["claims"] if c["status"] == "PROVISIONAL"],
        option_ids=[o["id"] for o in view["options"]],
        corrections=[correction] if correction else [],
    )


def statuses(view):
    return {item["label"]: item["status"] for item in view["analysis"]["feasibility"]}


def test_ordered_reference_inherits_currency_and_basis_with_exact_correction():
    hub = ConversationHub()
    start = hub.start(
        "在甲和乙之间选。每月税后工资至少一万二千元。"
        "甲：月薪税后一万三千元。乙：月薪税后一万六千元。",
        release=True,
    )
    view = check(hub, start)
    assert statuses(view) == {"甲": "ACCEPT", "乙": "ACCEPT"}
    revised = revise(hub, view, "后者的工资改成一万一千。")
    old = next(c for c in view["claims"] if c["field"] == "income" and c["subject"] == "乙")
    [new] = [c for c in revised["claims"] if c["source"] == "后者的工资改成一万一千"]
    assert (new["subject"], new["value"], new["unit"], new["prior_ids"]) == ("乙", "11000", "yuan/month", [old["id"]])
    assert revised["analysis"] is None
    with pytest.raises(ValueError):
        check(hub, revised)
    checked = check(hub, revised, Correction(claim_id=new["id"], supersedes=old["id"]))
    assert statuses(checked) == {"甲": "ACCEPT", "乙": "REJECT"}
    assert next(c for c in checked["claims"] if c["id"] == old["id"])["status"] == "SUPERSEDED"


def test_ambiguous_revision_reports_one_clarification_without_adding_measurement():
    hub = ConversationHub()
    view = check(hub, hub.start(
        "比较甲和乙。步行最多十五分钟。甲：步行十二分钟。乙：步行八分钟。", release=True))
    revised = revise(hub, view, "那个的步行时间改成十分钟。")
    edit = revised["semantic"]["turns"][-1]["edits"][0]
    assert edit["status"] == "AMBIGUOUS_TARGET"
    assert len(edit["possible_claims"]) == 2
    assert "哪个" in revised["summary"]["question"]
    assert not any(c["source"] == "那个的步行时间改成十分钟" for c in revised["claims"])


def test_elliptical_bound_retains_strictness_and_other_native_constraints():
    hub = ConversationHub()
    view = check(hub, hub.start(
        "等候必须少于十五分钟。步行最多二十分钟。甲：排队十分钟。甲：步行十分钟。"
        "乙：排队八分钟。乙：步行九分钟。", release=True))
    revised = revise(hub, view, "等候那条改成十。")
    old = next(c for c in view["claims"] if c["field"] == "duration_wait_max")
    [new] = [c for c in revised["claims"] if c["source"] == "等候那条改成十"]
    assert (new["operator"], new["unit"], new["prior_ids"]) == ("<", "minute", [old["id"]])
    checked = check(hub, revised, Correction(claim_id=new["id"], supersedes=old["id"]))
    assert statuses(checked) == {"甲": "REJECT", "乙": "ACCEPT"}
    assert any(c["field"] == "duration_walk_max" and c["status"] == "USER_CONFIRMED" for c in checked["claims"])


@pytest.mark.parametrize("text", ["后者的工资改成一万一千美元。", "后者的工资改成每年一万一千元。",
                                  "后者的工资改成一万一千，前提是每周到岗。"])
def test_incompatible_or_contingent_revisions_never_inherit(text):
    hub = ConversationHub()
    view = check(hub, hub.start(
        "在甲和乙之间选。甲：月薪税后一万三千元。乙：月薪税后一万六千元。", release=True))
    revised = revise(hub, view, text)
    assert not any(c["kind"] == "revision" and c["field"] == "income" for c in revised["claims"])


def test_readback_can_be_confirmed_in_plain_language_and_recalculates():
    hub = ConversationHub()
    view = check(hub, hub.start(
        "在甲和乙之间选。通勤最多二十分钟。甲：通勤十分钟。乙：通勤二十分钟。", release=True))
    pending = revise(hub, view, "后者的通勤改成二十五分钟。")
    assert pending["summary"]["focus"].startswith("confirm_correction:")
    assert pending["analysis"] is None
    confirmed = revise(hub, pending, "是")
    assert statuses(confirmed) == {"甲": "ACCEPT", "乙": "REJECT"}
    assert any(c["status"] == "SUPERSEDED" and c["field"] == "duration_travel" for c in confirmed["claims"])


def test_order_reference_does_not_use_option_display_order():
    hub = ConversationHub()
    view = check(hub, hub.start(
        "在甲和乙之间选。通勤最多二十分钟。甲：通勤十分钟。乙：通勤二十分钟。", release=True))
    reordered = hub.reorder_options(
        view["session_id"], view["revision"], [o["id"] for o in reversed(view["options"])],
        confirmed=True, session_instance=view["session_instance"])
    pending = revise(hub, reordered, "后者的通勤改成二十五分钟。")
    assert next(c["subject"] for c in pending["claims"] if c["status"] == "PROVISIONAL") == "乙"


def test_explicit_withdrawal_readback_preserves_immutable_evidence():
    hub = ConversationHub()
    view = check(hub, hub.start(
        "通勤最多二十分钟。步行最多十分钟。甲：通勤十分钟。甲：步行八分钟。"
        "乙：通勤三十分钟。乙：步行九分钟。", release=True))
    pending = revise(hub, view, "撤掉通勤上限。")
    assert pending["summary"]["focus"].startswith("confirm_withdrawal:")
    original = next(c for c in pending["claims"] if c["field"] == "duration_travel_max")
    assert original["status"] == "UNKNOWN" and original["confirmed_at"]
    finished = revise(hub, pending, "对")
    assert statuses(finished) == {"甲": "ACCEPT", "乙": "ACCEPT"}
    assert next(c for c in finished["claims"] if c["id"] == original["id"])["status"] == "WITHDRAWN"


def test_context_confirmation_alone_does_not_reuse_disputed_measurements():
    hub = ConversationHub()
    prior = check(hub, hub.start(
        "在甲和乙之间选。通勤最多二十分钟。甲：通勤十分钟。乙：通勤十五分钟。", release=True))
    for edit, expected in (
        ("那个的通勤改成三十分钟。", {"甲": "UNRESOLVED", "乙": "UNRESOLVED"}),
        ("后者的通勤改成三十美元。", {"甲": "ACCEPT", "乙": "UNRESOLVED"}),
    ):
        pending = revise(hub, prior, edit)
        reviewed = hub.confirm(pending["session_id"], pending["revision"], accept_context=True,
                               session_instance=pending["session_instance"])
        assert statuses(reviewed) == expected
        prior = check(hub, hub.start(
            "在甲和乙之间选。通勤最多二十分钟。甲：通勤十分钟。乙：通勤十五分钟。", release=True))


@pytest.mark.parametrize(("edit", "subject"), [
    ("比较乙和甲。后者的通勤改成三十分钟。", "甲"),
    ("后者的通勤改成三十分钟。比较乙和甲。", "乙"),
])
def test_pair_declarations_become_effective_at_their_source_span(edit, subject):
    hub = ConversationHub()
    view = check(hub, hub.start(
        "在甲和乙之间选。通勤最多二十分钟。甲：通勤十分钟。乙：通勤十五分钟。", release=True))
    pending = revise(hub, view, edit)
    [claim] = [c for c in pending["claims"] if c["kind"] == "revision"]
    assert claim["subject"] == subject
    assert pending["semantic"]["turns"][-1]["references"][0]["possible_targets"] == [subject]


def test_revised_readback_uses_only_latest_pending_change():
    hub = ConversationHub()
    original = check(hub, hub.start(
        "在甲和乙之间选。通勤最多二十分钟。甲：通勤十分钟。乙：通勤十五分钟。", release=True))
    first = revise(hub, original, "后者的通勤改成二十五分钟。")
    second = revise(hub, first, "后者的通勤改成三十五分钟。")
    assert "35" in second["summary"]["question"]
    assert any(c["status"] == "OBSOLETE" and c["value"] == "25" for c in second["claims"])
    result = revise(hub, second, "对")
    assert statuses(result) == {"甲": "ACCEPT", "乙": "REJECT"}
    assert [c["value"] for c in result["claims"] if c["supersedes"]] == ["35"]
