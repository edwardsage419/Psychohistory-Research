from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from pathlib import Path
import sqlite3
from threading import Barrier

import pytest

from psychohistory.contracts import canonical
from psychohistory.decision_conversation_api import create_conversation_root, invoke
from psychohistory.decision_parser_registry import RawTurn
from psychohistory.decision_query import CONFIRM, replay
from psychohistory.decision_records import DecisionRecords, _digest
from psychohistory.decision_v05 import DecisionStateV05

FIRST = (
    "试算：本周。预算最多八百人民币，时间最多八小时。面试准备费用100人民币，耗时3小时。"
    "技能班费用人民币500元，耗时四小时。整理材料费用200人民币，耗时1小时。"
    "面试准备和技能班能否一起做？"
)
SCHEDULE = (
    "试算：排程：预算最多300人民币。未来5天安排。第3天已占用。"
    "资料准备在第1到第2天安排，耗时2天，花费120人民币。"
    "面试在第3到第5天安排，耗时2天，花费105.50人民币，必须先完成资料准备。"
    "必须完成面试。另有未入账承诺支出20人民币。"
)


def run_query(*texts):
    return replay(tuple(RawTurn(text, "1" * 32, index + 1, index, 0) for index, text in enumerate(texts)),
                  revision=len(texts))


def identity(view):
    return {key: view[key] for key in ("session_id", "session_instance", "revision")}


def operation(hub, name, data):
    return invoke(hub, name, data, release=True)


def test_partial_query_then_partition_and_receipt():
    turns = [FIRST, CONFIRM, "把其中一个的费用改成550人民币", CONFIRM]
    result = run_query(*turns)
    assert result["outcomes"] == {"面试准备": "PASS", "技能班": "PASS", "@joint": "UNKNOWN"}
    assert result["question"]["method"] == "DETERMINISTIC_PARTITION"
    assert len(result["candidates"]) == 3
    name = result["question"]["target"]
    narrowed = run_query(*turns, f"不是{name}")
    assert len(narrowed["candidates"]) == 2
    assert narrowed["authority"] == "NONE"
    assert narrowed["binding"]["revision"] == 5
    decisive = run_query(*turns, "是面试准备")
    assert decisive["outcomes"]["@joint"] == "FAIL"
    assert decisive["question"] is None
    assert any(row["score"] is not None for row in result["candidates"])


@pytest.mark.parametrize(("text", "expected"), [
    ("把其中一个的费用改成750人民币", "FAIL"),
    ("把其中一个的耗时改成3小时", "PASS"),
])
def test_query_invariant_across_unresolved_target(text, expected):
    result = run_query(FIRST.replace("预算最多八百人民币", "预算最多五百五十人民币")
                       if expected == "FAIL" else FIRST, CONFIRM, text, CONFIRM)
    assert result["outcomes"]["@joint"] == expected
    assert result["question"] is None
    assert {tuple(row["lineage"]) for row in result["candidates"]} == {
        ("面试准备",), ("技能班",), ("整理材料",)
    }


@pytest.mark.parametrize("replacement", [
    "预算最多800元",
    "预算最多800人民币？",
    "培训机构说预算最多800人民币",
    "虽然别人说可以，但预算最多800人民币",
    "如果销售确认预算最多800人民币",
])
def test_missing_currency_and_unqualified_scope_block(replacement):
    result = run_query(FIRST.replace("预算最多八百人民币", replacement), CONFIRM)
    assert result["status"] == "UNKNOWN"
    assert result["coverage"] == "INCOMPLETE"
    assert "outcomes" not in result


def test_missing_candidate_and_search_limit_cannot_agree():
    missing = run_query(FIRST, CONFIRM, "把未登记的费用改成500人民币", CONFIRM)
    assert missing["coverage"] == "MISSING_INTERPRETATION" and "outcomes" not in missing
    fields = "。".join(f"项目{index}费用100人民币" for index in range(8))
    text = f"试算：一次性。预算最多500人民币。{fields}。项目1能不能做？"
    overflow = run_query(text, CONFIRM, "把其中一个的费用改成250人民币", "把其中一个的费用改成350人民币", CONFIRM)
    assert overflow["coverage"] == "SEARCH_LIMIT" and "outcomes" not in overflow


