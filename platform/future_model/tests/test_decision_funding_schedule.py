from copy import deepcopy
from datetime import UTC, datetime, timedelta
import json
import sqlite3

import pytest

from psychohistory.contracts import canonical
from psychohistory.decision_conversation import ConversationHub
from psychohistory.decision_conversation_api import TrackLedgerScheduleRequest, invoke
from psychohistory.decision_records import DecisionRecords, _signature
from psychohistory.decision_v05 import DecisionHubV05, DecisionStateV05


RULE = "「九榆学费」的首期款要靠「蓝桥助学」这笔补助。没到账就付不起。"
PAYMENT = "「九榆学费」的首期款"


def call(hub, operation, view=None, **fields):
    if view:
        fields.update({key: view[key] for key in ("session_id", "session_instance", "revision")})
    return invoke(hub, operation, fields, release=True)


@pytest.fixture
def scenario():
    def create(*, inclusive=True, opening_after_receipt=False, clock_shift=0, ledger_offset=0, records=None, previous=None,
               opening_balance="30", receipt_amount="60", reserve="10"):
        today = datetime.now(UTC).date() + timedelta(days=ledger_offset)
        received_on = today - timedelta(days=2)
        cutoff = "含当天" if inclusive else "不含当天"
        deadline = f"{PAYMENT}的付款截止日期为{received_on}（{cutoff}）。"
        receipt = f"我在{received_on}收到了「蓝桥助学」。"
        if previous is None:
            hub = ConversationHub(records=records, clock=lambda: datetime.now(UTC) + timedelta(days=clock_shift))
            started = call(hub, "start", question=RULE + deadline + receipt)
        else:
            hub, view = previous
            started = call(hub, "turn", view, text=RULE + deadline + receipt)
        event = {"id": "grant", "kind": "actual_income", "date": str(received_on), "amount": receipt_amount, "source": receipt}
        opening = today if opening_after_receipt else received_on - timedelta(days=1)
        resources = {"as_of": str(today), "reserve": reserve, "cash": {
            "currency": "CNY", "opening_balance": opening_balance, "opening_date": str(opening), "covered_through": str(today),
            "events": [event, {**event, "id": "estimate", "kind": "estimated_income"}],
        }}
        view = call(hub, "update_resources", started, resources=resources, confirmed=True)
        timing = view["semantic"]["funding_timing"]
        link = {key: timing[key] for key in ("candidate_id", "source_revision")}
        link.update(task_id="pickup", cash_event_id="grant", payment=PAYMENT)
        plan = {"confirmed": True, "currency": "CNY", "minor_unit_digits": 2, "committed_minor": 1000,
                "calendar_start": str(today), "horizon": 4, "required_goals": 1, "fixed_slots": [0], "tasks": [
                    {"id": "pickup", "modes": [mode("book", cost=4000, goals=0)]},
                    {"id": "submit", "predecessors": ["pickup"], "modes": [mode("submit", cost=2000, goals=1)]},
                ]}
        return hub, view, plan, link, event
    return create


def mode(identifier, *, cost, goals):
    return {"id": identifier, "release": 0, "deadline": 4, "duration": 1, "cost": cost, "goals": goals}


def evaluate(hub, view, plan, link):
    return call(hub, "ledger_joint_schedule", view, request=plan, funding_dependency=link, diagnose_budget=True)


@pytest.mark.parametrize("optimizer", ["native", "component_frontier"])
def test_confirmed_funding_gate_uses_exact_cash_and_occupancy_then_recomputes(optimizer, scenario):
    hub, view, plan, link, event = scenario()
    plan["solver"] = optimizer
    checked = evaluate(hub, view, plan, link)
    result = checked["analysis"]
    assert result["status"] == "FEASIBLE" and result["budget_minor"] == 7000
    assert result["funding_dependency"]["status"] == "DOES_NOT_APPLY"
    assert result["funding_dependency"]["ledger_receipt"]["event_id"] == "grant"
    assert result["applied_event_ids"] == ["grant"]
    assert result["witness"]["cost"] == 6000
    assert [(p["task_id"], p["start"]) for p in result["witness"]["placements"]] == [("pickup", 1), ("submit", 2)]
    insufficient = call(hub, "record_cash_event", view, confirmed=True, corrects="grant", event={**event, "amount": "40"})
    with pytest.raises(ValueError):
        evaluate(hub, view, plan, link)
    recomputed = evaluate(hub, insufficient, plan, link)
    assert recomputed["dependency_sha256"] != checked["dependency_sha256"]
    revised = recomputed["analysis"]
    assert revised["funding_dependency"]["ledger_receipt"]["event_sha256"] != result["funding_dependency"]["ledger_receipt"]["event_sha256"]
    assert (revised["status"], revised["reason"], revised["budget_adjustment_minor"], revised["witness"]) == (
        "INFEASIBLE", "INSUFFICIENT_BUDGET", 1000, None,
    )


def test_late_gate_disables_dependency_chain_but_preserves_alternative(scenario):
    hub, view, plan, link, _ = scenario(inclusive=False)
    blocked = evaluate(hub, view, plan, link)["analysis"]
    assert (blocked["status"], blocked["witness"], blocked["funding_dependency"]["status"]) == ("INFEASIBLE", None, "APPLIES")
    plan["tasks"].append({"id": "alternative", "modes": [mode("backup", cost=6500, goals=1)]})
    result = evaluate(hub, view, plan, link)["analysis"]
    assert result["status"] == "FEASIBLE"
    assert [item["task_id"] for item in result["witness"]["placements"]] == ["alternative"]


@pytest.mark.parametrize("inclusive", [True, False])
def test_shared_receipt_gates_parallel_tasks_and_counts_cash_once(scenario, inclusive):
    hub, view, plan, link, _ = scenario(inclusive=inclusive)
    plan.update(solver="component_frontier", horizon=5, required_goals=3)
    plan["tasks"][0]["modes"][0]["cost"] = 1500
    plan["tasks"].extend([
        {"id": "deposit", "modes": [mode("deposit", cost=2500, goals=0)]},
        {"id": "activate", "predecessors": ["deposit"], "modes": [
            {**mode("activate", cost=500, goals=2), "deadline": 5},
        ]},
        {"id": "alternative", "modes": [mode("backup", cost=6900, goals=3)]},
    ])
    link["additional_tasks"] = [{"task_id": "deposit", "task_label": "预付押金"}]
    result = evaluate(hub, view, plan, link)["analysis"]
    assert result["status"] == "FEASIBLE" and result["budget_minor"] == 7000
    assert result["applied_event_ids"] == ["grant"]
    assert result["funding_dependency"]["selection"] == link
    assert result["witness"]["cost"] == (6500 if inclusive else 6900)
    assert {item["task_id"] for item in result["witness"]["placements"]} == (
        {"pickup", "submit", "deposit", "activate"} if inclusive else {"alternative"}
    )
    if not inclusive:
        plan["tasks"].pop()
        plan["required_goals"] = 2
        result = evaluate(hub, view, plan, link)["analysis"]
        assert result["status"] == "INFEASIBLE" and result["witness"] is None


