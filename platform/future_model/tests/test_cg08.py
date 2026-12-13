"""Independent arithmetic and host boundary checks. Synthetic data only."""

from dataclasses import replace
from itertools import product
import os
from pathlib import Path
import subprocess
import sys

import pytest
from psychohistory.continuity import journal, project
from psychohistory.decision_query import RawTurn, replay, archive_query, replay_archive
from psychohistory.decision_records import DecisionRecords
from psychohistory.frontier import Frontier
from psychohistory.horizon import Job, Window, solve, opportunity

SCOPE = ("me", "local", "USD")
TEXT = "今天预算30美元，时间1小时，预约要30美元和60分钟，校验要0美元和0分钟，够吗"
STORY = "我的生活账户有100人民币，余额结转，本月有120分钟，必须支付80人民币，下月有60分钟，先到账50人民币，学习要60人民币和60分钟，够吗"


def turns(*stories, generation=0):
    return [RawTurn(s, "a" * 32, i + 1, i, generation) for i, s in enumerate(stories)]


def test_frontier():
    cache = Frontier()
    for change in (
        "更正校验耗时为5分钟",
        "更正预约费用为20美元",
        "更正它费用为30美元",
        "退出假设",
    ):
        for generation in (0, 0, 1):
            source = turns(TEXT, change, generation=generation)
            expected = replay(source, revision=2)
            assert expected == replay(source, revision=2, frontier=cache)
            key = next(iter(cache.cells))
            cache.cells[key] = ((("wrong", "pool"),), b"invalid")
            assert expected == replay(source, revision=2, frontier=cache)
            assert all(k[1] in cache.live for k in cache.cells)
        cache.cells = ()
    assert cache.hits and cache.misses
    cache.begin([])
    assert not cache.cells


def test_scopes():
    for raw, expected in [
        ("少于30", "FP"),
        ("30至40", "PP"),
        ("约40", "UP"),
        ("40到30", "UP"),
        ("一些", "UP"),
    ]:
        r = replay(turns(TEXT.replace("预算30", "预算" + raw)), revision=1)
        assert r["semantic_ir"]["cg08"]["resources"] == expected
    for noun in ("续约", "约束分析", "预约", "「不倒翁」", "「预算上限」"):
        r = replay(turns(TEXT.replace("预约", noun)), revision=1)
        assert noun.strip("「」") in r["semantic_ir"]["frame"]["costs"]
    for prefix in ("听说", "假如", "不是"):
        assert (
            replay(turns(prefix + TEXT), revision=1)["outcomes"]["@joint"] == "UNKNOWN"
        )
    result = replay(turns(TEXT, "更正它费用为30美元"), revision=2)
    forest = result["semantic_ir"]["cg08"]["referent_forest"]
    assert forest["complete"] and len(forest["worlds"]) == 2
    assert forest["invariants"]["exists"] is True
    assert forest["invariants"]["all"] == forest["invariants"]["identity"] == "UNKNOWN"


def test_archive_cash_order():
    for tail, status, gap in [((), "PASS", 0), (("下月到账推迟到付款后",), "FAIL", 40)]:
        src = turns(STORY, *tail)
        result = replay(src, revision=len(src))
        assert result["outcomes"]["@joint"] == status
        assert result["semantic_ir"]["ledger"]["gap"] == gap
        audit = archive_query(src, len(src))
        assert audit["version"] == "1.5.0"
        assert replay_archive(audit, STORY)["authority"] == "NONE"
    for story in (
        STORY.replace("先到账", "预计到账"),
        STORY.replace("60分钟，先", "59分钟，先"),
    ):
        assert replay(turns(story), revision=1)["outcomes"]["@joint"] == "FAIL"
    assert (
        replay(turns(STORY.replace("50人民币", "50美元")), revision=1)["status"]
        == "UNKNOWN"
    )


def reference(money, hours, early, late):
    # Direct Cartesian placements. -1 denotes omission. Strict A before B.
    scores = []
    for a, b, c in product((-1, 0, 1, 2), repeat=3):
        if b >= 0 and not 0 <= a < b:
            continue
        cash = money
        for month in range(3):
            cash += early if month == 1 else 0
            cash -= sum(
                price for price, when in zip((2, 4, 3), (a, b, c)) if when == month
            )
            if (
                cash < 0
                or sum(t for t, when in zip((1, 2, 1), (a, b, c)) if when == month)
                > hours
            ):
                break
            if month == 1:
                cash += late
        else:
            scores.append(sum(v for v, t in zip((1, 6, 3), (a, b, c)) if t >= 0))
    return max(scores)


