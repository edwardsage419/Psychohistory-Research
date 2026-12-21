from datetime import UTC, datetime, timedelta

import pytest

from fastapi.testclient import TestClient

from psychohistory.api import create_app
from psychohistory.decision_conversation import ConversationHub
from psychohistory.decision_feedback import FeedbackFreezeInput, FeedbackLab, FeedbackObservation
from psychohistory.decision_records import DecisionRecords
from psychohistory.decision_scenarios import BASIS_FIELD


HEADERS = {"Authorization": "Bearer local-ledger-test"}
PREFIX = "/api/v9/decisions/"
QUESTION = "我该选「方案甲」，还是「方案乙」？方案甲每周到岗1天，方案乙每周到岗4天。我每周最多到岗2天。"


def post(client, action, view=None, **data):
    if view is not None:
        data.update({key: view[key] for key in ("session_id", "session_instance", "revision")})
    return client.post(PREFIX + action, headers=HEADERS, json=data)


def confirm(client, view):
    response = post(client, "confirm", view,
                    claim_ids=[row["id"] for row in view["claims"] if row["status"] == "PROVISIONAL"],
                    option_ids=[row["id"] for row in view["options"]], accept_context=True)
    assert response.status_code == 200, response.text
    return response.json()


def test_withdrawal_recomputes_native_gate_and_reassertion_needs_confirmation(tmp_path):
    with TestClient(create_app(tmp_path, tmp_path, token="local-ledger-test")) as client:
        starting = post(client, "start", question=QUESTION).json()
        initial = confirm(client, starting)
        assert {item["label"]: item["status"] for item in initial["analysis"]["feasibility"]} == {
            "方案甲": "ACCEPT", "方案乙": "REJECT",
        }
        limit = next(claim for claim in initial["claims"] if claim["field"] == "onsite_max")
        initial = confirm(client, post(client, "turn", initial, text=limit["source"] + "。").json())
        denied = post(client, "withdraw_evidence", initial, claim_ids=[limit["id"]], confirmed=False)
        assert denied.status_code == 403
        response = post(client, "withdraw_evidence", initial, claim_ids=[limit["id"]], confirmed=True)
        assert response.status_code == 200, response.text
        withdrawn = response.json()
        assert next(row for row in withdrawn["claims"] if row["id"] == limit["id"])["status"] == "WITHDRAWN"
        assert {item["status"] for item in withdrawn["analysis"]["feasibility"]} == {"ACCEPT"}
        assert withdrawn["result"]["receipt_sha256"] != initial["result"]["receipt_sha256"]
        assert post(client, "analyze", initial).status_code == 422
        repeated = post(client, "turn", withdrawn, text=limit["source"] + "。").json()
        assert repeated["analysis"] is None
        assert repeated["semantic"]["blocking_obligations"]
        reconfirmed = confirm(client, repeated)
        assert {item["label"]: item["status"] for item in reconfirmed["analysis"]["feasibility"]} == {
            "方案甲": "ACCEPT", "方案乙": "REJECT",
        }


