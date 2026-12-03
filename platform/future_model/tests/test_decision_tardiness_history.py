from copy import deepcopy
from datetime import UTC, datetime
from decimal import Decimal
from hashlib import sha256
import json

import pytest

from psychohistory.decision_conversation import ConversationHub
from psychohistory.decision_conversation_api import invoke


S08_PRIOR = "上个月选择了骑车上班，实际有三天迟到。坐公交会怎样我不知道。"
S08_CHANGE = "记录更正一下，实际是两天迟到。"
NOW = datetime(2026, 11, 29, 12, tzinfo=UTC)


def request(hub, operation, view=None, **body):
    if view:
        body.update({key: view[key] for key in ("session_id", "session_instance", "revision")})
    return invoke(hub, operation, body, release=True)


def latest(view):
    return view["semantic"]["turns"][-1]


def check_anchor(anchor, text, expected):
    start, end = anchor["span"]["start"], anchor["span"]["end"]
    assert anchor["source"] == text[start:end] == expected
    digest = sha256(text.encode()).hexdigest()
    assert anchor["id"] == sha256(f"{digest}:{start}:{end}".encode()).hexdigest()[:24]


def test_one_source_turn_has_one_calendar_reference_across_temporal_metrics(tmp_path):
    from psychohistory.decision_calendar_audit import check_calendar_sources
    from psychohistory.decision_records import DecisionRecords

    midnight = datetime(2026, 12, 1, tzinfo=UTC)
    before_midnight = datetime(2026, 11, 30, 23, 59, 59, 999999, tzinfo=UTC)
    stamps = iter(())
    records = DecisionRecords(tmp_path / "calendar-provenance")
    hub = ConversationHub(clock=lambda: next(stamps, midnight), records=records)
    question = ("我想在「方案甲」和「方案乙」之间选一个。"
                "方案甲费用200元。方案乙费用300元。我的预算不能超过250元。")
    context = request(hub, "start", question=question)
    stamps = iter((before_midnight,))
    first = request(hub, "turn", context, text="上个月选择了骑车上班，实际有三天迟到。"
                    "方案甲本月预算是300元。方案乙本月预算是340元。")
    [observation] = latest(first)["historical_tardiness_observations"]
    budgets = [c for c in first["claims"] if c["field"] == "historical_budget"]
    assert observation["month"] == "2026-10" and len(budgets) == 2
    assert [c["metadata"]["history"]["keys"][0]["period"] for c in budgets] == ["2026-11", "2026-11"]
    expected = {"basis": "SERVICE_UTC_DATE", "day": "2026-11-30", "source_revision": first["revision"]}
    assert latest(first)["calendar_reference"] == expected
    assert all(c["metadata"]["calendar_reference"] == expected for c in budgets)
    review = request(hub, "confirm_tardiness_observation", first, candidate_id=observation["observation"]["id"],
                     source_revision=observation["source_revision"], confirmed=True)
    [earlier] = [c for c in review["claims"] if c["field"] == "open_quantity:迟到天数"]
    assert earlier["metadata"]["calendar_reference"] == expected

    revised = request(hub, "turn", review, text=S08_CHANGE)
    current = latest(revised)["historical_tardiness_revision"]["current"]
    newer = {"basis": "SERVICE_UTC_DATE", "day": "2026-12-01", "source_revision": revised["revision"]}
    assert latest(revised)["calendar_reference"] == newer
    updated = request(hub, "confirm_tardiness_observation", revised, candidate_id=current["observation"]["id"],
                      source_revision=current["source_revision"], prior_claim_id=earlier["id"], confirmed=True)
    old, new = [c for c in updated["claims"] if c["field"] == "open_quantity:迟到天数"]
    assert old["status"] == "SUPERSEDED" and new["supersedes"] == old["id"]
    assert (old["subject"], new["subject"]) == ("2026-10骑车上班",) * 2
    assert (old["metadata"]["calendar_reference"], new["metadata"]["calendar_reference"]) == (expected, newer)

    relation = ("如果方案甲2026年11月预算超过250元，那么方案乙2026年11月预算不得超过350元。")
    prepared = request(hub, "turn", updated, text=relation)
    checked = request(hub, "confirm", prepared, accept_context=True,
                      claim_ids=[c["id"] for c in prepared["claims"] if c["status"] == "PROVISIONAL"],
                      option_ids=[o["id"] for o in prepared["options"]])
    [result] = checked["historical_rules"]
    assert result["status"] == "PASS" and result["applicability"] == "HISTORICAL_ONLY"
    epoch = records.grant()["epoch"]
    saved = request(hub, "save", checked, epoch=epoch, save_confirmed=True)
    [snapshot] = DecisionRecords(records.root).get(epoch, saved["decision_id"])["snapshots"]
    audit = {c["id"]: c for c in snapshot["analysis"]["conversation"]["evidence_history"]}
    assert audit[old["id"]]["metadata"]["calendar_reference"] == expected
    assert audit[new["id"]]["metadata"]["calendar_reference"] == newer

    backup = records.export(epoch)
    assert backup["backup_version"] == "1.10.0"
    exported = json.loads(backup["payload"])
    [exported_record] = exported["decisions"]
    [exported_snapshot] = exported_record["snapshots"]
    assert exported["coverage"]["calendar_sources"] is True
    archived = exported_snapshot["calendar_sources"]
    assert archived["authority"] == "NONE"
    assert len(archived["entries"]) == 5
    contradictory = deepcopy(archived)
    for entry in contradictory["entries"]:
        if entry["source_revision"] == first["revision"]:
            entry["calendar_reference"]["day"] = "2026-12-01"
    with pytest.raises(ValueError, match="original (date|calendar date)"):
        check_calendar_sources(contradictory, exported_snapshot["tardiness_history"])
    missing = {**archived, "entries": [item for item in archived["entries"] if item["id"] != old["id"]]}
    with pytest.raises(ValueError, match="retained relative observation"):
        check_calendar_sources(missing, exported_snapshot["tardiness_history"])
    broken = {**backup, "payload": backup["payload"].replace("2026-11-30", "2026-11-29")}
    assert not records.restore(epoch, broken)["eligible"]
    withdrawn = request(hub, "withdraw_evidence", checked, claim_ids=[new["id"]], confirmed=True)
    assert [item["status"] for item in withdrawn["analysis"]["feasibility"]] == ["ACCEPT", "REJECT"]
    again = request(hub, "save", withdrawn, epoch=epoch, save_confirmed=True)
    assert again["revision"] == 2
    assert not records.restore(epoch, backup)["eligible"]
    current_backup = records.export(epoch)
    db = records.root / "records.sqlite3"
    db.rename(tmp_path / "saved-before-calendar-restore.sqlite3")
    cold = DecisionRecords(records.root)
    assert cold.restore(epoch, current_backup)["eligible"] and not db.exists()
    assert cold.restore(epoch, current_backup, confirm=True)["decision_count"] == 1
    assert cold.restore(epoch, current_backup, confirm=True)["decision_count"] == 0
    restored, last = cold.get(epoch, saved["decision_id"])["snapshots"]
    assert all(item["analysis_status"] == "RECOMPUTE_REQUIRED" and item["analysis"] is None for item in (restored, last))
    assert restored["calendar_sources"] == archived
    final_entry = next(item for item in last["calendar_sources"]["entries"] if item["id"] == new["id"])
    assert (final_entry["status"], final_entry["calendar_reference"]) == ("WITHDRAWN", newer)
    assert cold.saved_open_quantity(epoch, saved["decision_id"], "2026-10骑车上班", "open_quantity:迟到天数")["values"] == []
    rows = {item["id"]: item for item in archived["entries"]}
    assert rows[old["id"]]["calendar_reference"] == expected and rows[new["id"]]["calendar_reference"] == newer
    [rule] = [item for item in rows.values() if item["field"] == "historical_condition"]
    budget_values = {(item["binding"]["keys"][0]["option_id"], item["binding"]["keys"][0]["period"]): Decimal(item["value"])
                     for item in rows.values() if item["field"] == "historical_budget"}
    antecedent, consequence = (budget_values[key["option_id"], key["period"]] for key in rule["binding"]["keys"])
    lower, upper = map(Decimal, rule["binding"]["thresholds"])
    assert antecedent > lower and consequence <= upper


