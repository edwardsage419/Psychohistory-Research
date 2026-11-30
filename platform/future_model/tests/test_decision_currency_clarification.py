import pytest

from psychohistory.decision_conversation import ConversationHub
from psychohistory.decision_conversation_api import invoke


KEY = "joint_currency_review"
ORIGINAL = "我和室友合租，房租加停车每月最多四千，水电另算。房租三千六，车位得问房东。"
CLARIFICATION = "房租加停车合计上限的币种是人民币。"


def call(hub, operation, view=None, **body):
    if view:
        body.update({key: view[key] for key in ("session_id", "session_instance", "revision")})
    return invoke(hub, operation, body, release=True)


def test_currency_only_uses_old_cap_and_new_currency_without_a_draft():
    hub = ConversationHub()
    initial = call(hub, "start", question=ORIGINAL)
    assert all(isinstance(item, str) for item in initial["summary"]["unknowns"])
    assert initial["semantic"]["blocking_obligations"][0]["repair"]["value"] == "4000"
    previewed = call(hub, "turn", initial, text=CLARIFICATION)
    receipt = previewed["semantic"]["turns"][-1][KEY]
    assert receipt["prior"]["anchor"]["source"] == "房租加停车每月最多四千"
    assert receipt["prior"]["value_anchor"]["source"] == "四千"
    assert receipt["prior"]["period_anchor"]["source"] == "每月"
    assert receipt["prior"]["revision"] == initial["revision"] and receipt["source_revision"] == previewed["revision"]
    assert (receipt["prior"]["value"], receipt["prior"]["operator"], receipt["unit"]) == ("4000", "<=", "CNY/month")
    assert receipt["currency_anchor"]["source"] == "人民币" and receipt["authority"] == "NONE"
    assert previewed["claims"] == initial["claims"] and previewed["analysis"] is None
    assert previewed["semantic"]["blocking_obligations"] == initial["semantic"]["blocking_obligations"]
    acknowledged = call(hub, "turn", previewed, text="对。")
    assert acknowledged["claims"] == initial["claims"] and acknowledged["analysis"] is None


def test_exact_complete_restatement_still_resolves_the_earlier_currency():
    hub = ConversationHub()
    initial = call(hub, "start", question=ORIGINAL)
    previewed = call(hub, "turn", initial, text=CLARIFICATION)
    restated = call(hub, "turn", previewed, text="房租加停车每月最多四千元。")
    [claim] = [item for item in restated["claims"] if item["field"] == "rent_parking_max"]
    confirmed = call(hub, "confirm", restated, claim_ids=[claim["id"]])
    assert not confirmed["semantic"]["blocking_obligations"]
    assert [(item["value"], item["unit"]) for item in confirmed["claims"]] == [("4000", "yuan/month")]


@pytest.mark.parametrize("original, clarification", [
    (ORIGINAL, "是人民币。"), (ORIGINAL, "房租的币种是人民币。"),
    (ORIGINAL, CLARIFICATION.replace("人民币", "美元")), (ORIGINAL, "同事说，" + CLARIFICATION),
    (ORIGINAL + "房租加停车每月最多五千。", CLARIFICATION),
    ("房租加停车最多四千。", CLARIFICATION), ("房租加停车每年最多四千。", CLARIFICATION),
    ("房租加停车每月最多四千。这上限只是个示例。", CLARIFICATION),
    ("房租加停车每月最多四千？", CLARIFICATION), ("房东说。房租加停车每月最多四千。", CLARIFICATION),
    ("如果继续租的话。房租加停车每月最多四千。", CLARIFICATION), ("房租加停车每月最多四千，室友说的。", CLARIFICATION),
    ("房东有个建议。房租加停车每月最多四千。", CLARIFICATION), ("房租加停车每月最多四千，这是我同事提的。", CLARIFICATION),
])
def test_does_not_guess_joint_currency_without_unique_explicit_scope(original, clarification):
    hub = ConversationHub()
    initial = call(hub, "start", question=original)
    assert KEY not in call(hub, "turn", initial, text=clarification)["semantic"]["turns"][-1]


@pytest.mark.parametrize("change", ["房租加停车每月最多五千元。", "房租加停车总上限改为每月五千元。",
                                    "房租加停车合计每月上限是五千。", "房租加停车每月的上限不要了。",
                                    "以前那个上限撤了。", "我撤销先前的四千上限。"])
def test_currency_followup_does_not_bind_behind_a_new_joint_scope(change):
    hub = ConversationHub()
    initial = call(hub, "start", question=ORIGINAL)
    revised = call(hub, "turn", initial, text=change)
    assert KEY not in call(hub, "turn", revised, text=CLARIFICATION)["semantic"]["turns"][-1]


@pytest.mark.parametrize("same_turn, later_cap", [
    (True, "房租加停车每月最多五千元。"), (False, "房租和车位每月最多五千元。"),
    (False, "租金加车位费每月最多五千元。"), (False, "停车费加房租每月最多五千元。"),
])
def test_new_confirmed_joint_scope_holds_old_currency_offer(same_turn, later_cap):
    hub = ConversationHub()
    initial = call(hub, "start", question=ORIGINAL + later_cap if same_turn else ORIGINAL)
    proposed = initial if same_turn else call(hub, "turn", initial, text=later_cap)
    [claim] = [item for item in proposed["claims"] if item["field"] == "rent_parking_max"]
    confirmed = call(hub, "confirm", proposed, claim_ids=[claim["id"]])
    assert confirmed["claims"][0]["status"] == "USER_CONFIRMED"
    latest = call(hub, "turn", confirmed, text=CLARIFICATION)
    assert KEY not in latest["semantic"]["turns"][-1]
