from datetime import UTC, datetime
from copy import deepcopy
from hashlib import sha256
import hmac
import json
import sqlite3

import pytest

from psychohistory.decision_conversation import ConversationHub
from psychohistory.decision_conversation_api import invoke
from psychohistory.decision_evidence import ClaimInput
from psychohistory.decision_records import DecisionRecords


OPTIONS = ("我想在「方案甲」和「方案乙」之间选一个。"
           "方案甲费用200元。方案乙费用225元。预算不能超过250元。")
ACCURACY = OPTIONS + "方案甲准确率为92%。方案乙准确率为88%。准确率必须不低于九成。"
SCOPE = "准确率的要求仅用于正式交付，试验阶段不套用这个底线。"


def request(hub, operation, view=None, **body):
    if view:
        body.update({key: view[key] for key in ("session_id", "session_instance", "revision")})
    return invoke(hub, operation, body, release=True)


def gate(view):
    return [item["status"] for item in view["analysis"]["feasibility"]]


def checked_hub(hub, question):
    view = request(hub, "start", question=question)
    return request(hub, "confirm", view, accept_context=True, claim_ids=[item["id"] for item in view["claims"]],
                   option_ids=[item["id"] for item in view["options"]])


def confirm_scope(hub, view):
    [candidate] = view["semantic"]["turns"][-1]["scope_narrowing_candidates"]
    return request(hub, "confirm_scope_narrowing", view, candidate_id=candidate["id"],
                   prior_claim_id=candidate["prior_claim_id"], confirmed=True)


def choose_phase(hub, view, claim, phase):
    return request(hub, "confirm_scope_phase", view, scope_claim_id=claim["id"], phase=phase, confirmed=True)