def test_calendar_archive_does_not_treat_an_option_name_as_a_relative_month():
    from psychohistory.decision_calendar_audit import calendar_sources

    hub = ConversationHub(clock=lambda: NOW)
    label = "看本月预算的方案"
    start = request(hub, "start", question=f"我想在「{label}」和「方案乙」之间选一个。")
    view = request(hub, "turn", start, text=f"{label}2026年11月预算是300元。")
    [budget] = [entry for entry in view["claims"] if entry["field"] == "historical_budget"]
    assert budget["metadata"]["history"]["keys"][0]["period"] == "2026-11"
    assert "month_sources" not in budget["metadata"]["history"]
    assert calendar_sources({"conversation": {"evidence_history": [budget]}}) is None


@pytest.mark.parametrize("qualification", ["不要把它用于全月。", "这个数字不能确认。", "这条记录不准。"])
def test_calendar_budget_mixed_with_caveated_late_arrival_does_not_confirm_it(qualification):
    hub = ConversationHub(clock=lambda: NOW)
    start = request(hub, "start", question="我想在「方案甲」和「方案乙」之间选一个。")
    seen = request(hub, "turn", start, text=S08_PRIOR.split("。")[0] + "。" + qualification + "方案甲本月预算是300元。")
    assert not seen["semantic"].get("pending_tardiness_confirmations")
    assert [row["value"] for row in seen["claims"] if row["field"] == "historical_budget"] == ["300"]