def test_frozen_income_gate_and_later_audit_follow_qualified_current_observations():
    now = [datetime(2026, 11, 29, tzinfo=UTC)]
    acceptance = now[0] + timedelta(days=1)
    later = now[0] + timedelta(days=2)
    lab = FeedbackLab(clock=lambda: now[0])
    cases = [{"id": key, "current": "10", "baseline": "10", "not_before": timestamp}
             for key, timestamp in (("a1", acceptance), ("a2", acceptance), ("b1", later), ("b2", later))]
    plan = FeedbackFreezeInput.model_validate({
        "confirmed": True, "dataset_kind": "SYNTHETIC", "candidate_version": "c1",
        "current_version": "r1", "baseline_version": "b1", "scope": "income", "unit": "CNY",
        "adjustment": "-2", "development_ids": ["development"], "loss_direction": "INCOME",
        "require_qualification": True, "cases": cases[:2], "audit_cases": cases[2:],
    })
    token = lab.freeze(plan)["token"]

    def observe(case_id, occurrence, amount, *, revision=1, permission=True):
        return lab.observe(token, FeedbackObservation.model_validate({
            "case_id": case_id, "kind": "OBSERVED", "observed_at": occurrence, "revision": revision,
            "lower": amount, "upper": amount, "selected": True, "research_authorized": permission,
            "scope": "income", "unit": "CNY",
        }))

    now[0] = acceptance
    observe("a1", acceptance, "8")
    observe("a2", acceptance, "8")
    qualified = lab.evaluate(token)
    assert qualified["status"] == "FINITE_GATE_MET"
    assert qualified["overestimate_gain_vs_current"] == ["4.00", "4.00"]
    assert lab.audit(token)["status"] == "UNKNOWN_INCOMPLETE_OUTCOMES"
    now[0] = later
    observe("b1", later, "10")
    observe("b2", later, "10")
    assert lab.audit(token)["status"] == "FINITE_GATE_NOT_MET"
    observe("a1", acceptance, "8", revision=2, permission=False)
    current = lab.evaluate(token)
    assert current["status"] == "UNKNOWN_INCOMPLETE_OUTCOMES"
    assert current["missing_ids"] == ["a1"]
    assert current["receipt_sha256"] != qualified["receipt_sha256"]
    assert lab.audit(token)["status"] == "UNKNOWN_ACCEPTANCE_NOT_MET"


def test_historical_condition_keeps_exact_entities_and_calendar_after_rollover(tmp_path):
    now = [datetime(2026, 11, 29, tzinfo=UTC)]
    records = DecisionRecords(tmp_path / "records")
    hub = ConversationHub(clock=lambda: now[0], records=records)
    view = hub.start("我该选「方案甲」，还是「方案乙」？方案甲本月预算是3元。方案乙本月预算是1元。"
                     "如果前者本月预算超过2元，那么后者本月预算不得超过1元。", release=True)
    instance = view["session_instance"]
    opts = {item["label"]: item["id"] for item in view["options"]}
    confirmed = hub.confirm(view["session_id"], view["revision"],
                            [item["id"] for item in view["claims"] if item["status"] == "PROVISIONAL"],
                            list(opts.values()), True, session_instance=instance)
    original, = confirmed["historical_rules"]
    assert original["status"] == "PASS"
    assert [(key["option_id"], key["period"]) for key in original["keys"]] == [
        (opts["方案甲"], "2026-11"), (opts["方案乙"], "2026-11"),
    ]
    assert original["authority"] == "NONE"
    assert confirmed["analysis"] is None

    now[0] = datetime(2026, 12, 1, tzinfo=UTC)
    reordered = hub.reorder_options(view["session_id"], confirmed["revision"], list(reversed(opts.values())),
                                    confirmed=True, session_instance=instance)
    assert reordered["historical_rules"][0]["status"] == "CARRY_FORWARD_REQUIRED"
    carried = hub.carry_forward(view["session_id"], reordered["revision"], [original["claim_id"]],
                                confirmed=True, session_instance=instance)
    migrated, = carried["historical_rules"]
    assert migrated["keys"] == original["keys"]
    assert migrated["applicability"] == "HISTORICAL_ONLY"
    assert migrated["status"] == "PASS"
    assert migrated["revision"] == carried["revision"]
    assert migrated["receipt_sha256"] != original["receipt_sha256"]
    epoch = records.grant()["epoch"]
    saved = hub.save(view["session_id"], carried["revision"], epoch, save_confirmed=True, session_instance=instance)
    loaded = DecisionRecords(tmp_path / "records").get(epoch, saved["decision_id"])["snapshots"][-1]
    saved_conversation = loaded["analysis"]["conversation"]
    assert saved_conversation["historical_rules"][0]["keys"] == original["keys"]
    assert original["claim_id"] in {claim["id"] for claim in saved_conversation["evidence_history"]}

    withdrawn = hub.withdraw_evidence(view["session_id"], carried["revision"], [migrated["dependency_ids"][0]],
                                       confirmed=True, session_instance=instance)
    assert withdrawn["historical_rules"][0]["status"] == "UNKNOWN_MISSING_EVIDENCE"


