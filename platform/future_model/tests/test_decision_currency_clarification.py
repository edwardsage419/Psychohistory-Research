import pytest
from pydantic import ValidationError

from psychohistory.decision_conversation import ConversationHub
from psychohistory.decision_conversation_api import create_conversation_root, invoke


KEY = "joint_currency_review"
ORIGINAL = "我和室友合租，房租加停车每月最多四千，水电另算。房租三千六，车位得问房东。"
CLARIFICATION = "房租加停车合计上限的币种是人民币。"
CONFIRM = "confirm_joint_currency"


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


def confirmation(view):
    receipt = view["semantic"]["turns"][-1][KEY]
    return {"candidate_id": receipt["currency_anchor"]["id"], "source_revision": receipt["source_revision"],
            "prior_obligation_id": receipt["prior"]["id"], "prior_source_revision": receipt["prior"]["revision"],
            "confirmed": True}


def test_explicit_confirmation_keeps_two_raw_sources_and_projects_strict_bound():
    hub = ConversationHub()
    original_text = "房租加停车每月必须低于四千。"
    initial = call(hub, "start", question=original_text)
    preview = call(hub, "turn", initial, text=CLARIFICATION)
    confirmed = call(hub, CONFIRM, preview, **confirmation(preview))

    [claim] = confirmed["claims"]
    assert (claim["field"], claim["status"], claim["operator"], claim["value"], claim["unit"]) == (
        "rent_parking_max", "USER_CONFIRMED", "<", "4000", "yuan/month",
    )
    assert not confirmed["semantic"]["blocking_obligations"]
    sources = claim["metadata"]["numeric_qualification"]
    for source, text, span_text in (
        (sources["original"], original_text, "房租加停车每月必须低于四千"),
        (sources["qualification"], CLARIFICATION, "人民币"),
    ):
        anchor = source["anchor"]
        assert anchor["source"] == text[anchor["span"]["start"]:anchor["span"]["end"]] == span_text
        assert source["raw_sha256"] == confirmed["semantic"]["turns"][source["revision"] - 1]["raw_turn"]["raw_sha256"]
    assert [sources[key]["source"] for key in ("amount", "period")] == ["四千", "每月"]
    [constraint] = confirmed["state"]["constraints"]
    assert (constraint["operator"], constraint["threshold"], constraint["unit"]) == ("<", "4000", "元/月")

    withdrawn = call(hub, "withdraw_evidence", confirmed, claim_ids=[claim["id"]], confirmed=True)
    assert not withdrawn["state"]["constraints"] and not withdrawn["semantic"]["blocking_obligations"]
    assert withdrawn["claims"][0]["status"] == "WITHDRAWN"
    assert withdrawn["claims"][0]["metadata"]["numeric_qualification"] == sources


def test_explicit_confirmation_rejects_wrong_sources_and_stale_sessions():
    hub = ConversationHub()
    initial = call(hub, "start", question=ORIGINAL)
    preview = call(hub, "turn", initial, text=CLARIFICATION)
    request = confirmation(preview)
    for field, bad in (
        ("confirmed", False), ("candidate_id", "0" * 24), ("prior_obligation_id", "1" * 24),
        ("source_revision", 4), ("prior_source_revision", 4),
    ):
        with pytest.raises((ValueError, PermissionError)):
            call(hub, CONFIRM, preview, **{**request, field: bad})
    with pytest.raises(ValidationError):
        call(hub, CONFIRM, preview, **{**request, "confirmed": "true"})

    other = call(hub, "start", question=ORIGINAL)
    with pytest.raises(KeyError):
        call(hub, CONFIRM, {**preview, "session_instance": other["session_instance"]}, **request)
    updated = call(hub, "turn", preview, text="房租加停车每月最多五千元。")
    with pytest.raises(ValueError):
        call(hub, CONFIRM, preview, **request)
    with pytest.raises(ValueError):
        call(hub, CONFIRM, updated, **request)
    assert not any(item["status"] == "USER_CONFIRMED" for item in updated["claims"])


