from datetime import UTC, datetime
from fractions import Fraction

import pytest

from psychohistory.decision_conversation import ConversationHub
from psychohistory.decision_conversation_api import invoke
from psychohistory.decision_records import DecisionRecords


MONTH = "2026-12-01/2027-01-01"
GATE = "c028_interval_feasibility@1.0.0"
OPTIONS = "我想在「方案甲」和「方案乙」之间选一个。"
PLAN = OPTIONS + "本月我只有三天年假。方案甲本月要用两天年假。方案乙本月要用四天年假。"
MATTER = OPTIONS + "本周我只有两公斤木料。方案甲本周需要五百克木料。方案乙本周需要三公斤木料。"


def request(hub, operation, view=None, **body):
    if view:
        body.update({key: view[key] for key in ("session_id", "session_instance", "revision")})
    return invoke(hub, operation, body, release=True)


def settle(hub, view):
    return request(hub, "confirm", view, accept_context=True,
                   claim_ids=[item["id"] for item in view["claims"] if item["status"] == "PROVISIONAL"],
                   option_ids=[item["id"] for item in view["options"]])


@pytest.mark.parametrize(("question", "window", "unit", "threshold", "demand"), [
    (PLAN, MONTH, "day", 3, (2, 4)),
    (MATTER, "2026-11-30/2026-12-07", "gram", 2000, (500, 3000)),
])
def test_exact_owned_pool_and_option_demands_enter_existing_gate(question, window, unit, threshold, demand, tmp_path):
    records = DecisionRecords(tmp_path)
    hub = ConversationHub(records=records, clock=lambda: datetime(2026, 12, 2, tzinfo=UTC))
    start = request(hub, "start", question=question)
    assert start["analysis"] is None and start["state"]["constraints"] == []
    claims = [item for item in start["claims"] if (item.get("metadata") or {}).get("resource_window")]
    assert len(claims) == 3 and all(item["status"] == "PROVISIONAL" for item in claims)
    assert len({item["field"] for item in claims}) == 1
    final = settle(hub, start)
    [limit] = final["state"]["constraints"]
    assert Fraction(limit["threshold"]) == threshold and limit["unit"] == unit and limit["horizon"] == window
    for option, value in zip(final["state"]["options"], demand, strict=True):
        measure = option["measurements"][limit["id"]]
        assert Fraction(measure["lower"]) == Fraction(measure["upper"]) == value
        assert measure["horizon"] == window and measure["unit"] == unit
    assert [item["status"] for item in final["analysis"]["feasibility"]] == ["ACCEPT", "REJECT"]
    [receipt] = [item for item in final["analysis"]["calculation_evidence"]["methods"] if item["method"] == GATE]
    assert [item["status"] for item in receipt["checks"]] == ["CERTAIN_PASS", "CERTAIN_FAIL"]
    epoch = records.grant()["epoch"]
    saved = request(hub, "save", final, epoch=epoch, save_confirmed=True)
    [snapshot] = DecisionRecords(tmp_path).get(epoch, saved["decision_id"])["snapshots"]
    history = snapshot["analysis"]["conversation"]["evidence_history"]
    assert [item["source"] for item in history] == [item["source"] for item in claims]
    for item in history:
        proof = item["metadata"]["source_proof"]["anchor"]
        assert question[proof["span"]["start"]:proof["span"]["end"]] == item["source"] == proof["source"]


@pytest.mark.parametrize("unqualified", [
    "方案甲本周要用两天年假。",
    "方案甲本月要用两天调休。",
    "方案甲本月预计要用两天年假。",
    "同事说，方案甲本月要用两天年假。",
    "方案甲本月要用两天年假吗？",
])
def test_demand_with_other_scope_or_unverified_source_keeps_its_verdict_unknown(unqualified):
    hub = ConversationHub(clock=lambda: datetime(2026, 12, 2, tzinfo=UTC))
    question = OPTIONS + "本月我只有三天年假。" + unqualified + "方案乙本月要用四天年假。"
    final = settle(hub, request(hub, "start", question=question))
    [limit] = final["state"]["constraints"]
    assert limit["horizon"] == MONTH and limit["threshold"] == "3"
    assert [item["status"] for item in final["analysis"]["feasibility"]] == ["UNRESOLVED", "REJECT"]


def test_expired_confirmed_pool_is_not_used_in_new_current_analysis():
    now = datetime(2026, 12, 31, tzinfo=UTC)
    hub = ConversationHub(clock=lambda: now)
    final = settle(hub, request(hub, "start", question=PLAN))
    assert final["analysis"] is not None
    now = datetime(2027, 1, 1, tzinfo=UTC)
    view = request(hub, "turn", final, text="继续比较这两个方案。")
    result = settle(hub, view)
    assert result["analysis"] is None and result["state"]["constraints"] == []