def test_aliases_compound_names_relative_edits_and_withdrawal():
    text = (
        "试算：本月。预算最多八百人民币。工作与学习课费用400人民币。工作与学习课简称课程。"
        "旅行费用300人民币。课程和旅行能否一起做？"
    )
    turns = [text, CONFIRM, "课程费用增加200人民币", CONFIRM, "旅行费用改成200人民币", CONFIRM]
    assert run_query(*turns)["outcomes"]["@joint"] == "PASS"
    assert run_query(*turns, "第一个改的费用改成700人民币", CONFIRM)["outcomes"]["@joint"] == "FAIL"
    assert run_query(*turns, "刚改的费用改成100人民币", CONFIRM)["outcomes"]["@joint"] == "PASS"
    assert run_query(*turns, "撤回刚才的更正", CONFIRM)["outcomes"]["@joint"] == "FAIL"


def test_strict_interval_comparison_and_hypothetical_guard():
    inputs = (
        "试算：每月。预算少于800人民币。甲方案费用300到400人民币。"
        "乙方案费用400到500人民币。甲方案和乙方案哪个更省钱？"
    )
    first = run_query(inputs, CONFIRM)
    assert first["outcomes"]["@comparison"] == "UNKNOWN"
    assert first["candidates"][0]["checks"]["@comparison"]["difference"] == ["-200", "0"]
    changed = run_query(inputs, CONFIRM, "如果把乙方案的费用改成450人民币，那么甲方案和乙方案哪个更省钱？", CONFIRM)
    assert changed["outcomes"]["@comparison"] == "甲方案"
    assert changed["readback"]["conditions"][0].startswith("如果")
    nested = run_query(inputs, CONFIRM, "如果主管批准，如果把乙方案的费用改成450人民币，那么甲方案和乙方案哪个更省钱？", CONFIRM)
    assert nested["status"] == "UNKNOWN"


def test_joint_solver_has_independent_integer_witness():
    # Independently enumerate occupied-day sets without using solver modes or state transitions.
    prep = (1, 2)
    windows = [(start, start + 1) for start in range(3, 5)]
    feasible = [day for day in windows if min(day) > max(prep) and 3 not in day]
    assert feasible == [(4, 5)]
    cost = sum([12000, 10550, 2000])
    result = run_query(SCHEDULE, CONFIRM)
    assert result["outcomes"] == {"@joint": "PASS"}
    assert result["schedule"]["minimum_budget_minor"] == cost
    assert [item["first_day"] for item in result["schedule"]["witness"]] == [1, 4]
    reduced = run_query(SCHEDULE.replace("300人民币", "245.49人民币"), CONFIRM)
    assert reduced["schedule"]["reason"] == "CASH_SHORTFALL"
    blocked = run_query(SCHEDULE.replace("第3天已占用", "第4天已占用"), CONFIRM)
    assert blocked["schedule"]["reason"] == "TIME_OR_DEPENDENCY"


def test_host_replay_archive_cold_restore_and_rollback(tmp_path):
    hub = create_conversation_root(tmp_path)
    first = operation(hub, "start", {"question": FIRST})
    assert first["semantic"]["decision_query"]["status"] == "NEEDS_CONFIRMATION"
    with pytest.raises(PermissionError):
        operation(hub, "confirm", {**identity(first), "accept_context": True})
    other = operation(hub, "start", {"question": FIRST})
    with pytest.raises(KeyError):
        operation(hub, "decision_query", {**identity(first), "session_instance": other["session_instance"]})
    active = operation(hub, "turn", {**identity(first), "text": CONFIRM})
    assert not hub.records.root.exists()
    with pytest.raises(ValueError):
        operation(hub, "decision_query", identity(first))
    epoch = hub.records.grant()["epoch"]
    snapshot = operation(hub, "save", {**identity(active), "epoch": epoch, "save_confirmed": True})
    assert operation(hub, "decision_query", identity(active))["outcomes"]["@joint"] == "PASS"
    backup = hub.records.export(epoch)
    assert backup["backup_version"] == "1.16.0"
    operation(hub, "end", identity(active))
    hub.records._records.unlink()
    cold = create_conversation_root(tmp_path)
    assert cold.records.restore(epoch, backup, confirm=True)["mode"] == "restored"
    archived = operation(cold, "audit_decision_query", {
        "epoch": epoch, "decision_id": snapshot["decision_id"], "revision": snapshot["revision"],
    })
    assert archived["authority"] == "NONE" and archived["scope"] == "HISTORICAL_AUDIT_ONLY"
    assert archived["outcomes"]["@joint"] == "PASS"
    with pytest.raises(KeyError):
        operation(cold, "decision_query", identity(active))
    with pytest.raises(ValueError):
        cold.records.action(epoch, snapshot["decision_id"], snapshot["state"]["options"][0]["id"], datetime.now(UTC).isoformat(), 1)
    cold.records.delete(epoch, snapshot["decision_id"])
    assert not cold.records.restore(epoch, backup)["eligible"]


