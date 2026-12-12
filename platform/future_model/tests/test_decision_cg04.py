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
            assert evidence(seq)["active"] == expected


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