def test_shared_receipt_cannot_admit_duplicate_or_out_of_scope_tasks(scenario):
    hub, view, plan, link, _ = scenario()
    with pytest.raises(ValueError):
        evaluate(hub, view, plan, {**link, "additional_tasks": [{"task_id": link["task_id"]}]})
    scoped = {**link, "additional_tasks": [{"task_id": "missing"}]}
    result = evaluate(hub, view, plan, scoped)["analysis"]
    assert (result["status"], result["reason"], result["witness"]) == (
        "UNKNOWN", "PROSPECTIVE_FUNDING_TASK_REQUIRED", None,
    )
    plan["tasks"][1]["predecessors"] = []
    uncertain = {**link, "cash_event_id": "estimate", "additional_tasks": [{"task_id": "submit"}]}
    result = evaluate(hub, view, plan, uncertain)["analysis"]
    assert (result["status"], result["reason"], result["witness"]) == ("UNKNOWN", "FUNDING_DEPENDENCY_REQUIRED", None)
    with pytest.raises(ValueError):
        evaluate(hub, view, plan, {**link, "task_label": "Ａ押金", "additional_tasks": [
            {"task_id": "submit", "task_label": "A押金"},
        ]})
    with pytest.raises(ValueError):
        evaluate(hub, view, plan, {**link, "task_label": "SUBMIT", "additional_tasks": [{"task_id": "submit"}]})


def test_unknown_gate_only_prevents_witnesses_that_rely_on_it(scenario):
    hub, view, plan, link, _ = scenario()
    estimate = {**link, "cash_event_id": "estimate"}
    unknown = evaluate(hub, view, plan, estimate)["analysis"]
    assert (unknown["status"], unknown["reason"], unknown["witness"]) == ("UNKNOWN", "FUNDING_DEPENDENCY_REQUIRED", None)
    assert unknown["funding_dependency"]["reason"] == "ACTUAL_RECEIPT_REQUIRED"
    no_time = evaluate(hub, view, {**plan, "fixed_slots": [0, 1, 2]}, estimate)["analysis"]
    assert no_time["status"] == "INFEASIBLE"
    plan["tasks"].append({"id": "alternative", "modes": [mode("backup", cost=6500, goals=1)]})
    safe = evaluate(hub, view, plan, estimate)["analysis"]
    assert safe["status"] == "FEASIBLE"
    assert [item["task_id"] for item in safe["witness"]["placements"]] == ["alternative"]


def test_scope_controls_and_new_raw_evidence_require_current_selection(scenario):
    hub, view, plan, link, _ = scenario()
    wrong_label = evaluate(hub, view, plan, {**link, "payment": "青崖学费"})["analysis"]
    assert (wrong_label["status"], wrong_label["funding_dependency"]["reason"]) == ("UNKNOWN", "FUNDING_PAYMENT_SCOPE_REQUIRED")
    for invalid_plan, invalid_link in (
        (plan, {**link, "task_id": "absent"}),
        ({**plan, "task_payments": {"pickup": "paid"}}, link),
        ({**plan, "task_completed_on": {"pickup": plan["calendar_start"]}}, link),
    ):
        result = evaluate(hub, view, invalid_plan, invalid_link)["analysis"]
        assert (result["status"], result["reason"], result["witness"]) == ("UNKNOWN", "PROSPECTIVE_FUNDING_TASK_REQUIRED", None)
    unconfirmed = evaluate(hub, view, {**plan, "confirmed": False}, link)["analysis"]
    assert unconfirmed["reason"] == "SCHEDULE_SCOPE_CONFIRMATION_REQUIRED" and "funding_dependency" not in unconfirmed
    changed = call(hub, "turn", view, text="到账依据要重新核对。")
    expired = evaluate(hub, changed, plan, link)["analysis"]
    assert (expired["status"], expired["funding_dependency"]["reason"]) == ("UNKNOWN", "CURRENT_FUNDING_SOURCE_REQUIRED")


def test_actual_receipt_outside_current_basis_and_duplicate_are_not_reused(scenario):
    hub, view, plan, link, _ = scenario(opening_after_receipt=True)
    before_basis = evaluate(hub, view, plan, link)["analysis"]
    assert before_basis["funding_dependency"]["reason"] == "RECEIPT_OUTSIDE_CURRENT_CASH_BASIS"
    assert before_basis["witness"] is None and before_basis["applied_event_ids"] == []
    hub, view, plan, link, event = scenario()
    resources = deepcopy(view["resources"]["state"])
    resources["cash"]["events"].append({**event, "id": "repeat"})
    duplicate = call(hub, "update_resources", view, confirmed=True, resources=resources)
    plan["tasks"].append({"id": "alternative", "modes": [mode("backup", cost=10000, goals=1)]})
    for event_id in ("grant", "estimate"):
        result = evaluate(hub, duplicate, plan, {**link, "cash_event_id": event_id})["analysis"]
        assert result["funding_dependency"]["reason"] == "AMBIGUOUS_RECEIPT_SOURCE"
        assert (result["status"], result["reason"], result["witness"]) == ("UNKNOWN", "AMBIGUOUS_RECEIPT_CASH_BASIS", None)
        assert "budget_minor" not in result


def test_schedule_and_direct_timing_use_same_authority_clock(scenario):
    hub, view, plan, link, _ = scenario(clock_shift=1)
    selector = {key: link[key] for key in ("candidate_id", "source_revision", "cash_event_id")}
    direct = call(hub, "evaluate_funding_consequence", view, confirmed=True, **selector)
    result = evaluate(hub, view, plan, link)["analysis"]
    assert direct["reason"] == result["funding_dependency"]["reason"] == "CURRENT_CASH_LEDGER_REQUIRED"
    assert (result["status"], result["reason"], result["witness"]) == ("UNKNOWN", "STALE_OR_FUTURE_BALANCE", None)


def track(hub, view, plan, link, **confirm):
    return call(hub, "track_ledger_schedule", view, request=plan, funding_dependency=link, **confirm)


def start_tracking(hub, view, plan, link):
    draft = track(hub, view, plan, link)["analysis"]
    assert draft["status"] == "NEEDS_CONFIRMATION" and "witness" not in draft
    assert draft["funding_dependency"]["selection"] == link
    return track(hub, view, plan, link, confirmed=True, proposal_sha256=draft["proposal_sha256"])