def test_optimum():
    jobs = [
        Job("a", 0, 2, 1, 2, (), False, 1),
        Job("b", 0, 2, 2, 4, ("a",), False, 6),
        Job("c", 0, 2, 1, 3, (), False, 3),
    ]
    for cash, hours, early, late in product(range(7), range(4), (0, 3), (0, 2)):
        windows = [Window(hours), Window(hours, early=early, late=late), Window(hours)]
        ref = reference(cash, hours, early, late)
        for memo in (False, True):
            result = solve(SCOPE, cash, windows, jobs, carry=True, memo=memo)
            assert result["optimal"] and result["witness"]["value"] == ref
    assert not solve(SCOPE, 10, windows, jobs, carry=True, limit=1)["complete"]
    with pytest.raises(ValueError):
        solve(SCOPE, 10, windows, [replace(jobs[0], needs=("a",))], carry=True)


def test_split_and_opportunity():
    windows = [Window(5), Window(5)]
    jobs = [
        Job("x", 0, 1, 10, 10, mandatory=False, value=9, split_unit=5),
        Job("y", 0, 0, 5, 5, mandatory=False, value=3),
    ]
    loss = opportunity(SCOPE, 10, windows, jobs, carry=True)
    assert loss["opportunity"]["losses"] == {"x": 0, "y": 6}
    assert loss["cancellation"] == {"x": 6, "y": 0}
    assert solve(SCOPE, 10, windows, jobs, carry=True)["witness"]["chunks"]["x"] == (
        (0, 5),
        (1, 5),
    )
    for carry in (True, False):
        r = solve(SCOPE, 10, windows, [Job("x", 1, 1, 5, 10)], carry=carry)
        assert bool(r["witness"]) == carry
    r = solve(
        SCOPE,
        0,
        [Window(1), Window(2, early=3)],
        [Job("x", 1, 1, 1, 3, pay_by=0)],
        carry=True,
    )
    assert not r["witness"]


def test_entity_epoch(tmp_path):
    db = DecisionRecords(tmp_path)
    epoch = db.grant()["epoch"]

    def call(n, op, ref="a", v=None, **kw):
        return journal(
            DecisionRecords(tmp_path), epoch, n, op, ref, v, confirmed=True, **kw
        )

    with pytest.raises(PermissionError):
        journal(db, epoch, 0, "bind", "a", "x", confirmed=False)
    call(0, "bind", "a", "同名")
    call(1, "bind", "b", "同名")
    call(2, "link", "a", "b")
    with pytest.raises(ValueError):
        call(2, "correct", "b", "另一个")
    old = call(3, "export")["backup"]
    call(3, "withdraw", "b")
    assert call(4, "read")["entities"]["a"]["links"] == []
    call(4, "predict", "a", 30)
    call(5, "act", "a", 0)
    call(6, "observe", "a", 25)
    call(7, "observe", "a", 35)
    current = call(8, "export")["backup"]
    assert project(current, known=current[6]["known"])["a"]["error"] == -5
    assert project(current)["a"]["error"] == 5
    db._records.unlink()
    with pytest.raises(ValueError):
        call(8, "restore", backup=old)
    assert call(8, "restore", backup=current)["entities"]["a"]["predict"] == 30
    db.revoke(epoch)
    new = db.grant()["epoch"]
    with pytest.raises(PermissionError):
        call(8, "read")
    assert not journal(db, new, 0, "read", "", None, confirmed=True)["entities"]


def test_crash_recovery(tmp_path):
    db = DecisionRecords(tmp_path)
    epoch = db.grant()["epoch"]
    journal(db, epoch, 0, "bind", "a", "任务", confirmed=True)
    code = """import os,sys
from psychohistory.decision_records import DecisionRecords
store=DecisionRecords(sys.argv[1])
with store._authorized(sys.argv[2],write=True) as (db,key):
    store._content(db,write=True)
    db.execute("DELETE FROM main.entity_head")
    db.execute("DELETE FROM personal.entity_log")
    os._exit(17)
"""
    result = subprocess.run(
        [sys.executable, "-c", code, str(tmp_path), epoch],
        env=dict(
            os.environ, PYTHONPATH=str(Path(__file__).resolve().parents[1] / "src")
        ),
        timeout=30,
    )
    assert result.returncode == 17
    assert journal(db, epoch, 1, "read", "", None, confirmed=True)["value"] == ["任务"]


def test_cross_plan(tmp_path):
    from psychohistory.decision_conversation_api import create_conversation_root, invoke

    hub = create_conversation_root(tmp_path)
    epoch = hub.records.grant()["epoch"]

    def event(revision, op, value, **kw):
        return invoke(
            hub,
            "entity_event",
            dict(
                revision=revision,
                operation=op,
                value=value,
                epoch=epoch,
                confirmed=True,
                ref="task1",
                **kw,
            ),
            release=True,
        )

    event(0, "bind", "长期学习")
    for i, statement in enumerate((STORY, STORY.replace("生活", "教育"))):
        v = invoke(hub, "start", dict(question=statement), release=True)
        payload = {k: v[k] for k in ("session_id", "revision", "session_instance")}
        saved = invoke(
            hub, "save", dict(epoch=epoch, save_confirmed=True, **payload), release=True
        )
        decision = saved["decision_id"]
        task = saved["state"]["options"][0]["id"]
        event(i + 1, "attach", task, plan_id=decision, plan_revision=1)
    links = event(3, "read", None)["entities"]["task1"]["plans"]
    assert len(links) == 2 and all(link["current"] for link in links.values())
    hub.records.delete(epoch, decision)
    assert not event(3, "read", None)["entities"]["task1"]["plans"][decision]["current"]
    event(3, "delete", None)
    assert "长期学习" not in str(event(4, "export", None))


