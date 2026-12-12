from dataclasses import replace
from itertools import permutations, product

import pytest

from psychohistory.decision_event_projection import Event, project
from psychohistory.decision_query import CONFIRM, archive_query, replay_archive
from psychohistory.decision_conversation_api import create_conversation_root
from psychohistory.decision_records import DecisionRecords
from test_decision_query_cg03 import run_query, operation, identity, shared_book, RawTurn
from test_decision_funding_schedule import independent_funding_plan, start_independent_tracking, call, mode
from test_decision_records import snapshot, now

BASE = "本周。预算最多800人民币，甲方案费用300人民币，乙方案费用400人民币。甲方案和乙方案能否一起做？"
CHANGE = "假设乙方案增加150人民币"


def test_scopes_and_original_receipts(tmp_path):
    hub = create_conversation_root(tmp_path)
    view = operation(hub, "start", {"question": BASE})
    for text, total, depth in [(CONFIRM, 700, 0), (CHANGE, None, 1), (CONFIRM, 850, 1),
                               ("如果甲方案费用减少60人民币", None, 2), (CONFIRM, 790, 2),
                               ("返回上一层", None, 1), (CONFIRM, 850, 1), ("返回原条件", None, 0),
                               (CONFIRM, 700, 0)]:
        view = operation(hub, "turn", {**identity(view), "text": text})
        query = view["semantic"]["decision_query"]
        assert query["authority"] == "NONE" and not hub.records.root.exists()
        assert query.get("scenario", {"depth": 0})["depth"] == depth
        if total is None:
            assert query["status"] == "NEEDS_CONFIRMATION"
        else:
            check = query["candidates"][0]["checks"]["@joint"][0]
            assert check["total"] == [str(total)] * 2
            assert int(check["required_increase"]) == max(0, total - 800)
            assert query["outcomes"]["@joint"] == ("PASS" if total <= 800 else "FAIL")
    epoch = hub.records.grant()["epoch"]
    operation(hub, "save", {**identity(view), "epoch": epoch, "save_confirmed": True})


def test_legacy_archive():
    texts = ("试算：" + BASE, CONFIRM)
    turns = [RawTurn(t, "a"*32, i+1, i, 0) for i, t in enumerate(texts)]
    assert replay_archive(archive_query(turns, 2, legacy=True), texts[0])["status"] == "REPRODUCED"


@pytest.mark.parametrize("text", ["如果主管同意", "不假设乙方案增加150人民币", "同事说乙方案费用增加150人民币",
                                  "甲方案和乙方案能否一起做？", "如果乙方案费用增加10元"])
def test_scope_unknown(text):
    assert run_query(BASE, CONFIRM, CHANGE, CONFIRM, text, CONFIRM)["status"] == "UNKNOWN"


def test_read_order(shared_book, tmp_path, monkeypatch):
    records, args, _ = shared_book
    hub = create_conversation_root(tmp_path / "other")
    view = operation(hub, "start", {"question": "准备学习"})
    row = hub._sessions[view["session_id"]]
    row.revision = 2
    row.reuse_authority = args
    hub.records = records
    calls = []
    read = records.resource_for_reuse
    monkeypatch.setattr(records, "resource_for_reuse", lambda *a: calls.append(a) or read(*a))
    with pytest.raises(ValueError):
        hub._read(row.session_id, 1, row.instance)
    assert not calls
    assert hub._read(row.session_id, 1, row.instance, withdraw_instance=True) is row
    assert calls == [args]


def test_joint_query(independent_funding_plan):
    hub, view, plan, selections = independent_funding_plan()
    plan["tasks"].append({"id": "fallback", "modes": [mode("alternative", cost=10000, goals=2)]})
    active = start_independent_tracking(hub, view, plan, selections)
    query = call(hub, "decision_query", active)
    assert query["funding_count"] == 2 and query["analysis"]["budget_minor"] == 14500
    for extra in (499, 500, 501, 1000):
        branch = call(hub, "decision_query", active, scenario_text=f"假设多花{extra / 100:.2f}人民币")
        assert branch["scope"] == "HYPOTHETICAL"
        assert branch["analysis"]["budget_minor"] == 14500 - extra
        assert bool(branch["analysis"]["witness"]) == (extra <= 500)
    assert query == call(hub, "decision_query", active)
    for text in ("假设收到900人民币", "假设多花70元", "如果多花10美元", "如果多花1到3人民币"):
        assert call(hub, "decision_query", active, scenario_text=text)["status"] == "UNKNOWN"
    first = active["resources"]["state"]["cash"]["events"][0]
    changed = call(hub, "record_cash_event", active, confirmed=True, corrects=first["id"], event={**first, "amount": "50"})
    assert call(hub, "decision_query", changed)["analysis"]["budget_adjustment_minor"] == 500
    with pytest.raises(ValueError):
        call(hub, "decision_query", active)


def evidence(events, at=5, trusted=None):
    return project(events, at=at, session="local",
                   host_receipts={e.receipt() for e in (events if trusted is None else trusted)})