def test_tracking_requires_exact_proposal_and_recomputes_linked_receipt_corrections(scenario):
    hub, view, plan, link, event = scenario()
    plan["solver"] = "component_frontier"
    draft = track(hub, view, plan, link)["analysis"]
    with pytest.raises(ValueError):
        track(hub, view, plan, {**link, "task_id": "submit"}, confirmed=True, proposal_sha256=draft["proposal_sha256"])
    tracked = start_tracking(hub, view, plan, link)
    initial = tracked["tracked_schedule"]
    assert initial["status"] == "TRACKING" and initial["analysis"]["status"] == "FEASIBLE"
    assert initial["analysis"]["funding_dependency"]["ledger_receipt"]["event_id"] == link["cash_event_id"]
    shortage = call(hub, "record_cash_event", tracked, confirmed=True, corrects="grant", event={**event, "amount": "40"})
    revised = shortage["tracked_schedule"]
    assert revised["status"] == "TRACKING" and revised["dependency_sha256"] != initial["dependency_sha256"]
    assert revised["analysis"]["budget_adjustment_minor"] == 1000 and revised["analysis"]["witness"] is None
    restored = call(hub, "record_cash_event", shortage, confirmed=True, corrects="grant", event=event)
    assert restored["tracked_schedule"]["analysis"]["witness"] == initial["analysis"]["witness"]
    unrelated = call(hub, "record_cash_event", restored, confirmed=True, corrects="grant",
                     event={**event, "source": "这笔款属于另一来源。"})
    assert unrelated["tracked_schedule"] == {"status": "PAUSED", "reason": "RECEIPT_SOURCE_MISMATCH", "authority": "NONE"}


def test_shared_receipt_keeps_each_held_task_and_replays_a_signed_plan(tmp_path, scenario):
    records = DecisionRecords(tmp_path / "private")
    epoch = records.grant()["epoch"]
    hub, view, plan, link, event = scenario(records=records)
    shared = {**link, "task_label": "领材料", "additional_tasks": [{"task_id": "submit", "task_label": "交材料"}]}
    draft = track(hub, view, plan, shared)["analysis"]
    with pytest.raises(ValueError):
        track(hub, view, plan, link, confirmed=True, proposal_sha256=draft["proposal_sha256"])
    tracked = start_tracking(hub, view, plan, shared)
    assert tracked["tracked_funding_task_ids"] == ["pickup", "submit"]
    assert tracked["tracked_schedule"]["analysis"]["witness"]["cost"] == 6000
    previous = call(hub, "save", tracked, epoch=epoch, save_confirmed=True)
    changed = call(hub, "record_cash_event", tracked, confirmed=True, corrects="grant", event={**event, "amount": "40"})
    final = call(hub, "save", changed, epoch=epoch, save_confirmed=True)
    audit = final["funding_schedule"]
    assert final["revision"] == 2 and audit["version"] == "1.1.0"
    assert audit["selection"]["additional_tasks"] == shared["additional_tasks"]
    assert audit["result"]["budget_adjustment_minor"] == 1000
    backup = records.export(epoch)
    assert backup["backup_version"] == "1.14.0"
    assert records.restore(epoch, backup)["eligible"]
    old_header = json.loads(backup["payload"])
    old_header["backup_version"] = "1.13.0"
    old_audit = json.loads(backup["payload"])
    old_audit["decisions"][0]["snapshots"][-1]["funding_schedule"]["version"] = "1.0.0"
    with sqlite3.connect(records._ledger) as db:
        signing_key, = db.execute("SELECT signing_key FROM consent").fetchone()
    for data in (old_header, old_audit):
        payload = canonical(data)
        declined = records.restore(epoch, {"backup_version": data["backup_version"], "payload": payload,
                                          "signature": _signature(payload, signing_key)})
        assert not declined["eligible"] and "version" in declined["reason"]
    stopped = call(hub, "stop_schedule_tracking", changed)
    hold = evaluate(hub, stopped, plan, link)["analysis"]
    assert hold["reason"] == "FUNDING_TRACKING_SCOPE_REQUIRED" and hold["funding_task_ids"] == ["submit"]
    released = call(hub, "stop_schedule_tracking", stopped, release_funding_tasks=["submit"])
    assert released["tracked_funding_task_ids"] == ["pickup"]
    records._records.unlink()
    restarted = DecisionRecords(tmp_path / "private")
    assert restarted.restore(epoch, backup, confirm=True)["decision_count"] == 1
    snapshots = restarted.get(epoch, final["decision_id"])["snapshots"]
    assert [snapshot["funding_schedule"] for snapshot in snapshots] == [previous["funding_schedule"], audit]


@pytest.mark.parametrize("identifiers", [("book", "submission"), ("PICKUP", "SUBMIT")])
def test_structured_schedule_recognizes_held_aliases_and_requires_actual_task_selection(scenario, identifiers):
    hub, view, plan, link, _ = scenario(inclusive=False)
    shared = {**link, "task_label": "book", "additional_tasks": [{"task_id": "submit", "task_label": "submission"}]}
    tracked = start_tracking(hub, view, plan, shared)
    assert tracked["tracked_schedule"]["analysis"]["status"] == "INFEASIBLE"
    stopped = call(hub, "stop_schedule_tracking", tracked)
    first, second = identifiers
    plan["tasks"][0]["id"] = first
    plan["tasks"][1].update(id=second, predecessors=[first])
    for result in (evaluate(hub, stopped, plan, None), track(hub, stopped, plan, None)):
        assert result["analysis"]["reason"] == "FUNDING_TRACKING_SCOPE_REQUIRED"
        assert result["analysis"]["funding_task_ids"] == ["pickup", "submit"]
    rebound = {**link, "task_id": first, "additional_tasks": [{"task_id": second}]}
    assert evaluate(hub, stopped, plan, rebound)["analysis"]["status"] == "INFEASIBLE"
    rechecked = start_tracking(hub, stopped, plan, rebound)
    assert rechecked["tracked_funding_task_ids"] == ["pickup", "submit"]
    ambiguous = {**rebound, "task_label": "submit" if second == "submission" else "submission"}
    result = track(hub, rechecked, plan, ambiguous)["analysis"]
    assert result["reason"] == "FUNDING_TRACKING_SCOPE_REQUIRED" and result["funding_task_ids"] == ["pickup", "submit"]


def test_funding_tracking_copies_the_confirmed_plan_and_scope(scenario):
    hub, view, plan, link, event = scenario(inclusive=False)
    plan["tasks"][1]["predecessors"] = []
    shared = {**link, "additional_tasks": [{"task_id": "submit"}]}
    draft = track(hub, view, plan, shared)["analysis"]
    typed = TrackLedgerScheduleRequest.model_validate({
        **{key: view[key] for key in ("session_id", "session_instance", "revision")},
        "proposal_sha256": draft["proposal_sha256"], "confirmed": True,
        "request": plan, "funding_dependency": shared,
    })
    tracked = invoke(hub, "track_ledger_schedule", typed, release=True)
    assert tracked["tracked_schedule"]["analysis"]["status"] == "INFEASIBLE"
    typed.funding_dependency.additional_tasks = ()
    typed.request.tasks[1].modes[0].cost = 0
    changed = call(hub, "record_cash_event", tracked, confirmed=True, corrects="grant", event={**event, "amount": "61"})
    result = changed["tracked_schedule"]["analysis"]
    assert result["status"] == "INFEASIBLE" and result["witness"] is None
    assert result["funding_dependency"]["selection"] == shared
    assert result["request"]["tasks"][1]["modes"][0]["cost"] == 2000