def test_withdrawn_conversation_basis_cannot_reappear_from_advanced_snapshot(tmp_path):
    with TestClient(create_app(tmp_path, tmp_path, token="local-ledger-test")) as client:
        view = post(client, "start", question="我该选「方案甲」，还是「方案乙」？"
                    "情景平常：方案甲得10分，方案乙得6分。情景变动：方案甲得0分，方案乙得7分。"
                    "都比较未来30天，分差可比较，分数越高越好。").json()
        confirmed = confirm(client, view)
        assert any(method["model_id"] == "C029" and method["status"] == "EXECUTED"
                   for method in confirmed["analysis"]["methods"])
        edited = post(client, "analyze", confirmed, state=confirmed["state"], confirmed=True).json()
        basis = next(claim for claim in edited["claims"] if claim["field"] == BASIS_FIELD)
        withdrawn = post(client, "withdraw_evidence", edited, claim_ids=[basis["id"]], confirmed=True).json()
        assert withdrawn["state"]["scenarios"] == []
        assert withdrawn["state"]["scenario_basis"] is None
        assert all(method["model_id"] != "C029" or method["status"] != "EXECUTED"
                   for method in withdrawn["analysis"]["methods"])


def test_withdrawn_deadline_and_goal_cannot_reappear_from_advanced_snapshot(tmp_path):
    with TestClient(create_app(tmp_path, tmp_path, token="local-ledger-test")) as client:
        started = post(client, "start", question="我该选「方案甲」，还是「方案乙」？"
                       "我必须在月底前决定。我的目标是节省时间。").json()
        confirmed = confirm(client, started)
        assert confirmed["state"]["deadline"] == "月底前"
        assert confirmed["state"]["intent"] == "节省时间"
        edited = post(client, "analyze", confirmed, state=confirmed["state"], confirmed=True).json()
        claim_ids = [claim["id"] for claim in edited["claims"] if claim["field"] in {"deadline", "goal"}]
        withdrawn = post(client, "withdraw_evidence", edited, claim_ids=claim_ids, confirmed=True).json()
        assert withdrawn["state"]["deadline"] != "月底前"
        assert withdrawn["state"]["intent"] != "节省时间"


def cash_snapshot(day, *, events=()):
    return {"as_of": day, "cash": {"currency": "CNY", "opening_balance": "5", "opening_date": day,
                                    "covered_through": day, "source": "已核对余额", "events": list(events)},
            "reserve": "1"}


def test_actual_cash_correction_replaces_receipt_and_evidence_withdrawal_keeps_debit(tmp_path):
    with TestClient(create_app(tmp_path, tmp_path, token="local-ledger-test")) as client:
        view = confirm(client, post(client, "start", question=QUESTION).json())
        day = datetime.now(UTC).date().isoformat()
        payment = {"id": "info", "kind": "actual_expense", "amount": "2", "date": day, "source": "已付信息费"}
        forecast = {"id": "forecast", "kind": "estimated_income", "amount": "9", "date": day, "source": "预计收入"}
        snapshot = cash_snapshot(day, events=(payment, forecast))
        published = post(client, "update_resources", view, resources=snapshot, confirmed=True).json()
        assert published["resources"]["result"]["cash"]["balance"] == "3.00"
        prior = next(claim for claim in published["claims"] if claim["field"] == "onsite_max")
        withdrawn = post(client, "withdraw_evidence", published, claim_ids=[prior["id"]], confirmed=True).json()
        assert withdrawn["resources"]["result"]["cash"]["balance"] == "3.00"
        assert post(client, "update_resources", withdrawn, resources=cash_snapshot(day), confirmed=True).status_code == 422
        detached = post(client, "update_resources", withdrawn, resources=None, confirmed=True).json()
        assert detached["resources"] is None
        assert {result["status"] for result in detached["analysis"]["feasibility"]} == {"UNRESOLVED"}
        assert post(client, "update_resources", detached, resources=cash_snapshot(day), confirmed=True).status_code == 422
        resumed = post(client, "update_resources", detached, resources=snapshot, confirmed=True).json()
        assert resumed["resources"]["result"]["cash"]["balance"] == "3.00"

        receipt = {"id": "receipt", "kind": "actual_income", "amount": "1", "date": day, "source": "核对实际到账"}
        recorded = post(client, "record_cash_event", resumed, event=receipt, confirmed=True).json()
        assert recorded["resources"]["result"]["cash"]["balance"] == "4.00"
        replaced = post(client, "record_cash_event", recorded, event={**receipt, "amount": "2"},
                        corrects="receipt", confirmed=True).json()
        assert replaced["resources"]["result"]["cash"]["balance"] == "5.00"
        assert replaced["resources"]["result"]["cash"]["applied_event_ids"] == ["info", "receipt"]