A = Event("local", "salary", "cash", "a", "a"*64, 0, 1, 1, 1)
B = replace(A, event_id="b", raw_sha256="b"*64)
C = replace(A, event_id="c", version=2, received=3)


def test_history():
    for order in permutations([A, B, C]):
        assert evidence(order)["conflicts"] == [("salary", 0, 1)]
        assert evidence(order)["active"] == {"salary": "c"}
        assert not evidence(order, 2)["active"]
    assert evidence([A, C], trusted=[A])["active"] == {"salary": "a"}
    assert evidence([A, replace(C, kind="hypothesis")])["active"] == {"salary": "a"}
    assert not evidence([replace(A, withdrawn=True), C])["active"]
    assert not evidence([A, replace(C, event_id="a")])["active"]
    child = replace(A, source="rent", event_id="r", dependencies=("a",))
    other = replace(B, source="food")
    assert evidence([A, child, other, C])["active"] == {"salary": "c", "food": "b"}
    assert len(evidence([A, child, other, C], 2)["active"]) == 3


def test_integer_reference():
    events = [A, B, C, replace(C, withdrawn=True, event_id="d"), replace(A, expires=4, event_id="e"),
              replace(C, generation=1, event_id="f"), replace(A, received=6), replace(C, kind="forecast")]
    last_errors = count = 0
    for n in range(4):
        for seq in product(events, repeat=n):
            visible = set(seq) - set(events[6:])
            expected = {}
            if events[5] in visible:
                expected = {"salary": "f"}
            elif events[3] not in visible:
                if C in visible:
                    expected = {"salary": "c"}
                elif visible in ({A}, {B}):
                    expected = {"salary": next(iter(visible)).event_id}
            latest = next((e for e in reversed(seq) if e in visible), None)
            last = {"salary": latest.event_id} if latest and not latest.withdrawn and not latest.expires else {}
            last_errors += last != expected
            count += 1
            assert evidence(seq)["active"] == expected
    assert (count, last_errors) == (585, 224)


def test_feedback(tmp_path):
    records = DecisionRecords(tmp_path / "private")
    epoch = records.grant()["epoch"]
    state, analysis = snapshot()
    key = state["decision_id"]
    records.save(epoch, state, analysis)
    records.action(epoch, key, "a", now(), 1)
    records.review(epoch, key, "假设", now(), "synthetic")
    review = records.review(epoch, key, "已完成", now(), "real")
    records.withdraw_review(epoch, key, review_index=2, action_revision=1, confirmed=True)
    assert not records.feedback_projection(epoch, key)["observations"]["active"]
    assert records.feedback_projection(epoch, key, at=review["recorded_at"])["observations"]["active"] == {"2": "2"}


def test_alias_reference_preference_and_parent_qualification():
    text = BASE.replace("。甲方案和", "。甲方案简称蓝组。甲方案和")
    turns = [text, CONFIRM, "如果蓝组费用增加110人民币，如果乙方案费用减少20人民币，那么甲方案和乙方案能否一起做？", CONFIRM]
    result = run_query(*turns)
    assert result["scenario"]["ancestor_joint"] == ["PASS", "FAIL"]
    assert result["outcomes"]["@joint"] == "PASS"
    assert run_query(*turns, "它的费用增加30人民币", CONFIRM)["outcomes"]["@joint"] == "FAIL"
    assert run_query(*turns, "返回原条件", CONFIRM)["outcomes"]["@joint"] == "PASS"


def test_scope_limits_and_cross_source_replay():
    assert run_query(BASE, CONFIRM, CHANGE, CONFIRM, "情景内甲方案和乙方案能否一起做？", CONFIRM)["outcomes"]["@joint"] == "FAIL"
    for text in ["如果乙方案费用增加150人民币？", "如果不是乙方案费用增加150人民币", "假设这笔补助已经到账"]:
        assert run_query(BASE, text, CONFIRM)["status"] == "UNKNOWN"


@pytest.mark.parametrize(("due", "received", "expected"), [
    ("2024年2月29日", "2024-02-29", "DOES_NOT_APPLY"),
    ("2024年2月29日", "2024-03-01", "APPLIES"),
    ("2025年12月31日", "2026-01-01", "APPLIES"),
    ("2025年2月29日", "2025-02-28", None),
    ("2025年2月28日", "2025-02-29", None),
])
def test_civil_boundary(due, received, expected):
    from test_decision_dated_funding import RULE, DUE, RECEIPT, NOW, request, ConversationHub
    hub = ConversationHub(clock=lambda: NOW)
    view = request(hub, "start", question=RULE)
    for clause in [DUE.replace("2026年12月10日", due), RECEIPT.replace("2026-12-10", received)]:
        view = request(hub, "turn", view, text=clause)
    timing = view["semantic"].get("funding_timing", {})
    assert timing.get("preliminary", {}).get("status") == expected