@pytest.mark.parametrize(("other_id", "label"), [("submit", "submit"), ("PICKUP", None)])
def test_first_funding_selection_rejects_alias_overlap_with_unselected_task(scenario, other_id, label):
    hub, view, plan, link, _ = scenario(inclusive=False)
    plan["tasks"][1].update(id=other_id, predecessors=[])
    if label is not None:
        link["task_label"] = label
    for result in (evaluate(hub, view, plan, link), track(hub, view, plan, link)):
        assert result["analysis"]["status"] == "UNKNOWN"
        assert result["analysis"]["reason"] == "FUNDING_TRACKING_SCOPE_REQUIRED"
        assert result["analysis"]["funding_task_ids"] == ["pickup"]


@pytest.mark.parametrize("optimizer", ["native", "component_frontier"])
def test_funding_sensitivity_recomputes_the_exact_positive_receipt_boundary(scenario, optimizer):
    hub, view, plan, link, event = scenario()
    plan["solver"] = optimizer
    tracked = start_tracking(hub, view, plan, {**link, "additional_tasks": [{"task_id": "submit"}]})
    operation = "funding_schedule_sensitivity"
    result = call(hub, operation, tracked)
    assert result["status"] == "EXACT" and result["authority"] == "NONE"
    assert result["threshold"] == {"minimum_schedule_cost_minor": "6000", "minimum_positive_receipt_minor": "5000"}
    assert result["without_receipt"]["budget_minor"] == "1000" and result["without_receipt"]["status"] == "INFEASIBLE"
    assert result["current"]["receipt_minor"] == "6000" and result["current"]["status"] == "FEASIBLE"
    assert call(hub, operation, tracked) == result

    below = call(hub, "record_cash_event", tracked, confirmed=True, corrects="grant", event={**event, "amount": "49.99"})
    assert below["tracked_schedule"]["analysis"]["budget_adjustment_minor"] == 1
    assert call(hub, operation, below)["threshold"] == result["threshold"]
    at = call(hub, "record_cash_event", below, confirmed=True, corrects="grant", event={**event, "amount": "50"})
    assert at["tracked_schedule"]["analysis"]["status"] == "FEASIBLE"
    assert call(hub, operation, at)["threshold"] == result["threshold"]
    with pytest.raises(ValueError):
        call(hub, operation, below)
    ended = call(hub, "turn", at, text="该到账依据需要重新核对。")
    assert call(hub, operation, ended)["status"] == "UNKNOWN"


def test_funding_sensitivity_preserves_independent_alternative_without_receipt(scenario):
    hub, view, plan, link, _ = scenario(inclusive=False)
    blocked = start_tracking(hub, view, plan, link)
    sensitivity = call(hub, "funding_schedule_sensitivity", blocked)
    assert sensitivity["status"] == "NO_FEASIBLE_SCHEDULE" and sensitivity["threshold"] is None
    plan["tasks"].append({"id": "independent", "modes": [mode("independent", cost=900, goals=1)]})
    alternative = start_tracking(hub, blocked, plan, link)
    sensitivity = call(hub, "funding_schedule_sensitivity", alternative)
    assert sensitivity["threshold"] == {"minimum_schedule_cost_minor": "900", "minimum_positive_receipt_minor": "1"}
    absent = sensitivity["without_receipt"]
    assert absent["status"] == "FEASIBLE" and absent["receipt_minor"] == "0"
    assert [item["task_id"] for item in absent["witness"]["placements"]] == ["independent"]


def test_funding_sensitivity_can_cross_a_currently_negative_net_budget(scenario):
    hub, view, plan, link, _ = scenario()
    resources = deepcopy(view["resources"]["state"])
    resources["reserve"] = "100"
    constrained = call(hub, "update_resources", view, confirmed=True, resources=resources)
    tracked = start_tracking(hub, constrained, plan, link)
    result = call(hub, "funding_schedule_sensitivity", tracked)
    assert result["current"]["reason"] == "BALANCE_BELOW_RESERVE_AND_COMMITMENTS"
    assert result["without_receipt"]["budget_minor"] == "-8000"
    assert result["threshold"] == {"minimum_schedule_cost_minor": "6000", "minimum_positive_receipt_minor": "14000"}


def test_funding_sensitivity_requires_exact_receipt_even_when_net_cash_is_exact(scenario):
    hub, view, plan, link, _ = scenario(opening_balance="29.995", receipt_amount="60.005")
    tracked = start_tracking(hub, view, plan, link)
    assert tracked["tracked_schedule"]["analysis"]["budget_minor"] == 7000
    result = call(hub, "funding_schedule_sensitivity", tracked)
    assert (result["status"], result["reason"], result["threshold"]) == (
        "UNKNOWN", "EXACT_APPLIED_RECEIPT_REQUIRED", None,
    )


@pytest.mark.parametrize(("opening", "expected"), [
    ("-999999999999.12345679", "99999999999912351679"),
    ("-1000000000000", None),
])
def test_funding_sensitivity_preserves_minor_units_and_the_cash_contract_limit(scenario, opening, expected):
    hub, view, plan, link, _ = scenario(opening_balance=opening, receipt_amount="60", reserve="0")
    plan.update(minor_unit_digits=8, committed_minor=0)
    tracked = start_tracking(hub, view, plan, link)
    result = call(hub, "funding_schedule_sensitivity", tracked)
    if expected is None:
        assert result["status"] == "NO_FEASIBLE_SCHEDULE" and result["threshold"] is None
    else:
        assert result["status"] == "EXACT"
        assert result["threshold"]["minimum_positive_receipt_minor"] == expected


def test_tracking_duplicate_or_new_raw_sources_pause_and_do_not_resume_ungated(scenario):
    hub, view, plan, link, event = scenario()
    tracked = start_tracking(hub, view, plan, link)
    duplicate = call(hub, "record_cash_event", tracked, confirmed=True, outside_tracked_schedule=True,
                     event={**event, "id": "duplicate"})
    assert duplicate["tracked_schedule"] == {"status": "PAUSED", "reason": "AMBIGUOUS_RECEIPT_CASH_BASIS", "authority": "NONE"}
    with pytest.raises(ValueError):
        call(hub, "resume_ledger_schedule", duplicate)

    hub, view, plan, link, _ = scenario()
    tracked = start_tracking(hub, view, plan, link)
    later = call(hub, "turn", tracked, text="我需要更正刚才的到账依据。")
    assert later["tracked_schedule"] == {"status": "PAUSED", "reason": "CURRENT_FUNDING_SOURCE_REQUIRED", "authority": "NONE"}
    draft = track(hub, later, plan, link)["analysis"]
    assert draft["status"] == "UNKNOWN" and draft["reason"] == "CURRENT_FUNDING_SOURCE_REQUIRED"
    assert "proposal_sha256" not in draft and "witness" not in draft