def test_confirmed_threshold_stays_bound_to_the_exact_phase_and_revision(tmp_path):
    records = DecisionRecords(tmp_path)
    hub = ConversationHub(records=records, clock=lambda: datetime(2026, 12, 2, tzinfo=UTC))
    base = checked_hub(hub, ACCURACY)
    assert gate(base) == ["ACCEPT", "REJECT"]
    original = next(item for item in base["claims"] if item["field"] == "accuracy_min")
    pending = request(hub, "turn", base, text=SCOPE)
    assert pending["analysis"] is None
    [draft] = [item for item in pending["claims"] if item["kind"] == "scope_narrowing"]
    assert draft["prior_ids"] == [original["id"]]
    with pytest.raises(ValueError):
        request(hub, "confirm", pending, claim_ids=[draft["id"]])
    view = confirm_scope(hub, pending)
    scope = next(item for item in view["claims"] if item["id"] == draft["id"])
    assert scope["status"] == "USER_CONFIRMED" and scope["scope_confirmation_available"]
    assert scope["metadata"]["source_proof"]["anchor"]["source"] == SCOPE
    with pytest.raises(ValueError):
        choose_phase(hub, view, scope, "未声明的阶段")
    view = request(hub, "confirm", view, accept_context=True)
    assert view["analysis"] is None
    included = choose_phase(hub, view, scope, "正式交付")
    assert gate(included) == ["ACCEPT", "REJECT"]
    excluded = choose_phase(hub, included, scope, "试验阶段")
    assert gate(excluded) == ["ACCEPT", "ACCEPT"]
    assert [row["threshold"] for row in excluded["state"]["constraints"]] == ["250"]

    draft = request(hub, "turn", excluded, text="准确率下限改为95%。")
    [change] = [item for item in draft["claims"] if item["kind"] == "revision"]
    revised = request(hub, "confirm", draft, accept_context=True,
                      corrections=[{"claim_id": change["id"], "supersedes": original["id"]}])
    assert revised["analysis"] is None
    with pytest.raises(ValueError):
        choose_phase(hub, revised, scope, "正式交付")
    rebound = request(hub, "rebind_scope_narrowing", revised, scope_claim_id=scope["id"], replacement_claim_id=change["id"],
                      confirmed=True)
    assert rebound["analysis"] is None
    [new_scope] = [item for item in rebound["claims"] if item["kind"] == "scope_narrowing"
                   and item["status"] == "USER_CONFIRMED"]
    included = choose_phase(hub, rebound, new_scope, "正式交付")
    assert gate(included) == ["REJECT", "REJECT"]
    epoch = records.grant()["epoch"]
    saved = request(hub, "save", included, epoch=epoch, save_confirmed=True)
    [snapshot] = DecisionRecords(tmp_path).get(epoch, saved["decision_id"])["snapshots"]
    assert snapshot["phase_audit"]["scope_phase"] == {"scope_claim_id": new_scope["id"], "phase": "正式交付"}
    history = snapshot["analysis"]["conversation"]["evidence_history"]
    archived_scope = next(item for item in history if item["id"] == new_scope["id"])
    assert archived_scope["metadata"]["source_proof"] == scope["metadata"]["source_proof"]
    [provenance] = snapshot["phase_provenance"]["bounds"]
    assert provenance["qualifier"] == archived_scope["metadata"]["source_proof"]
    assert snapshot["phase_provenance"]["selection_source"] == provenance["qualifier"]
    assert provenance["qualifier_basis_claim_id"] == original["id"]
    assert provenance["bound_claim_id"] == change["id"] and provenance["applied"]
    assert provenance["authority"] == "NONE"
    assert [(row["claim_id"], row["operator"], row["value"]) for row in provenance["thresholds"]] == [
        (original["id"], ">=", "0.9"), (change["id"], ">=", "0.95"),
    ]
    backup = records.export(epoch)
    assert backup["backup_version"] == "1.12.0"
    assert json.loads(backup["payload"])["coverage"]["phase_provenance"] is True
    database = tmp_path / "records.sqlite3"
    database.rename(tmp_path / "before-phase-restore.sqlite3")
    resumed = DecisionRecords(tmp_path)
    assert resumed.restore(epoch, backup)["eligible"] and not database.exists()
    assert resumed.restore(epoch, backup, confirm=True)["decision_count"] == 1
    [restored] = resumed.get(epoch, saved["decision_id"])["snapshots"]
    assert restored["analysis"] is None and restored["phase_audit"] == snapshot["phase_audit"]
    assert restored["phase_provenance"] == snapshot["phase_provenance"]


def test_qualified_included_phase_is_an_obligation_while_excluded_phase_is_separate():
    hub = ConversationHub()
    started = request(hub, "start", question=ACCURACY)
    view = request(hub, "turn", started, text=SCOPE)
    turn = view["semantic"]["turns"][-1]
    [inclusion] = [item for item in turn["obligations"] if item["field"] == "scope_narrowing:accuracy_min"]
    assert inclusion["source"] == "准确率的要求仅用于正式交付" and inclusion["condition"] == "正式交付"
    assert inclusion["hard"] and inclusion["status"] == "UNKNOWN" and view["analysis"] is None


def test_a_strict_duration_bound_keeps_its_operator_when_the_stage_applies():
    question = OPTIONS + "方案甲步行时长十分钟。方案乙步行时长十四分钟。步行时长必须少于十四分钟。"
    hub = ConversationHub()
    base = checked_hub(hub, question)
    assert gate(base) == ["ACCEPT", "REJECT"]
    update = "步行上限仅用于正式验收，预演阶段不套用这个底线。"
    staged = request(hub, "turn", base, text=update)
    verified = confirm_scope(hub, staged)
    [scope] = [item for item in verified["claims"] if item["kind"] == "scope_narrowing"]
    context = request(hub, "confirm", verified, accept_context=True)
    excluded = choose_phase(hub, context, scope, "预演阶段")
    assert gate(excluded) == ["ACCEPT", "ACCEPT"]
    included = choose_phase(hub, excluded, scope, "正式验收")
    assert gate(included) == ["ACCEPT", "REJECT"]
    [walk] = [item for item in included["state"]["constraints"] if item["unit"] == "分钟"]
    assert (walk["operator"], walk["threshold"]) == ("<", "14")