def test_combined_backup(tmp_path):
    store = DecisionRecords(tmp_path)
    epoch = store.grant()["epoch"]
    before = store.export(epoch)
    journal(store, epoch, 0, "bind", "a", "读书", confirmed=True)
    old = store.export(epoch)
    journal(store, epoch, 1, "correct", "a", "精读", confirmed=True)
    latest = store.export(epoch)
    assert latest["backup_version"] == "1.17.0"
    store._records.unlink()
    for stale in (old, before):
        assert not store.restore(epoch, stale)["eligible"]
    assert store.restore(epoch, latest, confirm=True)["mode"] == "restored"
    assert journal(store, epoch, 2, "read", "", None, confirmed=True)["value"] == [
        "精读"
    ]


def test_packed_edits():
    from psychohistory.semantic_proof import edit_forest

    s = turns(TEXT, "更正它费用为30美元", "更正它耗时为10分钟")
    assert edit_forest(s, "", limit=2)["invariants"] == {}
    forest = edit_forest(s, "")
    assert forest["paths"] == 4
    assert {tuple(row["gap"]) for row in forest["worlds"]} == {
        (0, 0),
        (30, 0),
        (0, 10),
        (30, 10),
    }
    assert forest["invariants"]["exists"] is True
    packed = edit_forest(turns(TEXT, *["更正它费用为30美元"] * 6), "")
    assert packed["paths"] == 64 and len(packed["worlds"]) == 2


def test_plan_language():
    source = "我的学习账户有100人民币，余额结转，本月有60分钟，阅读要40人民币和60分钟，运动要20人民币和60分钟，下月有30分钟，写作要60人民币和30分钟，写作依赖阅读，运动可选，阅读可选，写作可选，运动可加价值3分，阅读可加价值2分，写作可加价值6分，怎样安排价值最高？"
    r = replay(turns(source), revision=1)
    ir = r["semantic_ir"]
    assert ir["plan"]["witness"]["value"] == 8
    assert ir["comparison"]["opportunity"]["losses"]["运动"] == 5
    incomplete = source.replace("运动可加价值3分，", "")
    assert replay(turns(incomplete), revision=1)["status"] == "UNKNOWN"
    split = STORY.replace("必须支付80人民币", "编程要20人民币和180分钟").replace(
        "学习要60人民币和60分钟", "编程最晚完成于下月，编程每段60分钟"
    )
    assert replay(turns(split), revision=1)["semantic_ir"]["plan"]["witness"]["chunks"][
        "编程"
    ] == ((0, 120), (1, 60))


def test_regret_with_timing():
    from psychohistory.horizon import robust

    jobs = [Job(name, 0, 1, 1, 1, mandatory=False) for name in ("a", "b")]
    scenarios = [
        (0, [Window(1, early=1), Window(1)], {"a": 8, "b": 1}),
        (0, [Window(1, late=1), Window(1)], {"a": 3, "b": 7}),
    ]
    r = robust(SCOPE, scenarios, jobs, carry=True)
    assert r["optimum"] == [8, 7] and r["worst_regret"] == 4
    assert r["plans"] == [{"a": ((1, 1),)}]
    assert robust(SCOPE, scenarios, jobs, carry=True, limit=1)["plans"] is None


def test_baseline_and_concurrency(tmp_path):
    from concurrent.futures import ThreadPoolExecutor

    db = DecisionRecords(tmp_path)
    epoch = db.grant()["epoch"]

    def append(n, op, x):
        return journal(db, epoch, n, op, "a", x, confirmed=True)

    append(0, "bind", "x")

    def attempt(x):
        try:
            append(1, "predict", x)
            return x
        except ValueError:
            return None

    with ThreadPoolExecutor(max_workers=2) as pool:
        success = [v for v in pool.map(attempt, (30, 31)) if v is not None]
    assert len(success) == 1
    append(2, "baseline", 45)
    append(3, "act", 0)
    entry = append(4, "observe", 28)["entities"]["a"]
    assert entry["absolute_gain"] == 17 - abs(28 - success[0])
    assert not entry["candidate"]["automatic_update"]
    with pytest.raises(ValueError):
        append(5, "baseline", 28)