def test_reused_shared_cash_is_read_only_while_current_option_inputs_can_be_confirmed(tmp_path):
    from psychohistory.decision_resources import ResourceState

    records = DecisionRecords(tmp_path / "records")
    epoch = records.grant()["epoch"]
    hub = ConversationHub(records=records)
    day = datetime.now(UTC).date().isoformat()

    def identity(view):
        return view["session_id"], view["revision"]

    def accept(view):
        return hub.confirm(*identity(view), claim_ids=[claim["id"] for claim in view["claims"]],
                           option_ids=[option["id"] for option in view["options"]], accept_context=True,
                           session_instance=view["session_instance"])

    source = accept(hub.start(QUESTION, release=True))
    source = hub.update_resources(*identity(source), resources=ResourceState.model_validate(cash_snapshot(day)),
                                  confirmed=True, session_instance=source["session_instance"])
    saved = hub.save(*identity(source), epoch, save_confirmed=True, session_instance=source["session_instance"])
    grant = records.grant_resource_reuse(epoch, saved["decision_id"], confirmed=True)
    local = accept(hub.start(QUESTION, release=True))
    paid = {"id": "paid", "kind": "actual_expense", "amount": "1", "date": day, "source": "已支付"}
    local = hub.update_resources(*identity(local), resources=ResourceState.model_validate(cash_snapshot(day, events=(paid,))),
                                 confirmed=True, session_instance=local["session_instance"])
    local = hub.update_resources(*identity(local), resources=None, confirmed=True, session_instance=local["session_instance"])
    with pytest.raises(ValueError, match="实际"):
        hub.reuse_resources(*identity(local), epoch=epoch, decision_id=saved["decision_id"],
                            reuse_epoch=grant["reuse_epoch"], session_instance=local["session_instance"])
    current = accept(hub.start(QUESTION, release=True))
    instance = current["session_instance"]
    imported = hub.reuse_resources(*identity(current), epoch=epoch, decision_id=saved["decision_id"],
                                   reuse_epoch=grant["reuse_epoch"], session_instance=instance)
    changed = ResourceState.model_validate({**imported["resources"]["state"], "reserve": "0"})
    with pytest.raises(ValueError, match="共用"):
        hub.update_resources(*identity(imported), resources=changed, confirmed=True, session_instance=instance)
    edited = ResourceState.model_validate({**imported["resources"]["state"], "options": [
        {"option_id": imported["options"][0]["id"], "future_cost": "2", "tasks": []},
    ]})
    amended = hub.update_resources(*identity(imported), resources=edited, confirmed=True, session_instance=instance)
    assert amended["resources"]["reused"] is True
    with pytest.raises(PermissionError):
        hub.save(*identity(amended), epoch, save_confirmed=True, session_instance=instance)
    records.revoke_resource_reuse(epoch, saved["decision_id"], grant["reuse_epoch"])
    with pytest.raises(PermissionError):
        hub.analyze(*identity(amended), session_instance=instance)