def test_qualified_cap_recomputes_confirmed_comparison_and_preserves_saved_provenance(tmp_path):
    hub = create_conversation_root(tmp_path)
    initial = call(hub, "start", question=(
        "我该选「方案甲」，还是「方案乙」？房租加停车每月必须低于四千。"
        "方案甲：每月房租3600元，停车费每月400元。方案乙：每月房租3600元，停车费每月300元。"
        "方案甲每周到岗1天。方案乙每周到岗2天。"
    ))
    contextual = call(hub, "confirm", initial, claim_ids=[claim["id"] for claim in initial["claims"]],
                      option_ids=[option["id"] for option in initial["options"]], accept_context=True)
    preview = call(hub, "turn", contextual, text=CLARIFICATION)
    assert contextual["analysis"] is None and preview["analysis"] is None
    confirmed = call(hub, CONFIRM, preview, **confirmation(preview))
    assert confirmed["state"]["confirmed"]
    assert [item["status"] for item in confirmed["analysis"]["feasibility"]] == ["REJECT", "ACCEPT"]
    assert [option["measurements"]["talk-rent_parking_max"]["lower"] for option in confirmed["state"]["options"]] == [
        "4000", "3900",
    ]

    original = confirmed["claims"][-1]
    draft = call(hub, "turn", confirmed, text="改成房租加停车每月少于3800元。")
    assert draft["analysis"] is None
    correction = draft["claims"][-1]
    revised = call(hub, "confirm", draft, accept_context=True,
                   corrections=[{"claim_id": correction["id"], "supersedes": original["id"]}])
    assert [item["status"] for item in revised["analysis"]["feasibility"]] == ["REJECT", "REJECT"]
    assert not revised["semantic"]["blocking_obligations"]

    epoch = hub.records.grant()["epoch"]
    saved = call(hub, "save", revised, epoch=epoch, save_confirmed=True)
    reopened = create_conversation_root(tmp_path)
    [snapshot] = reopened.records.get(epoch, saved["decision_id"])["snapshots"]
    history = snapshot["analysis"]["conversation"]["evidence_history"]
    old, new = (next(item for item in history if item["id"] == claim["id"]) for claim in (original, correction))
    assert old["metadata"]["numeric_qualification"] == original["metadata"]["numeric_qualification"]
    assert old["status"] == "SUPERSEDED" and new["supersedes"] == old["id"]

    backup = reopened.records.export(epoch)
    database = reopened.records.root / "records.sqlite3"
    database.rename(tmp_path / "original.sqlite3")
    recovery = create_conversation_root(tmp_path)
    assert recovery.records.restore(epoch, backup, confirm=True)["decision_count"] == 1
    [restored] = recovery.records.get(epoch, saved["decision_id"])["snapshots"]
    assert restored["analysis"] is None
    [audit] = restored["numeric_qualifications"]
    assert audit["claim"]["metadata"]["numeric_qualification"] == original["metadata"]["numeric_qualification"]
    assert audit["status"] == "SUPERSEDED"


@pytest.mark.parametrize("original, clarification", [
    (ORIGINAL, "是人民币。"), (ORIGINAL, "房租的币种是人民币。"),
    (ORIGINAL, CLARIFICATION.replace("人民币", "美元")), (ORIGINAL, "同事说，" + CLARIFICATION),
    (ORIGINAL + "房租加停车每月最多五千。", CLARIFICATION),
    ("房租加停车每月最多四千。这个条件只用于冬季。", CLARIFICATION),
    ("房租加停车每月最多四千。这个只是一个设想。", CLARIFICATION),
    ("房东的意思是。房租加停车每月最多四千。", CLARIFICATION),
    ("房租加停车每月最多四千。我已经撤回这项上限。", CLARIFICATION),
    ("房租加停车最多四千。", CLARIFICATION), ("房租加停车每年最多四千。", CLARIFICATION),
    ("房租加停车每月最多四千。这上限只是个示例。", CLARIFICATION),
    ("房租加停车每月最多四千？", CLARIFICATION), ("房东说。房租加停车每月最多四千。", CLARIFICATION),
    ("房租加停车每月最多四千 ？", CLARIFICATION), ("房租加停车每月最多四千\t?", CLARIFICATION),
    ("房租加停车每月最多四千，还是五千 ？", CLARIFICATION),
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


def test_repeated_raw_cap_after_withdrawal_binds_only_new_occurrence():
    hub = ConversationHub()
    text = "房租加停车每月最多四千。"
    initial = call(hub, "start", question=text)
    first = call(hub, "turn", initial, text=CLARIFICATION)
    confirmed = call(hub, CONFIRM, first, **confirmation(first))
    old = confirmed["claims"][0]
    withdrawn = call(hub, "withdraw_evidence", confirmed, claim_ids=[old["id"]], confirmed=True)
    repeated = call(hub, "turn", withdrawn, text=text)
    later = call(hub, "turn", repeated, text=CLARIFICATION)
    assert later["semantic"]["turns"][-1][KEY]["prior"]["revision"] == repeated["revision"]
    resolved = call(hub, CONFIRM, later, **confirmation(later))
    assert [claim["status"] for claim in resolved["claims"]] == ["WITHDRAWN", "USER_CONFIRMED"]
    assert not resolved["semantic"]["blocking_obligations"]


def test_another_confirmed_cap_needs_a_replacement_instead_of_currency_confirmation():
    hub = ConversationHub()
    proposed = call(hub, "start", question="房租加停车每月最多五千元。")
    confirmed = call(hub, "confirm", proposed, claim_ids=[proposed["claims"][0]["id"]])
    incomplete = call(hub, "turn", confirmed, text="房租加停车每月最多四千。")
    result = call(hub, "turn", incomplete, text=CLARIFICATION)
    assert KEY not in result["semantic"]["turns"][-1]
    assert [item["value"] for item in result["claims"] if item["status"] == "USER_CONFIRMED"] == ["5000"]