def test_resource_demand_interval_crossing_capacity_cannot_decide_the_option():
    hub = ConversationHub(clock=lambda: datetime(2026, 12, 2, tzinfo=UTC))
    question = PLAN.replace("方案甲本月要用两天", "方案甲本月要用两天到四天")
    final = settle(hub, request(hub, "start", question=question))
    [limit] = final["state"]["constraints"]
    [option, _] = final["state"]["options"]
    value = option["measurements"][limit["id"]]
    assert (value["lower"], value["upper"]) == ("2", "4")
    [method] = [item for item in final["analysis"]["calculation_evidence"]["methods"] if item["method"] == GATE]
    assert [row["status"] for row in method["checks"]] == ["POSSIBLE", "CERTAIN_FAIL"]


def test_pending_new_demand_suspends_old_measurement_until_its_exact_correction():
    hub = ConversationHub(clock=lambda: datetime(2026, 12, 2, tzinfo=UTC))
    initial = settle(hub, request(hub, "start", question=PLAN))
    prior = next(item for item in initial["claims"] if item["subject"] == "方案乙")
    after = request(hub, "turn", initial, text="方案乙本月要用两天年假。")
    [draft] = [item for item in after["claims"] if item["status"] == "PROVISIONAL"]
    assert draft["prior_ids"] == [prior["id"]] and after["analysis"] is None
    review = request(hub, "confirm", after, accept_context=True)
    assert [row["status"] for row in review["analysis"]["feasibility"]] == ["ACCEPT", "UNRESOLVED"]
    verified = request(hub, "confirm", review, corrections=[{"claim_id": draft["id"], "supersedes": prior["id"]}])
    assert [row["status"] for row in verified["analysis"]["feasibility"]] == ["ACCEPT", "ACCEPT"]
    rows = {item["id"]: item for item in verified["claims"]}
    assert rows[prior["id"]]["status"] == "SUPERSEDED" and rows[draft["id"]]["supersedes"] == prior["id"]


def test_cached_pool_feasibility_expires_before_select_plan_or_save(tmp_path):
    now = datetime(2026, 12, 31, 23, 59, tzinfo=UTC)
    records = DecisionRecords(tmp_path)
    hub = ConversationHub(records=records, clock=lambda: now)
    view = settle(hub, request(hub, "start", question=PLAN))
    option_id = view["options"][0]["id"]
    view = request(hub, "select", view, option_id=option_id, confirmed=True)
    epoch = records.grant()["epoch"]
    now = datetime(2027, 1, 1, tzinfo=UTC)
    with pytest.raises(ValueError, match="时点已变化"):
        request(hub, "select", view, option_id=option_id, confirmed=True)
    with pytest.raises(ValueError, match="时点已变化"):
        request(hub, "plan", view, option_id=option_id, trigger="核对年假余量", confirmed=True)
    with pytest.raises(ValueError, match="时点已变化"):
        request(hub, "save", view, epoch=epoch, save_confirmed=True)
    assert records.list(epoch) == []
    refreshed = request(hub, "stop_schedule_tracking", view)
    assert refreshed["analysis"] is None and refreshed["state"]["constraints"] == []


def test_out_of_range_capacity_is_retained_for_review_without_aborting_ingest():
    hub = ConversationHub(clock=lambda: datetime(2026, 12, 2, tzinfo=UTC))
    question = MATTER.replace("只有两公斤", "只有1000000000000公斤")
    start = request(hub, "start", question=question)
    assert not any(c["kind"] == "resource_capacity" for c in start["claims"])
    final = settle(hub, start)
    assert not final["state"]["constraints"] and final["analysis"] is None
    assert any("1000000000000" in row["source"] for row in final["semantic"]["blocking_obligations"])
    updated = settle(hub, request(hub, "turn", final, text="本周我只有两公斤木料。"))
    assert [row["status"] for row in updated["analysis"]["feasibility"]] == ["ACCEPT", "REJECT"]


def test_out_of_range_demand_keeps_its_option_unknown():
    hub = ConversationHub(clock=lambda: datetime(2026, 12, 2, tzinfo=UTC))
    question = MATTER.replace("需要五百克", "需要1000000000000公斤")
    final = settle(hub, request(hub, "start", question=question))
    assert [row["status"] for row in final["analysis"]["feasibility"]] == ["UNRESOLVED", "REJECT"]


def test_out_of_range_new_demand_suspends_the_old_value_until_reconfirmed():
    hub = ConversationHub(clock=lambda: datetime(2026, 12, 2, tzinfo=UTC))
    initial = settle(hub, request(hub, "start", question=MATTER))
    assert [row["status"] for row in initial["analysis"]["feasibility"]] == ["ACCEPT", "REJECT"]
    raw = "方案甲本周需要1000000000000公斤木料。"
    added = settle(hub, request(hub, "turn", initial, text=raw))
    assert [row["status"] for row in added["analysis"]["feasibility"]] == ["UNRESOLVED", "REJECT"]
    fixed = settle(hub, request(hub, "turn", added, text="方案甲本周需要五百克木料。"))
    assert [row["status"] for row in fixed["analysis"]["feasibility"]] == ["ACCEPT", "REJECT"]


