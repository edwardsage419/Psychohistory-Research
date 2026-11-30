import pytest

from psychohistory import decision_conversation, decision_evidence
from psychohistory.decision_conversation import ConversationHub
from psychohistory.decision_conversation_api import invoke
from psychohistory.decision_obligation_revision import HALF_DAY_GOAL_FIELD


QUESTION = "我想在「方案甲」和「方案乙」之间选一个。每周至少保留半天。方案甲：费用400元。方案乙：费用600元。预算最多500元。"
CHANGE = "半天这项只是我希望做到的目标，不作为强制条件了。"
OP = "confirm_obligation_softening"


def call(hub, operation, view=None, **body):
    if view:
        body.update({key: view[key] for key in ("session_id", "session_instance", "revision")})
    return invoke(hub, operation, body, release=True)


def review(view):
    return view["semantic"]["turns"][-1]["obligation_softening_review"]


def selection(view):
    item = review(view)
    return {"candidate_id": item["target"]["id"], "source_revision": item["source_revision"],
            "prior_obligation_id": item["prior"]["id"], "prior_source_revision": item["prior"]["revision"]}


def test_explicit_softening_changes_only_the_bound_prior_obligation():
    hub = ConversationHub()
    original = call(hub, "start", question=QUESTION)
    before = call(hub, "confirm", original, accept_context=True, claim_ids=[item["id"] for item in original["claims"]],
                  option_ids=[item["id"] for item in original["options"]])
    assert before["analysis"] is None
    [obligation] = before["semantic"]["blocking_obligations"]
    assert obligation["source"] == "每周至少保留半天"
    pending = call(hub, "turn", before, text=CHANGE)
    picked = selection(pending)
    assert picked["prior_source_revision"] == original["revision"] and picked["prior_obligation_id"] == obligation["id"]
    assert review(pending)["authority"] == "NONE" and pending["analysis"] is None
    assert not any(item["field"] == "goal" for item in pending["claims"])
    with pytest.raises(PermissionError):
        call(hub, OP, pending, **picked)
    with pytest.raises(ValueError, match="来源"):
        call(hub, OP, pending, **{**picked, "prior_source_revision": pending["revision"]}, confirmed=True)
    with pytest.raises(ValueError, match="会话已更新"):
        call(hub, OP, before, **picked, confirmed=True)

    result = call(hub, OP, pending, **picked, confirmed=True)
    assert result["analysis"] is None and not result["semantic"]["blocking_obligations"]
    assert result["semantic"]["turns"][0]["obligations"] == original["semantic"]["turns"][0]["obligations"]
    [preference] = [item for item in result["claims"] if item["field"] == HALF_DAY_GOAL_FIELD]
    assert (preference["value"], preference["unit"], preference["status"]) == ("半天", "", "USER_CONFIRMED")
    checked = call(hub, "confirm", result, accept_context=True)
    assert {item["label"]: item["status"] for item in checked["analysis"]["feasibility"]} == {
        "方案甲": "ACCEPT", "方案乙": "REJECT",
    }
    assert [(item["field"], item["value"]) for item in checked["claims"] if item["field"] == "cost_max"] == [("cost_max", "500")]
    restated = call(hub, "turn", checked, text="每周至少保留半天。")
    assert restated["analysis"] is None and restated["semantic"]["blocking_obligations"]
    newer = call(hub, "turn", restated, text=CHANGE)
    assert selection(newer)["prior_source_revision"] == restated["revision"]


@pytest.mark.parametrize("prior, text", [
    ("每周至少保留半天。", f"同事说：{CHANGE}"),
    ("每周至少保留半天。", f"如果有空，{CHANGE}"),
    ("每周至少保留半天。", CHANGE.rstrip("。") + "吗？"),
    ("每周至少保留半天。", CHANGE + "这是朋友的建议。"),
    ("", CHANGE),
    ("", CHANGE.replace("，", "， ")),
    ("", CHANGE.replace("，", "；")),
    ("", CHANGE.replace("不作为", "不再作为")),
    ("如果家人有空，每周至少保留半天。", CHANGE),
    ("每周至少保留半天。每周至少留出半天。", CHANGE),
    ("只在周末执行，每周至少保留半天。", CHANGE),
    ("每周至少保留半天，工作日不用。", CHANGE),
    ("教练要求，每周至少保留半天。", CHANGE),
    ("按同事的提议，每周至少保留半天。", CHANGE),
    ("放在方案甲里，每周至少保留半天。", CHANGE),
    ("每周至少保留半天。这个只是示例。", CHANGE),
    ("每周至少保留半天。这只是一个示例。", CHANGE),
    ("每周至少保留半天。仅周末可用。", CHANGE),
    ("每周至少保留半天。这项只给方案甲使用。", CHANGE),
    ("每周至少保留半天。前提是家人周末有空。", CHANGE),
    ("主管的建议如下。每周至少保留半天。", CHANGE),
    ("每周至少保留半天。方案甲：每周至少留出半天。", CHANGE),
])
def test_softening_preserves_unresolved_or_qualified_sources(prior, text):
    hub = ConversationHub()
    initial = call(hub, "start", question=prior or "我这次的目标是节省费用。")
    result = call(hub, "turn", initial, text=text)
    assert "obligation_softening_review" not in result["semantic"]["turns"][-1]
    assert [item["value"] for item in result["claims"] if item["field"] == "goal"] == ([] if prior else ["节省费用"])