def test_tracking_holds_estimated_receipts_and_cannot_resume_without_funding_at_rollover(scenario, monkeypatch):
    hub, view, plan, link, _ = scenario()
    draft = track(hub, view, plan, {**link, "cash_event_id": "estimate"})["analysis"]
    assert draft["status"] == "UNKNOWN" and draft["reason"] == "ACTUAL_RECEIPT_REQUIRED"
    assert "proposal_sha256" not in draft
    tracked = start_tracking(hub, view, plan, link)
    monkeypatch.setattr(hub, "_clock", lambda: datetime.now(UTC) + timedelta(days=1))
    later = call(hub, "turn", tracked, text="核对今天的资源口径。")
    assert later["tracked_schedule"] == {"status": "PAUSED", "reason": "DATE_OR_AUTHORITY_CHANGED", "authority": "NONE"}
    with pytest.raises(ValueError):
        call(hub, "resume_ledger_schedule", later)


def test_omission_does_not_remove_a_tracked_funding_scope(scenario):
    hub, view, plan, link, _ = scenario(inclusive=False)
    active = start_tracking(hub, view, plan, link)
    assert active["tracked_schedule"]["analysis"]["status"] == "INFEASIBLE"

    def assert_scope(current):
        draft = call(hub, "track_ledger_schedule", current, request=plan)["analysis"]
        assert (draft["status"], draft["reason"]) == ("UNKNOWN", "FUNDING_TRACKING_SCOPE_REQUIRED")
        assert draft["funding_task_ids"] == ["pickup"] and "proposal_sha256" not in draft
        one_shot = call(hub, "ledger_joint_schedule", current, request=plan)["analysis"]
        assert (one_shot["status"], one_shot["reason"], one_shot["witness"]) == (
            "UNKNOWN", "FUNDING_TRACKING_SCOPE_REQUIRED", None,
        )
        assert current["tracked_funding_task_ids"] == ["pickup"]

    assert_scope(active)
    later = call(hub, "turn", active, text="到账依据要重新核对。")
    assert_scope(later)
    stopped = call(hub, "stop_schedule_tracking", later)
    assert_scope(stopped)
    independent = {**plan, "tasks": [{"id": "alternate", "modes": [mode("later", cost=1000, goals=1)]}]}
    draft = call(hub, "track_ledger_schedule", stopped, request=independent)["analysis"]
    assert draft["status"] == "NEEDS_CONFIRMATION"
    with pytest.raises(ValueError):
        call(hub, "stop_schedule_tracking", stopped, release_funding_tasks=["unknown"])
    released = call(hub, "stop_schedule_tracking", stopped, release_funding_tasks=["pickup"])
    assert "tracked_funding_task_ids" not in released
    fresh = call(hub, "track_ledger_schedule", released, request=plan)["analysis"]
    assert fresh["status"] == "NEEDS_CONFIRMATION"
    unlinked = call(hub, "track_ledger_schedule", released, request=plan, confirmed=True, proposal_sha256=fresh["proposal_sha256"])
    assert unlinked["tracked_schedule"]["analysis"]["status"] == "FEASIBLE"


def test_tracking_preview_excludes_absent_tasks_and_unreflected_cash_from_confirmation(scenario):
    hub, view, plan, link, _ = scenario()
    absent = track(hub, view, plan, {**link, "task_id": "missing"})["analysis"]
    assert (absent["status"], absent["reason"]) == ("UNKNOWN", "PROSPECTIVE_FUNDING_TASK_REQUIRED")
    assert "proposal_sha256" not in absent
    hub, view, plan, link, _ = scenario(opening_after_receipt=True)
    unavailable = track(hub, view, plan, link)["analysis"]
    assert (unavailable["status"], unavailable["reason"]) == ("UNKNOWN", "RECEIPT_OUTSIDE_CURRENT_CASH_BASIS")
    assert "proposal_sha256" not in unavailable


def test_linked_payment_correction_uses_the_funding_authority_date(scenario):
    hub, view, plan, link, _ = scenario(clock_shift=1, ledger_offset=1)
    payment = {"id": "paid", "kind": "actual_expense", "amount": "20", "date": plan["calendar_start"], "source": "实际付款"}
    paid = call(hub, "record_cash_event", view, confirmed=True, event=payment)
    funded = {**plan, "task_payments": {"submit": payment["id"]}}
    tracked = start_tracking(hub, paid, funded, link)
    changed = call(hub, "record_cash_event", tracked, confirmed=True, corrects=payment["id"], event={**payment, "amount": "19"})
    assert changed["tracked_schedule"]["reason"] == "PAYMENT_RECONCILIATION_REQUIRED"
    assert evaluate(hub, changed, funded, link)["analysis"]["reason"] == changed["tracked_schedule"]["reason"]


@pytest.mark.parametrize(("name", "binding_label"), [("pickup", None), ("装订材料", "装订材料")])
def test_language_schedule_holds_funded_task_names_after_compilation(scenario, name, binding_label):
    hub, view, plan, link, _ = scenario(inclusive=False)
    if binding_label:
        link["task_label"] = binding_label
    active = start_tracking(hub, view, plan, link)
    text = (f"接下来四天可以排程。第一天已占用。{name}可以在第一到第四天安排，耗时一天，花费40元。"
            f"submit可以在第一到第四天安排，耗时一天，花费20元，需要先完成{name}。"
            "必须完成submit。另有未入账承诺支出10元。")
    for tracking in (False, True):
        draft = call(hub, "ledger_schedule_language", active, text=text, track=tracking)["analysis"]
        assert draft["status"] == "UNKNOWN" and draft["funding_task_ids"] == ["pickup"]
        assert draft["witness"] is None and "proposal_sha256" not in draft


def test_declared_funding_label_does_not_inherit_an_unrelated_positional_id(scenario):
    hub, view, plan, link, _ = scenario()
    plan["tasks"][0]["id"] = "task_1"
    plan["tasks"][1]["predecessors"] = ["task_1"]
    active = start_tracking(hub, view, plan, {**link, "task_id": "task_1", "task_label": "装订材料"})
    text = ("接下来四天可以排程。查验器材可以在第一到第四天安排，耗时一天，花费10元。"
            "必须完成查验器材。没有其他未入账承诺支出。")
    draft = call(hub, "ledger_schedule_language", active, text=text, track=True)["analysis"]
    assert draft["status"] == "NEEDS_CONFIRMATION" and draft["task_labels"] == {"task_1": "查验器材"}
    ordinary = call(hub, "ledger_schedule_language", active, text=text, track=True, confirmed=True,
                    proposal_sha256=draft["proposal_sha256"])
    assert ordinary["tracked_schedule"]["analysis"]["status"] == "FEASIBLE"
    assert ordinary["tracked_funding_task_ids"] == ["task_1"]


