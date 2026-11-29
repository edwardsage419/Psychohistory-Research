import pytest

from psychohistory.decision_conversation import ConversationHub


def test_open_quantity_can_be_corrected_and_withdrawn_without_math_authority():
    hub = ConversationHub()
    view = hub.start("记录「苗圃」的「育苗盒」为12个。", release=True)
    [draft] = [c for c in view["claims"] if c["field"] == "open_quantity:育苗盒"]
    assert draft["status"] == "PROVISIONAL"
    assert [draft["subject"], draft["value"], draft["unit"]] == ["苗圃", "12", "item"]

    def turn(view, text):
        return hub.turn(view["session_id"], view["revision"], text, session_instance=view["session_instance"])

    view = hub.confirm(view["session_id"], view["revision"], claim_ids=[draft["id"]],
                       session_instance=view["session_instance"])
    update = turn(view, "把「苗圃」的「育苗盒」改为15个。")
    [replacement] = [c for c in update["claims"] if c["kind"] == "revision"]
    assert replacement["prior_ids"] == [draft["id"]]
    assert update["summary"]["focus"] == "confirm_correction:" + replacement["id"]
    accepted = turn(update, "对")
    assert next(c for c in accepted["claims"] if c["id"] == replacement["id"])["supersedes"] == draft["id"]
    withdrawal = turn(accepted, "撤回「苗圃」的「育苗盒」。")
    assert withdrawal["summary"]["focus"] == "confirm_withdrawal:" + replacement["id"]
    withdrawn = turn(withdrawal, "对")
    assert next(c for c in withdrawn["claims"] if c["id"] == replacement["id"])["status"] == "WITHDRAWN"
    assert withdrawn["analysis"] is None


def test_unrelated_attribution_or_incompatible_dimension_cannot_replace_open_quantity():
    hub = ConversationHub()
    view = hub.start("记录「苗圃」的「育苗盒」为12个。", release=True)
    [draft] = [c for c in view["claims"] if c["field"].startswith("open_quantity:")]
    view = hub.confirm(view["session_id"], view["revision"], claim_ids=[draft["id"]],
                       session_instance=view["session_instance"])
    view = hub.turn(view["session_id"], view["revision"], "把「苗圃」的「育苗盒」改为15公里。",
                    session_instance=view["session_instance"])
    assert not any(c["kind"] == "revision" for c in view["claims"])
    assert view["semantic"]["turns"][-1]["edits"][-1]["needs_value"]
    assert next(c for c in view["claims"] if c["id"] == draft["id"])["status"] == "UNKNOWN"


def test_exact_edit_invalidates_a_pending_open_quantity():
    hub = ConversationHub()
    old = hub.start("记录「苗圃」的「育苗盒」为12个。", release=True)
    [claim] = [c for c in old["claims"] if c["kind"] == "open_quantity"]
    view = hub.turn(old["session_id"], old["revision"], "把「苗圃」的「育苗盒」改为15个。",
                    session_instance=old["session_instance"])
    assert next(c for c in view["claims"] if c["id"] == claim["id"])["status"] == "OBSOLETE"
    with pytest.raises(ValueError):
        hub.confirm(view["session_id"], view["revision"], claim_ids=[claim["id"]],
                    session_instance=view["session_instance"])
