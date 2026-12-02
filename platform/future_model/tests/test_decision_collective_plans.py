from copy import deepcopy
from datetime import UTC, datetime
from fractions import Fraction

import pytest

from psychohistory.decision_conversation import ConversationHub
from psychohistory.decision_conversation_api import invoke
from psychohistory.decision_evidence import ClaimInput
from psychohistory.decision_language import interpret
from psychohistory.decision_parser_registry import RawTurn
from psychohistory.decision_records import DecisionRecords
from psychohistory.decision_resource_pools import resource_pool_drafts
from psychohistory.decision_semantics import source_anchor


CHOICE = "我想在「方案甲」和「方案乙」之间选一个。"
LEAVE = ("两家老人要照顾。本月我只有十天假。" + CHOICE
         + "方案甲本月每家预留三天假。方案乙本月每家预留六天假。")
MATERIAL = ("两处展厅要布置。本周我只有两公斤木料。" + CHOICE
            + "方案甲本周每处分配六百克木料。方案乙本周每处分配1.1公斤木料。")
GATE = "c028_interval_feasibility@1.0.0"


def request(hub, operation, view=None, **body):
    if view:
        body.update({key: view[key] for key in ("session_id", "session_instance", "revision")})
    return invoke(hub, operation, body, release=True)


def confirm(hub, view):
    return request(hub, "confirm", view, accept_context=True,
                   claim_ids=[item["id"] for item in view["claims"] if item["status"] == "PROVISIONAL"],
                   option_ids=[item["id"] for item in view["options"]])


@pytest.mark.parametrize(("question", "unit", "limit", "demand"), [
    (LEAVE, "day", 10, (6, 12)),
    (MATERIAL, "gram", 2000, (1200, 2200)),
])
def test_collective_alternatives_screen_exact_aggregate_after_source_confirmation(question, unit, limit, demand, tmp_path):
    records = DecisionRecords(tmp_path)
    hub = ConversationHub(records=records, clock=lambda: datetime(2026, 12, 2, tzinfo=UTC))
    start = request(hub, "start", question=question)
    assert start["analysis"] is None and not start["state"]["constraints"]
    demands = [item for item in start["claims"] if item["kind"] == "resource_demand"]
    assert len(demands) == 2 and all(row["status"] == "PROVISIONAL" for row in demands)
    for claim, total in zip(demands, demand, strict=True):
        proof = claim["metadata"]["distribution"]
        assert proof["count"] == 2 and 2 * Fraction(proof["per_recipient"]) == Fraction(claim["value"]) == total
        anchor = proof["group"]["anchor"]
        assert question[anchor["span"]["start"]:anchor["span"]["end"]] == anchor["source"]
        per = proof["quantity"]
        assert question[per["span"]["start"]:per["span"]["end"]] == per["source"]
    view = confirm(hub, start)
    [bound] = view["state"]["constraints"]
    assert (bound["operator"], bound["unit"], Fraction(bound["threshold"])) == ("<=", unit, limit)
    assert [row["status"] for row in view["analysis"]["feasibility"]] == ["ACCEPT", "REJECT"]
    [receipt] = [item for item in view["analysis"]["calculation_evidence"]["methods"] if item["method"] == GATE]
    assert [row["status"] for row in receipt["checks"]] == ["CERTAIN_PASS", "CERTAIN_FAIL"]
    epoch = records.grant()["epoch"]
    record = request(hub, "save", view, epoch=epoch, save_confirmed=True)
    [fresh] = DecisionRecords(tmp_path).get(epoch, record["decision_id"])["snapshots"]
    proofs = [row["metadata"]["distribution"] for row in fresh["analysis"]["conversation"]["evidence_history"]
              if row["kind"] == "resource_demand"]
    assert proofs == [row["metadata"]["distribution"] for row in demands]


@pytest.mark.parametrize("replacement", [
    "方案甲本周每家预留三天假",
    "方案甲本月每家预留三天调休",
    "方案甲本月每组预留三天假",
])
def test_collective_option_without_same_resource_scope_remains_unresolved(replacement):
    hub = ConversationHub(clock=lambda: datetime(2026, 12, 2, tzinfo=UTC))
    question = LEAVE.replace("方案甲本月每家预留三天假", replacement)
    view = confirm(hub, request(hub, "start", question=question))
    assert [row["status"] for row in view["analysis"]["feasibility"]] == ["UNRESOLVED", "REJECT"]