@pytest.mark.parametrize("text", [
    "方案甲本月预算是300元？", "「示例。方案甲本月预算是300元。以上是例子」",
    "馆员说。方案甲本月预算是300元。", "方案甲本月预算是300元。这只是个例子。",
    "如果下雨；方案甲本月预算是300元。", "方案甲本月预算是300元。对吗？",
    "方案甲本月预算是300元。这只是示例，后面再决定。",
    "方案甲本月预算是300元。这笔预算不准。", "方案甲本月预算是300元。这个预算暂时作废。",
    "方案甲本月预算是300元。这个数字不能确认。", "方案甲本月预算是300元。这笔预算无法核实。",
])
def test_calendar_budget_requires_an_asserted_complete_source(text):
    hub = ConversationHub(clock=lambda: NOW)
    start = request(hub, "start", question="我想在「方案甲」和「方案乙」之间选一个。")
    seen = request(hub, "turn", start, text=text)
    assert not any(row["field"] == "historical_budget" for row in seen["claims"])


def test_public_s08_locates_the_past_selected_mode_and_observed_days():
    hub = ConversationHub(clock=lambda: NOW)
    before = request(hub, "start", question=S08_PRIOR)
    [prior] = latest(before)["historical_tardiness_observations"]
    after = request(hub, "turn", before, text=S08_CHANGE)
    correction = latest(after)["historical_tardiness_revision"]
    assert correction["outcome"] == "PRIOR_SCOPE_REVIEW" and correction["authority"] == "NONE"
    assert correction["prior"] == prior and correction["current"]["value"] == "2"
    assert (prior["month"], prior["mode"], prior["value"], prior["measure"]) == ("2026-10", "BICYCLE", "3", "LATE_DAYS")
    assert prior["source_revision"] == before["revision"]
    assert correction["source_revision"] == after["revision"]
    check_anchor(prior["period"], S08_PRIOR, "上个月")
    check_anchor(prior["selected_mode"], S08_PRIOR, "骑车上班")
    check_anchor(prior["observation"], S08_PRIOR, "实际有三天迟到")
    check_anchor(correction["current"]["amount"], S08_CHANGE, "两")
    check_anchor(correction["notice"], S08_CHANGE, "记录更正一下")
    old, revised = after["claims"]
    assert [claim["status"] for claim in (old, revised)] == ["REVIEW_REQUIRED", "REVIEW_REQUIRED"]
    assert revised["prior_ids"] == [old["id"]] and not after["analysis"]
    ref = sha256(correction["current"]["observation"]["id"].encode()).hexdigest()[:32]
    with pytest.raises(ValueError, match="仅可核对本会话中显示的项目"):
        request(hub, "confirm", after, claim_ids=[ref])
    ack = request(hub, "turn", after, text="对。")
    assert [(item["id"], item["status"], item["confirmed_at"]) for item in ack["claims"]] == [
        (old["id"], "OBSOLETE", None), (revised["id"], "OBSOLETE", None),
    ]
    assert "historical_tardiness_revision" not in latest(ack) and not ack["analysis"]
    with pytest.raises(ValueError, match="此会话已更新"):
        request(hub, "confirm", after, claim_ids=[ref])