def test_signed_phase_qualification_keeps_a_strict_antecedent_when_temporarily_excluded(tmp_path):
    question = OPTIONS + "方案甲步行时长十分钟。方案乙步行时长十四分钟。步行时长必须少于十四分钟。"
    update = "步行上限仅用于正式验收，预演阶段不套用这个底线。"
    replacement = "步行上限改为十二分钟"
    records = DecisionRecords(tmp_path)
    hub = ConversationHub(records=records)
    original = checked_hub(hub, question)
    [old] = [row for row in original["claims"] if row["field"] == "duration_walk_max"]
    pending = request(hub, "turn", original, text=replacement + "。")
    [new] = [row for row in pending["claims"] if row["kind"] == "revision"]
    revised = request(hub, "confirm", pending, accept_context=True,
                      corrections=[{"claim_id": new["id"], "supersedes": old["id"]}])
    confirmed = confirm_scope(hub, request(hub, "turn", revised, text=update))
    [scope] = [row for row in confirmed["claims"] if row["kind"] == "scope_narrowing"]
    selected = choose_phase(hub, request(hub, "confirm", confirmed, accept_context=True), scope, "预演阶段")
    assert gate(selected) == ["ACCEPT", "ACCEPT"]
    epoch = records.grant()["epoch"]
    saved = request(hub, "save", selected, epoch=epoch, save_confirmed=True)
    [audit] = saved["phase_provenance"]["bounds"]
    assert audit["applied"] is False and audit["authority"] == "NONE"
    assert audit["qualifier"]["anchor"]["source"] == update
    assert audit["qualifier_basis_claim_id"] == new["id"]
    [first, current] = audit["thresholds"]
    assert (first["claim_id"], current["supersedes"], current["claim_id"]) == (old["id"], old["id"], new["id"])
    assert first["operator"] == current["operator"] == "<"
    assert current["value"] == "12" and current["source"]["anchor"]["source"] == replacement
    assert all(row["id"] != "talk-duration_walk_max" for row in saved["state"]["constraints"])

    backup = records.export(epoch)
    database = tmp_path / "records.sqlite3"
    database.unlink()
    with sqlite3.connect(tmp_path / "consent.sqlite3") as db:
        key = db.execute("SELECT signing_key FROM consent").fetchone()[0]
    for name, value, reason in (("operator", "<=", "comparison"), ("value", "13", "source"),
                                ("phase", "准备阶段", "named phases")):
        data = json.loads(backup["payload"])
        snapshot = data["decisions"][0]["snapshots"][0]
        if name == "phase":
            snapshot["phase_audit"]["scope_phase"][name] = value
        else:
            snapshot["phase_provenance"]["bounds"][0]["thresholds"][-1][name] = value
        payload = json.dumps(data, ensure_ascii=False)
        forged = {**backup, "payload": payload, "signature": hmac.new(key, payload.encode(), sha256).hexdigest()}
        preview = records.restore(epoch, forged)
        assert not preview["eligible"] and reason in preview["reason"] and not database.exists()

    for _ in range(2):
        assert records.restore(epoch, backup)["eligible"] and not database.exists()
        assert records.restore(epoch, backup, confirm=True)["decision_count"] == 1
        assert records.restore(epoch, backup, confirm=True)["decision_count"] == 0
        [restored] = records.get(epoch, saved["decision_id"])["snapshots"]
        assert restored["analysis_status"] == "RECOMPUTE_REQUIRED" and restored["analysis"] is None
        assert restored["phase_provenance"] == saved["phase_provenance"]
        backup = records.export(epoch)
        database.unlink()