def test_report_about_both_aggregate_demands_cannot_activate_an_empty_gate():
    hub = ConversationHub(clock=lambda: datetime(2026, 12, 2, tzinfo=UTC))
    start = request(hub, "start", question=LEAVE + "上面两条分配只是会计的示例。")
    assert not any(row["kind"] == "resource_demand" for row in start["claims"])
    assert confirm(hub, start)["analysis"] is None


@pytest.mark.parametrize("fragment", ["要照顾。", "十天假。", "之间选一个。"])
@pytest.mark.parametrize("ending", ["？", "！？", "?!"])
def test_questioning_a_required_source_prevents_an_empty_gate(fragment, ending):
    hub = ConversationHub(clock=lambda: datetime(2026, 12, 2, tzinfo=UTC))
    draft = request(hub, "start", question=LEAVE.replace(fragment, fragment[:-1] + ending, 1))
    assert not any(row["kind"] == "resource_demand" for row in draft["claims"])
    assert confirm(hub, draft)["analysis"] is None


@pytest.mark.parametrize("ending", ["！？", "?!"])
def test_questioning_one_plan_quantity_with_compound_punctuation_preserves_the_other(ending):
    hub = ConversationHub(clock=lambda: datetime(2026, 12, 2, tzinfo=UTC))
    draft = request(hub, "start", question=LEAVE.replace("三天假。", "三天假" + ending))
    view = confirm(hub, draft)
    assert [row["status"] for row in view["analysis"]["feasibility"]] == ["UNRESOLVED", "REJECT"]


@pytest.mark.parametrize("recipient", [
    "两家医院中的一名老人需要照顾", "两家医院的两百名老人要照顾", "两家据传的老人要照顾",
])
def test_count_of_institutions_or_hearsay_does_not_set_recipient_count(recipient):
    hub = ConversationHub(clock=lambda: datetime(2026, 12, 2, tzinfo=UTC))
    draft = request(hub, "start", question=LEAVE.replace("两家老人要照顾", recipient))
    assert not any(row["kind"] == "resource_demand" for row in draft["claims"])


def test_partial_collective_restatement_cannot_reuse_the_older_aggregate():
    hub = ConversationHub(clock=lambda: datetime(2026, 12, 2, tzinfo=UTC))
    first = confirm(hub, request(hub, "start", question=LEAVE))
    assert [row["status"] for row in first["analysis"]["feasibility"]] == ["ACCEPT", "REJECT"]
    restatement = LEAVE.replace("方案甲本月每家预留三天假", "方案甲本月每家预留三天调休")
    draft = request(hub, "turn", first, text=restatement)
    view = confirm(hub, draft)
    assert [row["status"] for row in view["analysis"]["feasibility"]] == ["UNRESOLVED", "REJECT"]


@pytest.mark.parametrize(("update", "status"), [
    ("方案甲本月每家预留六天假。", "UNRESOLVED"),
    ("方案甲本月每家预留三天假。", "ACCEPT"),
    ("方案甲本月每家预留六天假？", "ACCEPT"),
    ("方案甲本周每家预留六天假。", "ACCEPT"),
    ("会计说方案甲本月每家预留六天假。", "ACCEPT"),
])
def test_standalone_source_change_only_suspends_the_matching_asserted_aggregate(update, status):
    hub = ConversationHub(clock=lambda: datetime(2026, 12, 2, tzinfo=UTC))
    first = confirm(hub, request(hub, "start", question=LEAVE))
    draft = request(hub, "turn", first, text=update)
    view = request(hub, "confirm", draft, accept_context=True)
    assert [row["status"] for row in view["analysis"]["feasibility"]] == [status, "REJECT"]