@pytest.mark.parametrize(("report", "reason"), [
    ("记录更正一下，实际是迟到两天。", "MEASURE_MISMATCH"),
    ("记录更正一下，实际是迟到两分钟。", "MEASURE_MISMATCH"),
    ("记录更正一下，实际是迟到两次。", "MEASURE_MISMATCH"),
    ("记录更正一下，实际是两次迟到。", "MEASURE_MISMATCH"),
    ("记录更正一下，实际有三十二天迟到。", "INVALID_DAY_COUNT"),
    ("记录更正一下，实际是两天迟到吗？", "SOURCE_REVIEW"),
    ("朋友说，记录更正一下，实际是两天迟到。", "SOURCE_REVIEW"),
    ("小林说他核过签到表，记录更正一下，实际是两天迟到。", "SOURCE_REVIEW"),
    ("记录更正一下，实际是两天迟到。这条记录更正是朋友说的。", "SOURCE_REVIEW"),
    ("记录更正一下，实际是两天迟到。这只是估计。", "SOURCE_REVIEW"),
    ("记录更正一下，实际是两天迟到，还没核实。", "SOURCE_REVIEW"),
    ("如果核对过了，记录更正一下，实际是两天迟到。", "SOURCE_REVIEW"),
    ("如果刚才核对过了，记录更正一下，实际是两天迟到。", "SOURCE_REVIEW"),
    ("如果公交站就近有签到表，记录更正一下，实际是两天迟到。", "SOURCE_REVIEW"),
    ("记录更正一下，实际是两天迟到；前提是同事核对。", "SOURCE_REVIEW"),
    ("纠正上个月坐公交上班的实际记录，有两天迟到。", "NO_EXACT_PRIOR"),
    ("选择了坐公交上班。记录更正一下，实际是两天迟到。", "CONFLICTING_CURRENT_SCOPE"),
    ("2024年二月选择了骑车上班。记录更正一下，实际是两天迟到。", "CONFLICTING_CURRENT_SCOPE"),
    ("更正2026年十点零月骑车上班的记录，有两天迟到。", "INVALID_PERIOD"),
    ("更正2026年10.0月骑车上班的记录，有两天迟到。", "INVALID_PERIOD"),
])
def test_unqualified_revisions_keep_the_prior_fact_untouched(report, reason):
    hub = ConversationHub(clock=lambda: NOW)
    before = request(hub, "start", question=S08_PRIOR)
    after = request(hub, "turn", before, text=report)
    review = latest(after)["historical_tardiness_revision"]
    assert review["outcome"] == reason and review["prior"] is None
    assert review["authority"] == "NONE" and not after["claims"]


def test_explicit_period_and_selected_mode_can_resolve_competing_observations():
    hub = ConversationHub(clock=lambda: NOW)
    text = "上个月选择了骑车上班，实际有三天迟到。上个月选择了坐公交上班，实际有三天迟到。"
    before = request(hub, "start", question=text)
    after = request(hub, "turn", before, text=S08_CHANGE)
    assert latest(after)["historical_tardiness_revision"]["outcome"] == "AMBIGUOUS_PRIOR"

    other = request(hub, "start", question=text)
    report = "纠正上个月骑车上班的实际记录，有两天迟到。"
    after = request(hub, "turn", other, text=report)
    correction = latest(after)["historical_tardiness_revision"]
    assert correction["outcome"] == "EXACT_SCOPE_REVISION"
    assert (correction["prior"]["mode"], correction["prior"]["value"]) == ("BICYCLE", "3")
    check_anchor(correction["current"]["period"], report, "上个月")


