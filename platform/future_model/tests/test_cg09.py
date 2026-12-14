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