def test_cold_verified_funding_archive_preserves_historical_evidence_without_a_live_witness(tmp_path, scenario):
    records = DecisionRecords(tmp_path / "private")
    epoch = records.grant()["epoch"]
    hub = ConversationHub(records=records)
    memo = "虚构的旧计划便笺，代号为红木盒。"
    first = call(hub, "start", question=memo)
    hub, view, plan, link, event = scenario(previous=(hub, first))
    tracked = start_tracking(hub, view, plan, {**link, "task_label": "装订材料"})
    assert tracked["analysis"] is None
    with pytest.raises(PermissionError):
        call(hub, "save", tracked, epoch=epoch, save_confirmed=False)
    original = call(hub, "save", tracked, epoch=epoch, save_confirmed=True)
    assert original["revision"] == 1 and original["funding_schedule"]["result"]["budget_minor"] == 7000
    assert original["funding_schedule"]["scope"] == "SCHEDULE_ONLY" and original["analysis"]["status"] == "UNRESOLVED"
    assert original["decision_id"] != tracked["state"]["decision_id"]
    with pytest.raises(ValueError, match="actual decision action"):
        records.action(epoch, original["decision_id"], "tracked-funding-schedule", datetime.now(UTC).isoformat(), 1)
    reinterpretation = DecisionStateV05.model_validate({
        **original["state"], "revision": 2, "options": [*original["state"]["options"], {"id": "second", "label": "另一安排"}],
    }).model_dump(mode="json")
    analysis = DecisionHubV05().analyze(reinterpretation)
    with pytest.raises(ValueError, match="kind cannot change"):
        records.save(epoch, reinterpretation, analysis)
    assert call(hub, "save", tracked, epoch=epoch, save_confirmed=True) == original
    earlier = records.export(epoch)

    changed = call(hub, "record_cash_event", tracked, confirmed=True, corrects="grant", event={**event, "amount": "40"})
    final = call(hub, "save", changed, epoch=epoch, save_confirmed=True)
    audit = final["funding_schedule"]
    assert final["revision"] == 2 and audit["authority"] == "NONE" and audit["result"]["witness"] is None
    assert audit["result"]["budget_adjustment_minor"] == 1000
    assert audit["selection"]["task_label"] == "装订材料" and "candidate_id" not in audit["selection"]
    exported = records.export(epoch)
    assert exported["backup_version"] == "1.13.0" and json.loads(exported["payload"])["coverage"]["funding_schedule"]
    assert memo not in exported["payload"] and memo not in records.list(epoch)[0]["question"]
    assert not records.restore(epoch, earlier)["eligible"]

    forged = json.loads(exported["payload"])
    forged["decisions"][0]["snapshots"][-1]["funding_schedule"]["result"]["budget_minor"] = 6000
    with sqlite3.connect(records._ledger) as db:
        key, = db.execute("SELECT signing_key FROM consent").fetchone()
    payload = canonical(forged)
    altered = records.restore(epoch, {**exported, "payload": payload, "signature": _signature(payload, key)})
    assert not altered["eligible"] and "exact replay" in altered["reason"]
    forged = json.loads(exported["payload"])
    latest = forged["decisions"][0]["snapshots"][-1]
    latest.pop("funding_schedule")
    latest["state"] = reinterpretation
    payload = canonical(forged)
    altered = records.restore(epoch, {**exported, "payload": payload, "signature": _signature(payload, key)})
    assert not altered["eligible"] and "kind cannot change" in altered["reason"]

    records._records.unlink()
    restarted = DecisionRecords(tmp_path / "private")
    assert restarted.restore(epoch, exported)["eligible"]
    assert restarted.restore(epoch, exported, confirm=True)["decision_count"] == 1
    assert restarted.restore(epoch, exported, confirm=True)["decision_count"] == 0
    snapshots = restarted.get(epoch, final["decision_id"])["snapshots"]
    assert [snapshot["analysis_status"] for snapshot in snapshots] == ["RECOMPUTE_REQUIRED", "RECOMPUTE_REQUIRED"]
    assert [snapshot["funding_schedule"] for snapshot in snapshots] == [original["funding_schedule"], audit]


def test_schedule_receipt_does_not_replace_a_decision_or_save_unrelated_prior_notes(tmp_path, scenario):
    records = DecisionRecords(tmp_path / "private")
    epoch = records.grant()["epoch"]
    hub = ConversationHub(records=records)
    base = ("我想在「方案甲」和「方案乙」之间选一个。方案甲费用200元。方案乙费用225元。"
            "预算不能超过250元。")
    opened = call(hub, "start", question=base)
    accepted = call(hub, "confirm", opened, accept_context=True, claim_ids=[row["id"] for row in opened["claims"]],
                    option_ids=[row["id"] for row in opened["options"]])
    decision = call(hub, "save", accepted, epoch=epoch, save_confirmed=True)
    note = "记下这次虚构的蓝柜项目代号。"
    prior = call(hub, "turn", accepted, text=note)
    hub, view, plan, link, _ = scenario(previous=(hub, prior))
    assert view["analysis"] is None
    tracked = start_tracking(hub, view, plan, link)
    schedule = call(hub, "save", tracked, epoch=epoch, save_confirmed=True)
    assert schedule["decision_id"] != decision["decision_id"] and schedule["revision"] == 1
    preserved = records.get(epoch, decision["decision_id"])["snapshots"]
    assert preserved == [decision]
    listings = {row["decision_id"]: row for row in records.list(epoch)}
    assert listings[schedule["decision_id"]]["scope"] == "SCHEDULE_ONLY"
    assert "scope" not in listings[decision["decision_id"]]
    [source] = schedule["funding_schedule"]["source_turns"]
    assert source["revision"] == link["source_revision"] and note not in records.export(epoch)["payload"]
    option = decision["state"]["options"][0]["id"]
    assert records.action(epoch, decision["decision_id"], option, datetime.now(UTC).isoformat(), 1)["option_id"] == option
    mixed = records.export(epoch)
    records._records.unlink()
    assert records.restore(epoch, mixed, confirm=True)["decision_count"] == 2
    assert records.get(epoch, decision["decision_id"])["action"]["option_id"] == option
    assert records.get(epoch, schedule["decision_id"])["action"] is None


