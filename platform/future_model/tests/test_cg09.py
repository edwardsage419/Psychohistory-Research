from dataclasses import replace
from hashlib import sha256

import pytest

from psychohistory.decision_query import RawTurn, replay, archive_query, replay_archive
from psychohistory.frontier import Frontier
from psychohistory.portfolio import Account, Job, Window, solve
from psychohistory.portfolio_language import conversation, CARD
from psychohistory.plan_rules import Catalog, package_bytes

BASE = "我的甲账户有50人民币，乙账户有30人民币，本月有半小时，投递从甲账户花40人民币用10分钟，阅读从乙账户花40人民币用20分钟，够吗"
MOVE = "假设从甲账户转10人民币到乙账户"


def turns(*texts):
    return [RawTurn(s, "a"*32, i+1, i, 1) for i,s in enumerate(texts)]


def test_history():
    f = Frontier()
    raw = turns(BASE, MOVE)
    for n, answer in enumerate(("FAIL","PASS"), 1):
        q = replay(raw[:n], revision=n, frontier=f)
        assert q["outcomes"]["@joint"] == answer
        assert q == replay(raw[:n], revision=n)
        audit = archive_query(raw[:n], n)
        assert replay_archive(audit, BASE)["outcomes"] == q["outcomes"]
    assert f.hits
    assert replay([raw[0],replace(raw[1],authority_generation=2)],revision=2)["status"] == "UNKNOWN"


def test_limits():
    q = conversation(turns(BASE,"它改为20人民币"), cap=1)
    assert q["semantic_ir"]["truncated"] and q["status"] == "UNKNOWN"
    for text in ("如果加班，取消阅读","同事说取消投递","撤回不存在的修改","阅读改为2美元"):
        assert conversation(turns(BASE,text))["status"] == "UNKNOWN"
    assert conversation(turns(BASE.replace("乙账户有","甲账户有")))["status"] == "UNKNOWN"


def test_accounts():
    a = Account("A","USD",4,(Window(0),Window(0,late=3)))
    b = replace(a,owner="B")
    for other in (b,replace(a,currency="EUR")):
        with pytest.raises(ValueError):
            solve({"a":a,"b":other},[1,1],[],[("a","b",0,1)])
    j = Job("a",0,1,2,4,split_unit=1)
    r = solve({"a":a},[1,1],[("a",j)])
    assert r["witness"]["used"] == (1,1)
    assert solve({"a":a},[1,1],[("a",replace(j,price=5))])["outcome"] == "FAIL"
    assert solve({"a":a},[1,1],[("a",j)],limit=0)["outcome"] == "UNKNOWN"
    jobs = [("a",replace(j,mandatory=False,value=5))]
    partial = solve({"a":a},[1,1],jobs,limit=1,utility=True)
    assert partial["witness"]["score"] == 0 and partial["upper_bound"] == 5
    assert not partial["complete"]


def test_clarify_and_package():
    raw = turns(BASE,"它改为20人民币")
    assert conversation(raw)["status"] == "UNKNOWN"
    assert conversation(turns(BASE,"它改为20人民币","它指的是阅读"))["outcomes"]["@joint"] == "PASS"
    assert conversation(turns(BASE,"乙账户改为40人民币"))["outcomes"]["@joint"] == "PASS"
    data = package_bytes((CARD,))
    cat = Catalog().update(data,sha256(data).hexdigest(),1,now=0,expires=2)
    assert conversation(turns(BASE),catalog=cat,now=1)["status"] == "INVARIANT"
    assert conversation(turns(BASE),catalog=cat,now=2)["status"] == "UNKNOWN"
    cat = cat.update(data,sha256(data).hexdigest(),2,now=1,expires=5,revoke=(CARD.key,))
    assert conversation(turns(BASE),catalog=cat,now=2)["status"] == "UNKNOWN"


def test_feedback(tmp_path):
    from psychohistory.continuity import journal
    from psychohistory.decision_records import DecisionRecords
    db = DecisionRecords(tmp_path)
    epoch = db.grant()["epoch"]
    def call(n, op, value=None):
        return journal(db,epoch,n,op,"a",value,confirmed=True)
    call(0,"bind","课程")
    call(1,"predict",30)
    call(2,"baseline",40)
    assert call(3,"review")["observed"] == 0
    call(3,"act",1)
    call(4,"observe",50)
    call(5,"observe",32)
    report = call(6,"review")
    assert report["paired_gain"] == 6 and report["observed"] == 1
    assert report["events"][-1]["revises"] == 5
    assert report["events"][0]["value"] == 30
    call(6,"withdraw")
    assert not call(7,"review")["events"]


def test_invalidation():
    from psychohistory.decision_event_projection import Event
    from psychohistory.decision_review import live_projection
    a = Event("s","account","a","1","a"*64,1,1,1,1)
    b = replace(a, source="plan", object_id="b", event_id="2", dependencies=("1",))
    c = replace(a,version=2,event_id="3",received=2)
    def run(events,g=1):
        return live_projection(events,session="s",generation=g,at=2,
                               receipts={x.receipt() for x in events},
                               previous={"account":"1","plan":"2"})
    assert run([a,b])["active"] == {"account":"1","plan":"2"}
    assert run([c,b,a,a]) == run([a,b,c])
    assert run([a,b,c])["invalidated"] == ["1","2"]
    assert not run([a,b],2)["active"]


def test_conditional():
    guard = "如果下雨，如果停课，取消阅读"
    query = conversation(turns(BASE,guard))
    assert query["semantic_ir"]["time_range"] == [10,30]
    assert query["status"] == "UNKNOWN"
    assert conversation(turns(BASE,guard,"条件成立"))["outcomes"]["@joint"] == "PASS"
    assert conversation(turns(BASE,guard,"条件不成立"))["outcomes"]["@joint"] == "FAIL"
    assert conversation(turns(BASE,MOVE,guard))["outcomes"]["@joint"] == "PASS"


def test_frontier_regret():
    from psychohistory.portfolio import compare
    accounts = {"a":Account("me","CNY",10,(Window(0),))}
    jobs = [("a",Job(k,0,0,20,4,mandatory=False)) for k in "AB"]
    scenarios = [(accounts,[20],[],{"A":(8,), "B":(2,)}),
                 (accounts,[20],[],{"A":(3,), "B":(7,)})]
    r = compare(scenarios,jobs,utility=True)
    assert r["opportunity"] == {"A":[0,4],"B":[6,0]} and r["regret"] == 4
    assert len(r["pareto"]) == 2
    assert compare(scenarios,jobs,limit=1)["pareto"] is None
    assert compare(scenarios,jobs)["regret"] is None
    assert compare([(accounts,[20],[],{"A":(8,1),"B":(2,6)})],jobs)["pareto"]
