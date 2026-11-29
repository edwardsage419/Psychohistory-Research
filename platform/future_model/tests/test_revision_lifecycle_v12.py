"""Development regression tests for native revision lifecycle."""
import pytest

from psychohistory.decision_conversation import ConversationHub
from psychohistory.decision_conversation_api import Correction


def binding(view):
    return (view["session_id"], view["revision"]), {"session_instance": view["session_instance"]}


def turn(hub, view, text):
    args, kwargs = binding(view)
    return hub.turn(*args, text, **kwargs)


def confirm(hub, view):
    args, kwargs = binding(view)
    return hub.confirm(*args, **kwargs, accept_context=True,
                       claim_ids=[c["id"] for c in view["claims"] if c["status"] == "PROVISIONAL"],
                       option_ids=[o["id"] for o in view["options"]])


def shared_time(view):
    [result] = view["semantic"]["shared_time"]["results"]
    return result


def test_latest_shared_time_readback_replaces_exact_demand_and_recomputes():
    hub = ConversationHub()
    view = confirm(hub, hub.start(
        "我每周有10小时可支配时间。备考计划每周需要4小时。", release=True))
    view = confirm(hub, turn(hub, view, "实习通勤每周占用7小时。"))
    view = confirm(hub, turn(hub, view, "实习通勤和备考计划一起安排。"))
    prior = next(c for c in view["claims"] if c["subject"] == "备考计划")
    assert shared_time(view)["margin_minutes"] == ["-60", "-60"]

    pending = turn(hub, view, "备考计划的占用改为3小时。")
    first = next(c for c in pending["claims"] if c["kind"] == "revision")
    assert pending["summary"]["focus"] == f"confirm_correction:{first['id']}"
    assert shared_time(pending)["status"] == "UNKNOWN"
    assert pending["result"]["receipt_sha256"] != view["result"]["receipt_sha256"]

    latest = turn(hub, pending, "备考计划的占用改为2小时。")
    assert next(c for c in latest["claims"] if c["id"] == first["id"])["status"] == "OBSOLETE"
    args, kwargs = binding(latest)
    with pytest.raises(ValueError):
        hub.confirm(*args, **kwargs, corrections=[Correction(claim_id=first["id"], supersedes=prior["id"])])

    completed = turn(hub, latest, "对")
    replacement = next(c for c in completed["claims"] if c["supersedes"] == prior["id"])
    assert replacement["value"] == "120"
    assert shared_time(completed)["margin_minutes"] == ["60", "60"]
    assert {c["id"] for c in shared_time(completed)["dependencies"]} & {prior["id"], replacement["id"]} == {
        replacement["id"],
    }


def test_directly_parsed_bound_still_uses_exact_native_readback():
    hub = ConversationHub()
    view = confirm(hub, hub.start(
        "步行必须少于二十分钟。甲：步行十二分钟。乙：步行九分钟。", release=True))
    prior = next(c for c in view["claims"] if c["field"] == "duration_walk_max")
    pending = turn(hub, view, "步行上限改为十二分钟。")
    [draft] = [c for c in pending["claims"] if c["status"] == "PROVISIONAL"]
    assert draft["metadata"]["revision_binding"]["prior_claim_id"] == prior["id"]
    assert pending["summary"]["focus"] == f"confirm_correction:{draft['id']}"
    with pytest.raises(ValueError, match="当前版本"):
        turn(hub, view, "对")
    revised = turn(hub, pending, "对")
    assert {row["label"]: row["status"] for row in revised["analysis"]["feasibility"]} == {
        "甲": "REJECT", "乙": "ACCEPT",
    }


def test_negative_readback_dismisses_interpretation_and_keeps_evidence_disputed():
    hub = ConversationHub()
    view = confirm(hub, hub.start(
        "在甲和乙之间选。步行最多二十分钟。甲：步行十分钟。乙：步行十五分钟。", release=True))
    pending = turn(hub, view, "后者的步行改成三十分钟。")
    [draft] = [c for c in pending["claims"] if c["kind"] == "revision"]
    [prior_id] = draft["prior_ids"]
    dismissed = turn(hub, pending, "不对。")
    claims = {claim["id"]: claim for claim in dismissed["claims"]}
    assert claims[draft["id"]]["status"] == "DISMISSED"
    assert claims[prior_id]["status"] == "UNKNOWN"
    assert not claims[draft["id"]]["supersedes"]
    assert any(row["outcome"] == "DISMISSED_INTERPRETATION" and row["claim_id"] == draft["id"]
               for row in dismissed["semantic"]["reviewed_edits"])
    later = turn(hub, dismissed, "对")
    assert not any(c["supersedes"] == prior_id for c in later["claims"])


@pytest.mark.parametrize("new_text", [
    "备考计划的占用改为200小时。",
    "备考计划的占用改为3小时。备考计划的占用改为2小时。",
])
def test_unclear_new_resource_edit_cannot_commit_earlier_value(new_text):
    hub = ConversationHub()
    view = confirm(hub, hub.start(
        "我每周有10小时可支配时间。备考计划每周需要4小时。", release=True))
    pending = turn(hub, view, "备考计划的占用改为3小时。")
    [draft] = [c for c in pending["claims"] if c["kind"] == "revision"]
    unclear = turn(hub, pending, new_text)
    assert next(c for c in unclear["claims"] if c["id"] == draft["id"])["status"] == "OBSOLETE"
    assert "新数值和单位" in unclear["summary"]["question"]
    answered = turn(hub, unclear, "对。")
    assert not any(c["supersedes"] for c in answered["claims"])


def test_multiple_bound_edits_in_one_turn_require_clarification():
    hub = ConversationHub()
    view = confirm(hub, hub.start(
        "步行必须少于二十分钟。甲：步行十二分钟。乙：步行九分钟。", release=True))
    unclear = turn(hub, view, "步行上限改为十二分钟。步行上限改为九分钟。")
    assert unclear["summary"]["focus"] is None
    answered = turn(hub, unclear, "对。")
    assert not any(c["supersedes"] for c in answered["claims"])