def test_no_first_wins_and_no_cycle():
    loop = [replace(A, dependencies=("b",)), replace(B, source="other", dependencies=("a",))]
    assert evidence(loop)["active"] == {}
    assert evidence([A, replace(A, received=2)])["active"] == {"salary": "a"}
    assert evidence([A, replace(C, expires=5)])["active"] == {}
    assert evidence([A, replace(C, session="foreign")])["active"] == {"salary": "a"}
    assert evidence([A, replace(C, version=999)], trusted=[A])["active"] == {"salary": "a"}


def test_exact_joint_boundaries():
    from psychohistory.decision_query import replay
    for price, hours, extra in product((137, 139), (2, 4), (0, 1, 2)):
        text = (f"下周预算300人民币，时间最多6小时。编程课要花{price}人民币，用时{hours}小时。"
                f"面试要花{162+extra}人民币，用时3小时。编程课和面试可以一起做吗？")
        raw = (RawTurn(text, "1"*32, 1, 0, 0), RawTurn(CONFIRM, "1"*32, 2, 1, 0))
        result = replay(raw, revision=2)
        feasible = price + 162 + extra <= 300 and hours + 3 <= 6
        assert result["outcomes"]["@joint"] == ("PASS" if feasible else "FAIL")


def test_scope_answer_and_identity():
    from psychohistory.decision_query import replay
    turns = [BASE, CONFIRM, CHANGE, CONFIRM, "甲方案和乙方案能否一起做？"]
    assert run_query(*turns)["coverage"] == "SCENARIO_SCOPE_REQUIRED"
    assert run_query(*turns, "沿用假设", CONFIRM)["outcomes"]["@joint"] == "FAIL"
    assert run_query(*turns, "返回原条件", CONFIRM)["outcomes"]["@joint"] == "PASS"
    first = RawTurn(BASE, "a"*32, 1, 0, 1)
    second = RawTurn(CONFIRM, "a"*32, 2, 1, 1)
    for invalid in (replace(second, authority_generation=2), replace(second, session_instance="b"*32),
                    replace(second, revision=1), replace(second, turn_index=0)):
        assert replay([first, invalid], revision=2)["coverage"] == "SOURCE_MISMATCH"


def test_access_matrix(shared_book, tmp_path, monkeypatch):
    records, args, _ = shared_book
    hub = create_conversation_root(tmp_path / "test")
    view = operation(hub, "start", {"question": "我的学习计划"})
    row = hub._sessions[view["session_id"]]
    row.revision = 2
    row.reuse_authority = args
    hub.records = records
    calls = []
    read = records.resource_for_reuse
    monkeypatch.setattr(records, "resource_for_reuse", lambda *a: calls.append(a) or read(*a))
    for valid_id, current, withdrawal, withdrawn, allow, check in product((False, True), repeat=6):
        calls.clear()
        row.temporary_analysis_withdrawn = withdrawn
        accepted = valid_id and (current or withdrawal) and (not withdrawn or allow)
        try:
            got = hub._read(row.session_id, 2 if current else 1, row.instance if valid_id else "bad",
                            check_reuse=check, allow_withdrawn=allow, withdraw_instance=withdrawal)
        except (KeyError, ValueError):
            assert not accepted
        else:
            assert accepted and got is row
        assert calls == ([args] if accepted and check else [])


def test_partition_questions_change_only_relevant_decisions():
    prefix = [BASE, CONFIRM, "把其中一个费用改成450人民币", CONFIRM]
    result = run_query(*prefix)
    assert result["status"] == "PARTIAL"
    target = result["question"]["target"]
    answers = [run_query(*prefix, marker + target) for marker in ("是", "不是")]
    assert {answer["outcomes"]["@joint"] for answer in answers} == {"PASS", "FAIL"}
    assert all(not answer["question"] for answer in answers)
    for refusal in ("不清楚", "明天再说", "是丙方案", "不是丙方案"):
        assert run_query(*prefix, refusal)["status"] == "UNKNOWN"
    same = run_query(BASE, CONFIRM, "把其中一个费用增加10人民币", CONFIRM)
    assert same["outcomes"]["@joint"] == "PASS" and same["question"] is None


def test_nested_reference_is_not_a_real_observation(tmp_path):
    hub = create_conversation_root(tmp_path)
    view = operation(hub, "start", {"question": BASE})
    for text in [CONFIRM, CHANGE, CONFIRM]:
        view = operation(hub, "turn", {**identity(view), "text": text})
    epoch = hub.records.grant()["epoch"]
    saved = operation(hub, "save", {**identity(view), "epoch": epoch, "save_confirmed": True})
    backup = hub.records.export(epoch)
    cold = create_conversation_root(tmp_path)
    assert cold.records.restore(epoch, backup, confirm=True)
    key = saved["decision_id"]
    replayed = cold.records.query_replay(epoch, key, 1)
    assert replayed["outcomes"]["@joint"] == "FAIL"
    assert cold.records.feedback_projection(epoch, key)["status"] == "UNKNOWN"
    with pytest.raises(ValueError):
        cold.records.review(epoch, key, "假设发生", now(), "real")