@pytest.fixture
def independent_funding_plan():
    from test_decision_dated_funding import DUE, NOW, RECEIPT, SECOND_DUE, SECOND_RECEIPT, SECOND_RULE

    def create(*, late=True, first_late=False, estimate=False, duplicate=False, already_reflected=False,
               records=None, note=None):
        due = SECOND_DUE if late else SECOND_DUE.replace("不含当天", "含当天")
        first_due = DUE.replace("含当天", "不含当天") if first_late else DUE
        hub = ConversationHub(clock=lambda: NOW, records=records)
        source = RULE + first_due + RECEIPT + SECOND_RULE + due + SECOND_RECEIPT
        if note:
            view = call(hub, "start", question=note)
            view = call(hub, "turn", view, text=source)
        else:
            view = call(hub, "start", question=source)
        events = [{"id": key, "kind": kind, "date": "2026-12-10", "amount": amount, "source": source}
                  for key, kind, amount, source in (
                      ("first", "actual_income", "60", RECEIPT),
                      ("second", "estimated_income" if estimate else "actual_income", "75", SECOND_RECEIPT),
                  )]
        if duplicate:
            events.append({**events[0], "id": "duplicate"})
        view = call(hub, "update_resources", view, confirmed=True, resources={
            "as_of": "2026-12-12", "reserve": "10", "cash": {"currency": "CNY",
                "opening_balance": "200" if already_reflected else "30",
                "opening_date": "2026-12-11" if already_reflected else "2026-12-01",
                "covered_through": "2026-12-12", "events": events},
        })
        selections = []
        for candidate in view["semantic"]["funding_timing_candidates"]:
            first = candidate["rule"]["funding_name"]["source"] == "蓝桥助学"
            selectors = {key: candidate[key] for key in ("candidate_id", "source_revision")}
            selections.append({**selectors, "task_id": "pickup" if first else "deposit",
                               "payment": candidate["deadline"]["payment"]["source"],
                               "cash_event_id": "first" if first else "second"})
        plan = {"confirmed": True, "currency": "CNY", "minor_unit_digits": 2, "committed_minor": 1000,
                "calendar_start": "2026-12-12", "horizon": 4, "required_goals": 3, "fixed_slots": [0], "tasks": [
                    {"id": "pickup", "modes": [mode("book", cost=4000, goals=1)]},
                    {"id": "deposit", "modes": [mode("reserve", cost=0, goals=0)]},
                    {"id": "finish", "predecessors": ["deposit"], "modes": [mode("finalize", cost=2000, goals=2)]},
                ]}
        return hub, view, plan, selections
    return create


@pytest.mark.parametrize("optimizer", ["native", "component_frontier"])
@pytest.mark.parametrize("late", [False, True])
def test_joint_independent_funding_uses_each_cash_input_once_and_preserves_its_gate(independent_funding_plan, optimizer, late):
    hub, view, plan, selections = independent_funding_plan(late=late)
    plan["solver"] = optimizer
    result = call(hub, "ledger_joint_schedule", view, request=plan, funding_dependencies=selections)["analysis"]
    assert result["budget_minor"] == 14500 and result["applied_event_ids"] == ["first", "second"]
    assert [item["status"] for item in result["funding_dependencies"]] == ["DOES_NOT_APPLY", "APPLIES" if late else "DOES_NOT_APPLY"]
    if late:
        assert result["status"] == "INFEASIBLE" and result["witness"] is None
    plan["tasks"].append({"id": "fallback", "modes": [mode("alternative", cost=8500, goals=2)]})
    with_alternative = call(hub, "ledger_joint_schedule", view, request=plan, funding_dependencies=selections)["analysis"]
    assert with_alternative["status"] == "FEASIBLE" and with_alternative["authority"] == "NONE"
    witness = with_alternative["witness"]
    assert {item["task_id"] for item in witness["placements"]} == ({"pickup", "fallback"} if late else {"pickup", "deposit", "finish"})
    assert witness["cost"] == (12500 if late else 6000)


def test_unknown_receipt_guards_only_its_own_tasks_and_cash_is_unchanged(independent_funding_plan):
    hub, view, plan, selections = independent_funding_plan(late=False, estimate=True)
    result = call(hub, "ledger_joint_schedule", view, request=plan, funding_dependencies=selections)["analysis"]
    assert (result["status"], result["reason"], result["budget_minor"]) == ("UNKNOWN", "FUNDING_DEPENDENCY_REQUIRED", 7000)
    assert result["applied_event_ids"] == ["first"] and result["witness"] is None
    plan["tasks"].append({"id": "fallback", "modes": [mode("alternative", cost=2500, goals=2)]})
    alternative = call(hub, "ledger_joint_schedule", view, request=plan, funding_dependencies=selections)["analysis"]
    assert alternative["status"] == "FEASIBLE" and alternative["witness"]["cost"] == 6500


def test_known_late_tasks_stay_unavailable_even_if_another_gate_is_unresolved(independent_funding_plan):
    hub, view, plan, selections = independent_funding_plan(late=False, first_late=True, estimate=True)
    result = call(hub, "ledger_joint_schedule", view, request=plan, funding_dependencies=selections)["analysis"]
    assert [item["status"] for item in result["funding_dependencies"]] == ["APPLIES", "UNKNOWN"]
    assert result["status"] == "INFEASIBLE" and result["witness"] is None


def test_already_reflected_late_receipt_still_rules_out_its_task(independent_funding_plan):
    hub, view, plan, selections = independent_funding_plan(late=False, first_late=True, already_reflected=True)
    result = call(hub, "ledger_joint_schedule", view, request=plan, funding_dependencies=selections)["analysis"]
    assert result["budget_minor"] == 18000 and result["applied_event_ids"] == []
    first, second = result["funding_dependencies"]
    assert (first["status"], first["cash_basis"]) == ("APPLIES", "RECEIPT_OUTSIDE_CURRENT_CASH_BASIS")
    assert (second["status"], second["reason"]) == ("UNKNOWN", "RECEIPT_OUTSIDE_CURRENT_CASH_BASIS")
    assert result["status"] == "INFEASIBLE" and result["witness"] is None


def test_parallel_gate_rejects_duplicate_cash_and_cross_gate_aliases(independent_funding_plan):
    hub, view, plan, selections = independent_funding_plan(duplicate=True)
    ambiguous = call(hub, "ledger_joint_schedule", view, request=plan, funding_dependencies=selections)["analysis"]
    assert (ambiguous["status"], ambiguous["reason"], ambiguous["witness"]) == ("UNKNOWN", "AMBIGUOUS_RECEIPT_CASH_BASIS", None)
    assert "budget_minor" not in ambiguous
    for repeated in ({"cash_event_id": selections[0]["cash_event_id"]}, {"task_label": "PICKUP"}):
        with pytest.raises(ValueError):
            call(hub, "ledger_joint_schedule", view, request=plan, funding_dependencies=[selections[0], {**selections[1], **repeated}])