def test_only_a_related_following_qualifier_disables_the_source():
    hub = ConversationHub()
    initial = call(hub, "start", question="每周至少保留半天。我想问一下方案甲的预算是多少？")
    pending = call(hub, "turn", initial, text=CHANGE)
    assert review(pending)["prior"]["source"] == "每周至少保留半天"
    qualified = call(hub, "turn", pending, text="这个要求只在周末执行。")
    pending = call(hub, "turn", qualified, text=CHANGE)
    assert "obligation_softening_review" not in pending["semantic"]["turns"][-1]


@pytest.mark.parametrize("ambiguous", ["方案甲：每周至少留出半天。", "如果还有余地，周末保留半天。", "每周至少留出半天。"])
def test_does_not_fall_back_to_the_older_half_day_when_a_later_one_is_ambiguous(ambiguous):
    hub = ConversationHub()
    initial = call(hub, "start", question="每周至少保留半天。")
    other = call(hub, "turn", initial, text=ambiguous)
    pending = call(hub, "turn", other, text=CHANGE)
    assert "obligation_softening_review" not in pending["semantic"]["turns"][-1]
    assert any(item["source"] == "每周至少保留半天" for item in pending["semantic"]["blocking_obligations"])


@pytest.mark.parametrize("subject", ["", "每周保留半天："])
def test_repeated_softening_reuses_the_goal_and_preserves_an_independent_preference(subject):
    hub = ConversationHub()
    preference_turn = call(hub, "start", question=subject + "我更在意节省费用。")
    assert [item["subject"] for item in preference_turn["claims"] if item["field"] == "preference"] == [subject.rstrip("：")]
    initial = call(hub, "turn", preference_turn, text=QUESTION)
    confirmed = call(hub, "confirm", initial, claim_ids=[item["id"] for item in initial["claims"]])
    pending = call(hub, "turn", confirmed, text=CHANGE)
    accepted = call(hub, OP, pending, **selection(pending), confirmed=True)

    def preferences(view):
        return {item["value"]: (item["id"], item["status"]) for item in view["claims"]
                if item["field"] in {"preference", HALF_DAY_GOAL_FIELD}}

    first = preferences(accepted)
    assert {value: status for value, (_, status) in first.items()} == {"半天": "USER_CONFIRMED", "节省费用": "USER_CONFIRMED"}
    restated = call(hub, "turn", accepted, text="每周至少保留半天。")
    pending = call(hub, "turn", restated, text=CHANGE)
    again = call(hub, OP, pending, **selection(pending), confirmed=True)
    assert preferences(again) == first and not again["semantic"]["blocking_obligations"]


@pytest.mark.parametrize("free_slots", [0, 1])
def test_softening_preview_only_appears_when_it_can_be_confirmed(monkeypatch, free_slots):
    hub = ConversationHub()
    initial = call(hub, "start", question=QUESTION)
    limit = len(initial["claims"]) + free_slots
    monkeypatch.setattr(decision_conversation, "MAX_CLAIMS", limit)
    monkeypatch.setattr(decision_evidence, "MAX_CLAIMS", limit)
    pending = call(hub, "turn", initial, text=CHANGE)
    assert pending["claims"] == initial["claims"]
    if free_slots:
        accepted = call(hub, OP, pending, **selection(pending), confirmed=True)
        assert len(accepted["claims"]) == limit
        restated = call(hub, "turn", accepted, text="每周至少保留半天。")
        pending = call(hub, "turn", restated, text=CHANGE)
        again = call(hub, OP, pending, **selection(pending), confirmed=True)
        assert len(again["claims"]) == limit
        assert [item["source"] for item in again["semantic"]["blocking_obligations"]] == ["预算最多500元"]
    else:
        assert "obligation_softening_review" not in pending["semantic"]["turns"][-1]