def test_relative_month_is_frozen_at_its_own_source_turn():
    current = NOW
    hub = ConversationHub(clock=lambda: current)
    before = request(hub, "start", question=S08_PRIOR)
    current = datetime(2026, 12, 1, 12, tzinfo=UTC)
    after = request(hub, "turn", before, text="纠正上个月骑车上班的实际记录，有两天迟到。")
    review = latest(after)["historical_tardiness_revision"]
    assert review["outcome"] == "NO_EXACT_PRIOR" and review["current"]["month"] == "2026-11"
    assert latest(before)["historical_tardiness_observations"][0]["month"] == "2026-10"


def test_current_month_tardiness_cannot_exceed_elapsed_days():
    hub = ConversationHub(clock=lambda: NOW)
    before = request(hub, "start", question="本月骑车上班，实际有三天迟到。")
    after = request(hub, "turn", before, text="记录更正一下，实际有三十天迟到。")
    assert latest(after)["historical_tardiness_revision"]["outcome"] == "INVALID_DAY_COUNT"


def test_historical_correction_preserves_an_independent_budget():
    hub = ConversationHub(clock=lambda: NOW)
    before = request(hub, "start", question=S08_PRIOR)
    after = request(hub, "turn", before, text=S08_CHANGE + "预算最多六百元。")
    assert latest(after)["historical_tardiness_revision"]["outcome"] == "PRIOR_SCOPE_REVIEW"
    [budget] = after["claims"]
    confirmed = request(hub, "confirm", after, claim_ids=[budget["id"]])
    assert [(item["field"], item["value"], item["status"]) for item in confirmed["claims"]] == [
        ("cost_max", "600", "USER_CONFIRMED"),
    ]


def test_hypothetical_prior_and_conflicting_tardiness_notices_do_not_bind():
    hub = ConversationHub(clock=lambda: NOW)
    uncertain = request(hub, "start", question="上个月选择了骑车上班，实际有三天迟到，只是假设。")
    after = request(hub, "turn", uncertain, text=S08_CHANGE)
    assert latest(after)["historical_tardiness_revision"]["outcome"] == "NO_EXACT_PRIOR"
    before = request(hub, "start", question=S08_PRIOR)
    after = request(hub, "turn", before, text=S08_CHANGE + "记录更正一下。迟到天数还不知道。")
    assert "historical_tardiness_revision" not in latest(after)


@pytest.mark.parametrize("text", [
    "上个月选择了骑车上班，实际有三天迟到，实际有四天迟到。",
    "上个月选择了骑车上班，实际有三天迟到。实际有四天迟到。",
    "仅供举例，上个月选择了坐公交上班，实际有一天迟到。",
])
def test_competing_or_example_observations_cannot_become_predecessors(text):
    hub = ConversationHub(clock=lambda: NOW)
    before = request(hub, "start", question=text)
    assert not latest(before).get("historical_tardiness_observations")
    after = request(hub, "turn", before, text=S08_CHANGE)
    assert latest(after)["historical_tardiness_revision"]["outcome"] == "NO_EXACT_PRIOR"


def test_same_scope_multiple_counts_and_correction_of_a_new_option_do_not_create_observations():
    hub = ConversationHub(clock=lambda: NOW)
    before = request(hub, "start", question=S08_PRIOR)
    rival = request(hub, "turn", before, text="记录更正一下，实际是两天迟到，实际是四天迟到。")
    assert not latest(rival).get("historical_tardiness_revision")
    prior = request(hub, "start", question=S08_PRIOR)
    bus = request(hub, "turn", prior, text="记录更正一下，上个月坐公交上班，实际是两天迟到。")
    assert not latest(bus).get("historical_tardiness_observations")
    assert latest(bus)["historical_tardiness_revision"]["outcome"] == "NO_EXACT_PRIOR"
    later = request(hub, "turn", bus, text=S08_CHANGE)
    assert latest(later)["historical_tardiness_revision"]["outcome"] == "NO_EXACT_PRIOR"