def start_independent_tracking(hub, view, plan, selections):
    fields = {"request": plan, "funding_dependencies": selections}
    draft = call(hub, "track_ledger_schedule", view, **fields)["analysis"]
    assert draft["status"] == "NEEDS_CONFIRMATION" and "witness" not in draft
    assert [proof["selection"] for proof in draft["funding_dependencies"]] == selections
    with pytest.raises(ValueError):
        call(hub, "track_ledger_schedule", view, request=plan, funding_dependencies=selections[::-1],
             confirmed=True, proposal_sha256=draft["proposal_sha256"])
    return call(hub, "track_ledger_schedule", view, **fields, confirmed=True, proposal_sha256=draft["proposal_sha256"])


def test_tracking_independent_receipts_recomputes_either_cash_change_and_holds_after_new_raw_source(independent_funding_plan):
    hub, view, plan, selections = independent_funding_plan()
    plan["tasks"].append({"id": "fallback", "modes": [mode("alternative", cost=10000, goals=2)]})
    tracked = start_independent_tracking(hub, view, plan, selections)
    first, second = tracked["resources"]["state"]["cash"]["events"]
    initial = tracked["tracked_schedule"]["analysis"]
    assert initial["witness"]["cost"] == 14000 and initial["budget_minor"] == 14500
    assert tracked["tracked_funding_task_ids"] == ["deposit", "pickup"]

    changed = call(hub, "record_cash_event", tracked, confirmed=True, corrects=first["id"], event={**first, "amount": "50"})
    short = changed["tracked_schedule"]["analysis"]
    assert (short["budget_minor"], short["budget_adjustment_minor"]) == (13500, 500)
    assert short["funding_dependencies"][1]["ledger_receipt"] == initial["funding_dependencies"][1]["ledger_receipt"]
    revived = call(hub, "record_cash_event", changed, confirmed=True, corrects=second["id"], event={**second, "amount": "85"})
    again = revived["tracked_schedule"]["analysis"]
    assert again["status"] == "FEASIBLE" and again["witness"] == initial["witness"]
    assert again["funding_dependencies"][0]["ledger_receipt"] == short["funding_dependencies"][0]["ledger_receipt"]
    assert again["funding_dependencies"][1]["status"] == "APPLIES"

    paused = call(hub, "turn", revived, text="刚才两笔到账的原文需要重新核对。")
    assert paused["tracked_schedule"]["reason"] == "CURRENT_FUNDING_SOURCE_REQUIRED"
    with pytest.raises(ValueError):
        call(hub, "resume_ledger_schedule", paused)
    omitted = call(hub, "ledger_joint_schedule", paused, request=plan)["analysis"]
    assert omitted["reason"] == "FUNDING_TRACKING_SCOPE_REQUIRED" and omitted["funding_task_ids"] == ["deposit", "pickup"]
    expired = call(hub, "track_ledger_schedule", paused, request=plan, funding_dependencies=selections)["analysis"]
    assert expired["reason"] == "CURRENT_FUNDING_SOURCE_REQUIRED" and "proposal_sha256" not in expired


def test_independent_funding_cold_replay_preserves_both_cash_versions_without_unrelated_notes(tmp_path, independent_funding_plan):
    private = tmp_path / "private"
    records = DecisionRecords(private)
    epoch = records.grant()["epoch"]
    note = "非排程资料的私人便笺，代号为松叶盒。"
    hub, view, plan, selections = independent_funding_plan(records=records, note=note)
    plan["tasks"].append({"id": "fallback", "modes": [mode("alternative", cost=10000, goals=2)]})
    tracked = start_independent_tracking(hub, view, plan, selections)
    old = call(hub, "save", tracked, epoch=epoch, save_confirmed=True)
    first = tracked["resources"]["state"]["cash"]["events"][0]
    changed = call(hub, "record_cash_event", tracked, confirmed=True, corrects=first["id"], event={**first, "amount": "50"})
    new = call(hub, "save", changed, epoch=epoch, save_confirmed=True)
    assert old["decision_id"] == new["decision_id"] and new["revision"] == 2
    audit = new["funding_schedule"]
    assert audit["version"] == "1.2.0" and audit["result"]["budget_adjustment_minor"] == 500
    assert [item["cash_event_id"] for item in audit["selections"]] == ["first", "second"]
    assert all("candidate_id" not in item for item in audit["selections"])
    bundle = records.export(epoch)
    assert bundle["backup_version"] == "1.15.0" and note not in bundle["payload"]
    data = json.loads(bundle["payload"])
    assert data["coverage"]["independent_funding_schedule"]
    data["decisions"][0]["snapshots"][-1]["funding_schedule"]["result"]["budget_minor"] += 1
    with sqlite3.connect(records._ledger) as db:
        key, = db.execute("SELECT signing_key FROM consent").fetchone()
    payload = canonical(data)
    result = records.restore(epoch, {**bundle, "payload": payload, "signature": _signature(payload, key)})
    assert not result["eligible"] and "exact replay" in result["reason"]

    records._records.unlink()
    restarted = DecisionRecords(private)
    assert restarted.restore(epoch, bundle, confirm=True)["decision_count"] == 1
    snapshots = restarted.get(epoch, new["decision_id"])["snapshots"]
    assert [item["analysis_status"] for item in snapshots] == ["RECOMPUTE_REQUIRED", "RECOMPUTE_REQUIRED"]
    assert [item["funding_schedule"] for item in snapshots] == [old["funding_schedule"], audit]


def test_mixed_backup_keeps_shared_and_independent_schedule_receipts(tmp_path, independent_funding_plan, scenario):
    records = DecisionRecords(tmp_path / "private")
    epoch = records.grant()["epoch"]
    legacy_hub, legacy_view, legacy_plan, link, _ = scenario(records=records)
    shared = start_tracking(legacy_hub, legacy_view, legacy_plan, {**link, "additional_tasks": [{"task_id": "submit"}]})
    original = call(legacy_hub, "save", shared, epoch=epoch, save_confirmed=True)
    assert records.export(epoch)["backup_version"] == "1.14.0"

    hub, view, plan, selections = independent_funding_plan(records=records)
    tracked = start_independent_tracking(hub, view, plan, selections)
    latest = call(hub, "save", tracked, epoch=epoch, save_confirmed=True)
    mixed = records.export(epoch)
    assert mixed["backup_version"] == "1.15.0"
    coverage = json.loads(mixed["payload"])["coverage"]
    assert all(coverage[key] for key in ("funding_schedule", "shared_funding_schedule", "independent_funding_schedule"))
    records._records.unlink()
    assert records.restore(epoch, mixed, confirm=True)["decision_count"] == 2
    for saved in (original, latest):
        [history] = records.get(epoch, saved["decision_id"])["snapshots"]
        assert history["analysis_status"] == "RECOMPUTE_REQUIRED" and history["funding_schedule"] == saved["funding_schedule"]