def test_capacity_and_demands_can_use_two_adjacent_source_revisions():
    hub = ConversationHub(clock=lambda: datetime(2026, 12, 2, tzinfo=UTC))
    initial = request(hub, "start", question=OPTIONS + "本月我只有三天年假。")
    assert not initial["claims"]
    raw = "方案甲本月要用两天年假。方案乙本月要用四天年假。"
    pending = request(hub, "turn", initial, text=raw)
    assert [(item["kind"], item["source_revision"]) for item in pending["claims"]] == [
        ("resource_capacity", initial["revision"]),
        ("resource_demand", pending["revision"]),
        ("resource_demand", pending["revision"]),
    ]
    assert pending["analysis"] is None
    confirmed = settle(hub, pending)
    assert [row["status"] for row in confirmed["analysis"]["feasibility"]] == ["ACCEPT", "REJECT"]


@pytest.mark.parametrize(("first", "second"), [
    (OPTIONS + "本月我只有三天年假。",
     "我撤回刚才的年假额度。方案甲本月要用两天年假。方案乙本月要用四天年假。"),
    (OPTIONS + "本月我只有三天年假。",
     "上条年假额度只是例子。方案甲本月要用两天年假。方案乙本月要用四天年假。"),
    (OPTIONS + "本月我只有三天年假。",
     "上条年假额度是同事报的，别用。方案甲本月要用两天年假。方案乙本月要用四天年假。"),
    (OPTIONS + "方案甲本月要用两天年假。方案乙本月要用四天年假。",
     "刚才的两个需求是例子。本月我只有三天年假。"),
])
def test_cross_turn_qualification_prevents_admission_of_earlier_resource_sources(first, second):
    hub = ConversationHub(clock=lambda: datetime(2026, 12, 2, tzinfo=UTC))
    initial = request(hub, "start", question=first)
    pending = request(hub, "turn", initial, text=second)
    assert not pending["claims"] and pending["analysis"] is None


def test_retracting_an_active_pool_stops_its_use_until_source_grounded_withdrawal():
    hub = ConversationHub(clock=lambda: datetime(2026, 12, 2, tzinfo=UTC))
    current = settle(hub, request(hub, "start", question=PLAN))
    cap = next(c for c in current["claims"] if c["kind"] == "resource_capacity")
    pending = request(hub, "turn", current, text="我撤回刚才的年假额度。")
    [edit] = pending["semantic"]["turns"][-1]["edits"]
    assert edit["prior_claim_ids"] == [cap["id"]] and edit["requires"] == "withdraw_evidence"
    checked = request(hub, "confirm", pending, accept_context=True)
    assert checked["analysis"] is None and not checked["state"]["constraints"]
    final = request(hub, "withdraw_evidence", checked, claim_ids=[cap["id"]], confirmed=True)
    assert next(c for c in final["claims"] if c["id"] == cap["id"])["status"] == "WITHDRAWN"
    assert not final["state"]["constraints"]


def test_confirmed_fresh_window_replaces_expired_input_for_calculation_without_retiring_its_source():
    now = datetime(2026, 12, 31, tzinfo=UTC)
    hub = ConversationHub(clock=lambda: now)
    december = settle(hub, request(hub, "start", question=PLAN))
    assert december["analysis"] is not None
    now = datetime(2027, 1, 1, tzinfo=UTC)
    january_text = PLAN.removeprefix(OPTIONS).replace("只有三天", "只有五天")
    january = settle(hub, request(hub, "turn", december, text=january_text))
    [cap] = january["state"]["constraints"]
    assert cap["horizon"] == "2027-01-01/2027-02-01" and cap["threshold"] == "5"
    assert [row["status"] for row in january["analysis"]["feasibility"]] == ["ACCEPT", "ACCEPT"]
    assert all(item["status"] == "USER_CONFIRMED" for item in january["claims"])


def test_exact_restatements_keep_the_confirmed_quantity_usable():
    hub = ConversationHub(clock=lambda: datetime(2026, 12, 2, tzinfo=UTC))
    initial = settle(hub, request(hub, "start", question=PLAN))
    raw = "本月本人仅有三天年假。方案乙本月需要四天年假。"
    reviewed = settle(hub, request(hub, "turn", initial, text=raw))
    assert [row["status"] for row in reviewed["analysis"]["feasibility"]] == ["ACCEPT", "REJECT"]


@pytest.mark.parametrize("conflicting", [False, True])
def test_confirmed_new_window_does_not_keep_provisional_or_conflicting_old_cap_blockers(conflicting):
    now = datetime(2026, 12, 31, tzinfo=UTC)
    hub = ConversationHub(clock=lambda: now)
    old_text = PLAN.replace("只有三天年假。", "只有三天年假。本月我只有四天年假。") if conflicting else PLAN
    old = request(hub, "start", question=old_text)
    if conflicting:
        old = settle(hub, old)
    now = datetime(2027, 1, 1, tzinfo=UTC)
    new_text = PLAN.removeprefix(OPTIONS).replace("只有三天", "只有五天")
    draft = request(hub, "turn", old, text=new_text)
    final = request(hub, "confirm", draft, accept_context=True,
                    claim_ids=[item["id"] for item in draft["claims"] if item["source_revision"] == draft["revision"]],
                    option_ids=[item["id"] for item in draft["options"]])
    assert [row["status"] for row in final["analysis"]["feasibility"]] == ["ACCEPT", "ACCEPT"]