@pytest.mark.parametrize("selector", ["duration_walk_max", "cost_max"])
def test_shared_phase_pair_archives_each_independent_bound(tmp_path, selector):
    records = DecisionRecords(tmp_path)
    hub = ConversationHub(records=records)
    base = checked_hub(hub, ACCURACY + "方案甲步行时长十分钟。方案乙步行时长十四分钟。步行时长必须少于十四分钟。")
    accuracy = confirm_scope(hub, request(hub, "turn", base, text=SCOPE))
    walk = confirm_scope(hub, request(hub, "turn", accuracy, text=SCOPE.replace("准确率的要求", "步行上限")))
    budget_source = SCOPE.replace("准确率的要求", "预算")
    budget = confirm_scope(hub, request(hub, "turn", walk, text=budget_source))
    context = request(hub, "confirm", budget, accept_context=True)
    [scope] = [row for row in context["claims"] if row["field"] == f"scope_narrowing:{selector}"]
    chosen = choose_phase(hub, context, scope, "试验阶段")
    assert gate(chosen) == ["ACCEPT", "ACCEPT"]
    saved = request(hub, "save", chosen, epoch=records.grant()["epoch"], save_confirmed=True)
    archive = saved["phase_provenance"]
    assert archive["selection_source"]["anchor"]["source"] == scope["source"]
    assert {(row["field"], row["applied"]) for row in archive["bounds"]} == {
        ("accuracy_min", False), ("duration_walk_max", False),
    }


def test_phase_qualifier_can_start_from_an_existing_confirmed_correction():
    hub = ConversationHub()
    base = checked_hub(hub, ACCURACY)
    original = next(item for item in base["claims"] if item["field"] == "accuracy_min")
    suggested = request(hub, "turn", base, text="准确率下限改为91%。")
    [change] = [item for item in suggested["claims"] if item["kind"] == "revision"]
    valid = request(hub, "confirm", suggested, accept_context=True,
                    corrections=[{"claim_id": change["id"], "supersedes": original["id"]}])
    pending = request(hub, "turn", valid, text=SCOPE)
    [qualifier] = [item for item in pending["claims"] if item["kind"] == "scope_narrowing"]
    assert qualifier["prior_ids"] == [change["id"]]
    checked = confirm_scope(hub, pending)
    context = request(hub, "confirm", checked, accept_context=True)
    result = choose_phase(hub, context, qualifier, "正式交付")
    assert gate(result) == ["ACCEPT", "REJECT"]
    [bound] = [item for item in result["state"]["constraints"] if item["id"] == "talk-accuracy_min"]
    assert bound["threshold"] == "0.91"


@pytest.mark.parametrize("text", [
    "两个阶段都适用这项准确率要求。",
    "上一条阶段限定只是同事的示例，与我的决定无关。",
])
@pytest.mark.parametrize("activate", [False, True])
def test_later_owned_change_invalidates_the_previous_phase(text, activate):
    hub = ConversationHub()
    base = checked_hub(hub, ACCURACY)
    prior = request(hub, "turn", base, text=SCOPE)
    [draft] = [item for item in prior["claims"] if item["kind"] == "scope_narrowing"]
    [candidate] = prior["semantic"]["turns"][-1]["scope_narrowing_candidates"]
    if activate:
        prior = confirm_scope(hub, prior)
    revised = request(hub, "turn", prior, text=text)
    with pytest.raises(ValueError):
        if activate:
            choose_phase(hub, revised, draft, "试验阶段")
        else:
            request(hub, "confirm_scope_narrowing", revised, candidate_id=candidate["id"],
                    prior_claim_id=candidate["prior_claim_id"], confirmed=True)
    context = request(hub, "confirm", revised, accept_context=True)
    if activate:
        assert context["analysis"] is None
        context = request(hub, "withdraw_evidence", context, claim_ids=[draft["id"]], confirmed=True)
    assert gate(context) == ["ACCEPT", "REJECT"]
    assert any(item["id"] == "talk-accuracy_min" for item in context["state"]["constraints"])