def test_recipient_count_change_pauses_previous_aggregates_until_exact_new_proofs():
    hub = ConversationHub(clock=lambda: datetime(2026, 12, 2, tzinfo=UTC))
    question = LEAVE.replace("每家预留三天", "每家预留四天")
    first = confirm(hub, request(hub, "start", question=question))
    assert [row["status"] for row in first["analysis"]["feasibility"]] == ["ACCEPT", "REJECT"]
    originals = {row["subject"]: row for row in first["claims"] if row["kind"] == "resource_demand"}
    new_count = request(hub, "turn", first, text="三家老人要照顾。")
    held = request(hub, "confirm", new_count, accept_context=True)
    assert held["analysis"] is None or all(row["status"] == "UNRESOLVED" for row in held["analysis"]["feasibility"])
    request_body = question.replace("两家老人", "三家老人", 1)
    pending = request(hub, "turn", held, text=request_body)
    updated = [row for row in pending["claims"] if row["kind"] == "resource_demand" and row["status"] == "PROVISIONAL"]
    assert [row["value"] for row in updated] == ["12", "18"]
    capacity = [row["id"] for row in pending["claims"] if row["kind"] == "resource_capacity" and row["status"] == "PROVISIONAL"]
    result = request(hub, "confirm", pending, accept_context=True, claim_ids=capacity,
                     corrections=[{"claim_id": row["id"], "supersedes": originals[row["subject"]]["id"]} for row in updated])
    assert [row["status"] for row in result["analysis"]["feasibility"]] == ["REJECT", "REJECT"]


def test_distribution_rejects_a_forged_product_with_valid_source_anchors():
    hub = ConversationHub(clock=lambda: datetime(2026, 12, 2, tzinfo=UTC))
    draft = request(hub, "start", question=LEAVE)
    original = next(row for row in draft["claims"] if row["kind"] == "resource_demand")
    input_row = {key: deepcopy(original[key]) for key in ("field", "subject", "value", "unit", "source", "metadata")}
    input_row.update(kind="fact", role="resource_demand")
    input_row["value"] = "8"
    input_row["metadata"]["distribution"]["per_recipient"] = "4"
    with pytest.raises(ValueError, match="count times"):
        ClaimInput.model_validate(input_row)


@pytest.mark.parametrize(("anchor_name", "unrelated_text", "new_value"), [
    ("count_anchor", "六", "18"),
    ("quantity", "二天", "4"),
])
def test_distribution_rejects_an_exact_anchor_at_the_wrong_numeric_slot(anchor_name, unrelated_text, new_value):
    hub = ConversationHub(clock=lambda: datetime(2026, 12, 2, tzinfo=UTC))
    raw = LEAVE.replace("两家老人", "两家住六号的老人").replace("方案甲", "甲方二天方案")
    draft = request(hub, "start", question=raw)
    original = next(row for row in draft["claims"] if row["subject"] == "甲方二天方案" and row["kind"] == "resource_demand")
    input_row = {key: deepcopy(original[key]) for key in ("field", "subject", "value", "unit", "source", "metadata")}
    input_row.update(kind="fact", role="resource_demand", value=new_value)
    distribution = input_row["metadata"]["distribution"]
    offset = raw.index(unrelated_text, raw.index(original["source"])) if anchor_name == "quantity" else raw.index(unrelated_text)
    distribution[anchor_name] = source_anchor(unrelated_text, offset, distribution["group"]["raw_sha256"])
    distribution.update({"count": 6} if anchor_name == "count_anchor" else {"per_recipient": "2"})
    with pytest.raises(ValueError, match="separate exact recipient and per-recipient sources"):
        ClaimInput.model_validate(input_row)


def test_resource_draft_checks_each_distribution_anchor_against_the_original_turn():
    reading = interpret(LEAVE, compose=True)
    turn = reading["semantic"]
    turn["raw_turn"] = RawTurn(LEAVE, "test-session", 1, 0, 1).describe()
    frame = next(frame for frame in turn["frames"] if frame["subject"] == "方案甲")
    demand = frame["resource_demand"]
    distribution = demand["distribution"]
    digest = turn["raw_turn"]["raw_sha256"]
    for key, source in (("group", "三家老人要照顾"), ("count_anchor", "三")):
        distribution[key] = source_anchor(source, distribution[key]["span"]["start"], digest)
    distribution["count"] = 3
    demand["amount"].update(lower="9", upper="9")
    _, drafts = resource_pool_drafts(LEAVE, turn, [{"label": name} for name in reading["options"]], (),
                                    datetime(2026, 12, 2, tzinfo=UTC).date(),
                                    {"source_identity": "current_user", "channel": "user_self_report"})
    assert [claim["subject"] for claim in drafts if claim["role"] == "resource_demand"] == ["方案乙"]
