from dataclasses import replace
from itertools import product, permutations

import pytest
from psychohistory.trial_compiler import compile_trial
from psychohistory.event_graph import Record, Subscriber, reference_heads, select, replay


def trial(*texts):
    return compile_trial(texts, 0, len(texts), "test")


def test_finite_reference():
    for limit, a, b in product(range(6), repeat=3):
        raw = f"预算{limit}人民币，书费{a}人民币，车费{b}人民币，够吗"
        r = trial(raw)
        assert r["answer"] == ("PASS" if a+b <= limit else "FAIL")
        assert r["fields"] == [["预算","capacity",limit,limit,"CNY",0,0],
                               ["书费","cost",a,a,"CNY",0,1],["车费","cost",b,b,"CNY",0,2]]
        assert [raw[s:e] for s,e in r["spans"]] == raw.split("，")[:3]
        assert not r["complete"]["fact"] and not r["complete"]["action"]
        if a <= b:
            r = trial(f"可用{limit}分钟，复习用{a}到{b}分钟，够吗")
            feasible = {n <= limit for n in range(a,b+1)}
            assert r["answer"] == {frozenset([True]):"PASS",frozenset([False]):"FAIL"}.get(
                frozenset(feasible),"UNKNOWN")


def test_lineage():
    raw = "预算最多20人民币，餐费全免，车费30人民币，够吗"
    assert trial(raw)["answer"] == "FAIL"
    r = trial(raw, "车费改为20", "车费改为10到15人民币")
    assert r["links"] == [["0.2","1.0"],["1.0","2.0"]]
    assert r["proof"]["gap"] == [-10,-5]
    assert len(trial(raw,"它改为20人民币")["alternatives"]) == 3
    for edit in ("它改为20人民币","撤销预算","车费改为20小时","朋友说够了","不再试算"):
        assert trial(raw,edit)["answer"] == "UNKNOWN"


def test_scope():
    for prefix in ("不","并非不","假如","同事说","他的","暂时","过去","没有"):
        assert not trial(prefix+"预算30人民币，车费10人民币，够吗")["fields"]
    for n in ("十百","零十","一二","-3","3.4","一百二",""):
        assert trial(f"预算30人民币，车费{n}人民币，够吗")["answer"] == "UNKNOWN"


def test_forward_reference():
    a = Record("a","x","capacity","user",1,0,0,0,0,0,quantities=(("min",2),))
    b = replace(a,uid="b",version=1,replaces="a")
    plan = replace(a,uid="p",entity="y",kind="plan",dependencies=("b",))
    for end in (b, replace(b,uid="c"), replace(b,uid="c",generation=2),
                replace(b,uid="c",kind="delete"),replace(b,uid="c",kind="withdraw"),
                replace(b,uid="c",version=2,replaces="missing")):
        for rows in permutations((a,b,end,plan)):
            for generation in (1,2):
                assert select(rows,generation,"trial") == reference_heads(rows,generation,"trial")
                expected = {"p":{"min":0}} if generation==1 and (end==b or end.generation==2) else {}
                assert replay(rows,generation,"trial") == expected
                assert Subscriber().refresh(rows,generation,1)["plans"] == expected
    for choose in (reference_heads, select):
        with pytest.raises(ValueError):
            choose([a, replace(a,source="changed")],1,"trial")


def test_host_evidence_and_confirmation():
    from psychohistory.decision_conversation import ConversationHub
    raw = "预算100人民币，车费40人民币，够吗"
    for key in ("claim_ids","dismiss_claim_ids"):
        host = ConversationHub()
        view = host.start(raw, release=True)
        sem = view["semantic"]
        assert sem["trial"]["answer"] == "PASS"
        assert sem["trial"]["evidence"][1]["node"] == sem["proposals"]["nodes"][1]["id"]
        assert view["claims"][0]["status"] == "PROVISIONAL"
        args = {k:view[k] for k in ("session_id","session_instance","revision")}
        after = host.confirm(**args, **{key:[view["claims"][0]["id"]]})
        assert "trial" not in after["semantic"]
        assert after["claims"][0]["status"] == ("USER_CONFIRMED" if key=="claim_ids" else "DISMISSED")
        for changed in (raw.replace("40","50"),raw.replace("车费","书费")):
            assert compile_trial([changed],0,1,"x",sem["proposals"])["reason"] == "evidence_mismatch"


def test_host_pronoun():
    from psychohistory.decision_conversation import ConversationHub
    host = ConversationHub()
    view = host.start("预算100人民币，车费40人民币，书费50人民币，够吗", release=True)
    for text, expected in (("它改为70人民币","UNKNOWN"),("它指的是车费","FAIL"),("撤回车费","UNKNOWN")):
        args = {k:view[k] for k in ("session_id","session_instance","revision")}
        view = host.turn(**args, text=text)
        t = view["semantic"]["trial"]
        assert t["answer"] == expected
        if expected == "FAIL":
            assert t["links"] == [["0.1","1.0"]] and t["resolutions"][0]["turn"] == 2