def test_explicit_scope_withdrawal_reactivates_the_original_global_threshold():
    hub = ConversationHub()
    base = checked_hub(hub, ACCURACY)
    verified = confirm_scope(hub, request(hub, "turn", base, text=SCOPE))
    [scope] = [item for item in verified["claims"] if item["kind"] == "scope_narrowing"]
    view = request(hub, "confirm", verified, accept_context=True)
    view = choose_phase(hub, view, scope, "试验阶段")
    assert gate(view) == ["ACCEPT", "ACCEPT"]
    view = request(hub, "withdraw_evidence", view, claim_ids=[scope["id"]], confirmed=True)
    assert gate(view) == ["ACCEPT", "REJECT"] and "scope_phase" not in view


def test_later_distinct_phase_pair_replaces_one_approved_qualifier():
    hub = ConversationHub()
    base = checked_hub(hub, ACCURACY)
    previous = confirm_scope(hub, request(hub, "turn", base, text=SCOPE))
    [scope] = [item for item in previous["claims"] if item["kind"] == "scope_narrowing"]
    raw = "准确率仅用于正式上线，内部试运行不套用这个底线。"
    pending = request(hub, "turn", previous, text=raw)
    with pytest.raises(ValueError):
        choose_phase(hub, pending, scope, "试验阶段")
    updated = confirm_scope(hub, pending)
    old, current = [item for item in updated["claims"] if item["kind"] == "scope_narrowing"]
    assert (old["status"], current["status"], current["supersedes"]) == ("SUPERSEDED", "USER_CONFIRMED", old["id"])
    confirmed = request(hub, "confirm", updated, accept_context=True)
    assert gate(choose_phase(hub, confirmed, current, "正式上线")) == ["ACCEPT", "REJECT"]


@pytest.mark.parametrize("global_scope", [False, True])
def test_later_scope_review_must_restore_only_the_scope_the_user_retains(global_scope):
    hub = ConversationHub()
    base = checked_hub(hub, ACCURACY)
    previous = confirm_scope(hub, request(hub, "turn", base, text=SCOPE))
    [old] = [item for item in previous["claims"] if item["kind"] == "scope_narrowing"]
    raw = "准确率仅用于正式上线，内部试运行不套用这个底线。"
    pending = request(hub, "turn", previous, text=raw)
    [new] = [item for item in pending["claims"] if item["kind"] == "scope_narrowing" and item["status"] == "PROVISIONAL"]
    if global_scope:
        revoked = request(hub, "turn", pending, text="两个阶段都适用这项准确率要求。")
        with pytest.raises(ValueError):
            choose_phase(hub, revoked, old, "试验阶段")
        statuses = {item["id"]: item["status"] for item in revoked["claims"]}
        assert (statuses[old["id"]], statuses[new["id"]]) == ("UNKNOWN", "DISMISSED")
        context = request(hub, "confirm", revoked, accept_context=True)
        view = request(hub, "withdraw_evidence", context, claim_ids=[old["id"]], confirmed=True)
        assert gate(view) == ["ACCEPT", "REJECT"]
    else:
        context = request(hub, "confirm", pending, accept_context=True, dismiss_claim_ids=[new["id"]])
        assert gate(choose_phase(hub, context, old, "试验阶段")) == ["ACCEPT", "ACCEPT"]


def test_stage_proof_rejects_swapping_the_two_raw_phase_roles():
    hub = ConversationHub()
    base = checked_hub(hub, ACCURACY)
    pending = request(hub, "turn", base, text=SCOPE)
    [draft] = [item for item in pending["claims"] if item["kind"] == "scope_narrowing"]
    forged = {key: deepcopy(draft[key]) for key in ("field", "source", "subject", "value", "unit", "metadata")}
    forged.update(kind="fact", role="scope_narrowing", value="试验阶段")
    forged["metadata"]["scope_narrowing"]["excluded"] = "正式交付"
    with pytest.raises(ValueError):
        ClaimInput.model_validate(forged)