@pytest.fixture
def shared_book(tmp_path):
    records = DecisionRecords(Path(tmp_path) / "decision")
    state = DecisionStateV05(decision_id="a" * 32, revision=1, question="比较学习与兼职", confirmed=True,
                             options=[{"id": "study", "label": "学习"}]).model_dump(mode="json")
    analysis = {"hub_version": state["workflow_version"], "decision_id": state["decision_id"], "revision": 1,
                "input_hash": _digest(state), "status": "UNRESOLVED"}
    epoch = records.grant()["epoch"]
    now = datetime.now(UTC)
    as_of = now.date().isoformat()
    records.save(epoch, state, analysis, resource_state={
        "as_of": as_of, "cash": {"currency": "CNY", "opening_balance": "10.05",
                                "balance_includes_through": as_of, "source": "虚构对照余额"}, "reserve": "1.00",
    })
    grant = records.grant_resource_reuse(epoch, state["decision_id"], confirmed=True)
    scope = {"session_instance": "b" * 32, "revision": 2, "authority_generation": 0}
    return records, (epoch, state["decision_id"], grant["reuse_epoch"]), {
        "scope": scope, "label": "临时材料", "amount_minor": 535, "currency": "CNY", "now": now,
    }


def test_atomic_cash_expiry_transplant_partial_failure_and_concurrent_retry(shared_book):
    records, args, fields = shared_book
    preview = records.reserve_cash(*args, **fields)
    assert preview["status"] == "NEEDS_CONFIRMATION"
    assert records.cash_reservations(*args[:2]) == []
    approval = {"confirmation": (preview["expires"], preview["readback_sha256"]), "confirmed": True}
    with pytest.raises(PermissionError):
        records.reserve_cash(*args, **{**fields, "scope": {**fields["scope"], "session_instance": "c" * 32}}, **approval)
    later = fields["now"] + timedelta(minutes=3)
    if later.date() == fields["now"].date():
        with pytest.raises(PermissionError):
            records.reserve_cash(*args, **{**fields, "now": later}, **approval)
    with records._database(write=True) as db:
        db.execute("CREATE TRIGGER fail_delete BEFORE DELETE ON resource_reuse BEGIN SELECT RAISE(ABORT,'fixture'); END")
    with pytest.raises(sqlite3.IntegrityError):
        records.reserve_cash(*args, **fields, **approval)
    assert records.cash_reservations(*args[:2]) == []
    with records._database(write=True) as db:
        db.execute("DROP TRIGGER fail_delete")
    barrier = Barrier(2)

    def competing_attempt():
        barrier.wait()
        try:
            return records.reserve_cash(*args, **fields, **approval)["status"]
        except PermissionError:
            return "STALE"

    with ThreadPoolExecutor(max_workers=2) as workers:
        assert sorted(workers.map(lambda _: competing_attempt(), range(2))) == ["LOCAL_CASH_RESERVED", "STALE"]
    [hold] = records.cash_reservations(*args[:2])
    grant = records.grant_resource_reuse(*args[:2], confirmed=True)
    new_args = (*args[:2], grant["reuse_epoch"])
    adjusted = records.resource_for_reuse(*new_args)
    assert adjusted.reserve == Decimal("6.35")
    assert records.reserve_cash(*new_args, **fields)["status"] == "INSUFFICIENT_LOCAL_CASH"
    assert records.release_cash_reservation(*args[:2], hold["reservation_id"], confirmed=True)["status"] == "RELEASED"
    with pytest.raises(PermissionError):
        records.resource_for_reuse(*new_args)
    assert records.cash_reservations(*args[:2])[0]["status"] == "RELEASED"
