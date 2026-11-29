from psychohistory.decision_conversation import ConversationHub


def turn(hub, view, text):
    return hub.turn(view["session_id"], view["revision"], text, session_instance=view["session_instance"])


def test_named_open_quantity_and_later_reference_to_declared_pair():
    hub = ConversationHub()
    view = hub.start("我想在青榆棚和远杉棚之间选。", release=True)
    view = turn(hub, view, "记录青榆棚的保温层厚度为2米。")
    [old] = [c for c in view["claims"] if c["kind"] == "open_quantity"]
    view = hub.confirm(view["session_id"], view["revision"], claim_ids=[old["id"]],
                       session_instance=view["session_instance"])
    mismatch = turn(hub, view, "把后者的保温层厚度改为3。")
    assert not any(c["kind"] == "revision" for c in mismatch["claims"])
    view = turn(hub, mismatch, "把前者的保温层厚度改为3。")
    [edit] = [c for c in view["claims"] if c["kind"] == "revision"]
    assert edit["prior_ids"] == [old["id"]]
    assert (edit["subject"], edit["value"], edit["unit"]) == ("青榆棚", "3", "meter")
    view = turn(hub, view, "对。")
    assert next(c for c in view["claims"] if c["id"] == edit["id"])["supersedes"] == old["id"]


def test_unconfirmed_registered_revision_is_linked_but_original_requires_review():
    hub = ConversationHub()
    view = hub.start("步行最多二十分钟。", release=True)
    [original] = [c for c in view["claims"] if c["field"] == "duration_walk_max"]
    draft = turn(hub, view, "步行上限改为十八分钟。")
    [edit] = [c for c in draft["claims"] if c["kind"] == "revision"]
    assert edit["prior_ids"] == [original["id"]]
    assert draft["summary"]["focus"] != f"confirm_correction:{edit['id']}"
    assert draft["analysis"] is None


def test_dismissed_antecedent_invalidates_its_pending_revision():
    hub = ConversationHub()
    view = hub.start("步行最多二十分钟。", release=True)
    [original] = view["claims"]
    view = turn(hub, view, "步行上限改为十八分钟。")
    [edit] = [c for c in view["claims"] if c["kind"] == "revision"]
    view = hub.confirm(view["session_id"], view["revision"], dismiss_claim_ids=[original["id"]],
                       session_instance=view["session_instance"])
    assert next(c for c in view["claims"] if c["id"] == edit["id"])["status"] == "OBSOLETE"


def test_conflicting_changes_to_an_unconfirmed_antecedent_require_resolution():
    hub = ConversationHub()
    view = hub.start("步行最多二十分钟。", release=True)
    view = turn(hub, view, "步行上限改为十八分钟。步行上限改为十七分钟。")
    assert not any(c["kind"] == "revision" for c in view["claims"])
    assert [edit["status"] for edit in view["semantic"]["turns"][-1]["edits"]] == [
        "CONFLICTING_EDITS", "CONFLICTING_EDITS",
    ]


def test_immediate_open_quantity_correction_can_omit_target_and_unit():
    hub = ConversationHub()
    view = hub.start("记录榆苑的接线盒为12个。", release=True)
    [original] = view["claims"]
    view = hub.confirm(view["session_id"], view["revision"], claim_ids=[original["id"]],
                       session_instance=view["session_instance"])
    proposed = turn(hub, view, "改成13。")
    [edit] = [c for c in proposed["claims"] if c["kind"] == "revision"]
    assert (edit["prior_ids"], edit["unit"], edit["value"]) == ([original["id"]], "item", "13")
    invalidated = turn(hub, proposed, "我们先看看别的安排。")
    unrelated = turn(hub, invalidated, "改成14。")
    assert [c["id"] for c in unrelated["claims"] if c["kind"] == "revision"] == [edit["id"]]
