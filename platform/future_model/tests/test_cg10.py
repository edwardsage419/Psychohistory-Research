from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from itertools import permutations

import pytest
from psychohistory.event_graph import Record, Subscriber, replay


def event(uid, kind, **kw):
    return Record(uid, uid, kind, "fixture", 1, 1, 1, 2, 1, 3, **kw)


def test_incremental():
    cash, time = "self:0:CNY", "self:0:min"
    card = event("v1", "method")
    cap = event("cap", "capacity", quantities=((cash, 10), (time, 4)))
    a = event("a", "plan", dependencies=("v1",), quantities=((cash, 6), (time, 1)))
    b = event("b", "plan", quantities=((cash, 5),))
    fix = replace(b, uid="b2", replaces="b", version=2, quantities=((cash, 3),))
    stream = [cap, card, a, b, fix]
    for order in permutations(stream):
        sub = Subscriber()
        for i in range(1, 6):
            snap = order[:i]
            assert sub.refresh(snap, 1, i)["plans"] == replay(snap, 1, "trial")
    sub = Subscriber()
    assert sub.refresh(stream[:-1], 1, 1)["plans"]["a"][cash] == 1
    assert sub.refresh(stream, 1, 2)["recomputed"] == [cash]
    sub.cells[time] = ("broken",)
    assert sub.refresh(stream+[a], 1, 2)["recomputed"] == [time]
    with ThreadPoolExecutor(4) as pool:
        assert all(not r["recomputed"] for r in pool.map(lambda _: sub.refresh(stream, 1, 2), range(12)))
    with pytest.raises(ValueError):
        sub.refresh(stream+[replace(a, kind="delete")], 1, 3)
    assert sub.refresh(stream, 1, 2)["plans"] == replay(stream, 1, "trial")
    for op in ("withdraw", "delete", "method"):
        changed = stream + [replace(card, uid="v2", kind=op, version=2, replaces="v1")]
        assert "a" not in Subscriber().refresh(changed, 1, 3)["plans"]
    assert not sub.refresh(stream, 2, 0)["plans"]
    with pytest.raises(ValueError):
        sub.refresh(stream, 1, 4)
    with pytest.raises(ValueError):
        event("p", "proposal", branch="live")


def test_dispatch():
    from psychohistory.decision_query import RawTurn, replay as query
    from psychohistory.trial_dispatch import dispatch, compare_plans, alternatives
    from psychohistory.portfolio_language import CARD
    from psychohistory.portfolio import Account
    from psychohistory.horizon import BALANCE, Job, Window
    from psychohistory.plan_rules import Catalog, METHODS

    cat = Catalog(cards=(*METHODS, BALANCE, CARD), expires=10)
    text = "本月有1小时，我的旅费账户80人民币，备用账户30人民币，租车从旅费账户花90人民币用40分钟，够吗"
    q = query([RawTurn(text, "a"*32, 1, 0, 0)], revision=1)
    report = dispatch(q, catalog=cat)
    assert report["status"] == "FAIL" and not report["disagreement"]
    assert report["trials"][0]["local_resource_path"][-1]["result"] == [10, 0]
    assert dispatch(q, catalog=cat, now=10)["status"] == "UNKNOWN"
    assert dispatch(q, catalog=replace(cat, denied={CARD.key}))["trials"] == []
    windows = (Window(30),)
    jobs = [Job(k, 0, 0, 30, 1, mandatory=False, value=i) for i, k in enumerate("AB", 1)]
    accounts = {"a": Account("me", "CNY", 1, windows)}
    cases = [(accounts, [30], [], {"A": (x,), "B": (y,)}) for x,y in [(1,2),(3,1)]]
    r = compare_plans(cases, [("a", j) for j in jobs], catalog=cat, now=1, additive=True)
    assert r["sensitive"] and len(r["pareto"]) == 2 and r["regret"] == 1
    result = alternatives(("me","a","CNY"), 1, windows, jobs,
                          [(1, windows, {"A":1,"B":2})], catalog=cat, now=1)
    assert result["robust"]["worst_regret"] == 0


def test_goal():
    from psychohistory.goal_stop import necessary
    partitions = {"price": [0,0,1,1], "person": [0,1,0,1]}
    assert necessary(["P","P","F","F"], partitions, complete=True)["sufficient"] == [("price",)]
    assert necessary(["P","F","F","P"], partitions, complete=True)["sufficient"] == [("person","price")]
    assert necessary(["P","F"], {}, complete=True)["action"] == "conditional"
    assert necessary(["P"], {}, complete=False)["action"] == "UNKNOWN"


def test_arguments():
    from psychohistory.decision_query import RawTurn, replay as query
    from psychohistory.evidence_graph import trial_bindings
    intro = "本月有1小时，我的旅行账户30美元，办公账户50人民币，"
    for parts in permutations(["用半小时","花20美元","从旅行账户"]):
        text = intro+"会谈"+"".join(parts)+"，够吗"
        raw = RawTurn(text, "a"*32, 1, 0, 0)
        q = query([raw], revision=1)
        assert q["outcomes"]["@joint"] == "PASS"
        fields = trial_bindings(q, [raw])[3]["quantities"]
        assert {(f["field"], f["unit"], f["value"]) for f in fields} == {
            ("minutes","min",30), ("price","USD",20)}
        assert all(text[slice(*f["span"])] == f["source"] for f in fields)
        assert not trial_bindings(q, [replace(raw,text=text+"。")])
    for args in ["用半小时用10分钟从旅行账户", "花20美元从办公账户用半小时", "用1美元花20分钟从旅行账户"]:
        raw = RawTurn(intro+"会谈"+args+"，够吗", "a"*32, 1, 0, 0)
        assert query([raw], revision=1)["status"] == "UNKNOWN"
