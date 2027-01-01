"""Public decision regressions with disposable authenticated stores."""
from concurrent.futures import ThreadPoolExecutor
from datetime import date,timedelta
import pytest
from psychohistory import local_desk,local_history
from psychohistory.local_budget import cost,funds
from psychohistory.local_portfolio import Comparison,options
from psychohistory.local_intake import intake
from psychohistory.local_desk import Desk

BASE = "周六9:00到12:00主卡500人民币，周日9:00到12:00主卡500人民币，摄影200人民币1小时限周六，装裱240人民币1小时限周六依赖摄影"
SCOPE = "本月有500元，200元未到账，买画板301元"
GOALS = "A卡100元，B卡110元，可用4小时，前置P用A卡40元1小时，可选X用A卡60元1小时依赖P，可选Y用B卡70元1小时依赖P，可选Z用B卡40元2小时"


class Client:
    def __init__(self,root):
        self.d = Desk(root)
        self.state = self.d.run(dict(op="open"))

    def send(self,op,**fields):
        self.state = self.d.run(dict(op=op,revision=self.state["revision"],session=self.state["session"],**fields))
        return self.state

    def accept(self,action,**kw):
        challenge = self.send("review",action=action,**kw)["review"]["challenge"]
        return self.send("confirm",confirm=True,challenge=challenge,action=action)["home"]


def paid(root,amount=26000):
    c = Client(root)
    c.send("ask",text=BASE)
    c.send("grant",confirm=True)
    c.accept("save")
    c.accept("reserve")
    c.accept("report",name="摄影",cash=amount)
    c.accept("release")
    return c


@pytest.mark.parametrize("amount",[20000,26000,31000])
def test_signed_reopen(tmp_path,amount):
    root = tmp_path/"journal"
    c = paid(root,amount)
    with pytest.raises(ValueError):
        c.send("turn",text="摄影改到周日")
    c.send("resume")
    assert c.send("turn",text="装裱改到周日")["trial"]["status"]=="SCHEDULED"
    c.accept("save")
    c.send("close")
    c = Client(root)
    h = c.send("resume")["home"]
    assert h["saved"]["schedule"][0]==h["history"][0]["value"]["schedule"][0]
    assert h["actual"]["摄影"]["cash"]==amount and not h["held"]
    assert h["saved"]["plan"]["jobs"][0]["cash"]==20000
    assert [b["remaining"] for b in c.accept("reserve")["balances"]]==[50000-amount,26000]
    c.accept("release")
    c.accept("correct",name="摄影",cash=amount+100)
    with pytest.raises(ValueError):
        c.accept("reserve")
    assert c.send("turn",text="装裱改到周六")["trial"]["status"]==("SCHEDULED" if amount==20000 else "INFEASIBLE")


def test_signed_refunds(tmp_path):
    c = paid(tmp_path/"data")
    r = dict(event_id="first",cash=6000,name="摄影",settled=False)
    for change in [dict(name="装裱"),dict(cash=26001),dict(event_id="")]:
        with pytest.raises(ValueError):
            c.accept("refund",**(r|change))
    assert c.accept("refund",**r)["balances"][0]["remaining"]==24000
    for change in [{},dict(cash=100),dict(event_id="second",cash=20001)]:
        with pytest.raises(ValueError):
            c.accept("refund",**(r|change))
    with pytest.raises(ValueError):
        c.accept("correct",name="摄影",cash=5999)
    c.send("turn",text="装裱改到周日")
    c.accept("save")
    r["settled"] = True
    h = c.accept("settle",**r)
    assert h["balances"][0]["remaining"]==30000 and h["actual"]["摄影"]["cash"]==26000
    with pytest.raises(ValueError):
        c.accept("settle",**r)
    with pytest.raises(ValueError):
        c.accept("reserve")
    assert c.send("turn",text="装裱改到周六")["trial"]["residual"]["left"][0]["remaining"]==6000
    c.accept("save")
    assert c.accept("reserve")["balances"][0]["remaining"]==6000
    c.accept("release")
    backup = c.d.run(dict(op="export",confirm=True))["backup"]
    c.d.store._records.rename(tmp_path/"isolated")
    for op in ("preview","restore"):
        c.d.run(dict(op=op,confirm=True,backup=backup))
    c = Client(tmp_path/"data")
    assert c.send("resume")["home"]["refunds"]=={"first":r}
    c.accept("delete")
    assert "摄影" not in c.d.run(dict(op="export",confirm=True))["backup"]["payload"]
    assert not c.d.run(dict(op="preview",confirm=True,backup=backup))["recovery"]["eligible"]
    c.send("revoke",confirm=True)
    assert not Client(tmp_path/"data").state["authorized"]


def test_race_and_rollback(tmp_path,monkeypatch):
    root = tmp_path/"demo"
    a,b = paid(root),Client(root)
    b.send("resume")
    for c in (a,b):
        c.send("turn",text="装裱改到周日")
    publish = local_history.publish
    def fail(*args):
        publish(*args)
        raise RuntimeError()
    with monkeypatch.context() as ctx:
        ctx.setattr(local_history,"publish",fail)
        with pytest.raises(RuntimeError):
            a.accept("save")
    assert Client(root).state["generation"]==4
    def run(c):
        try:
            c.accept("save")
            return True
        except ValueError:
            return False
    with ThreadPoolExecutor(2) as pool:
        assert sum(pool.map(run,(a,b)))==1
    assert Client(root).state["generation"]==5


def test_expired_and_midnight(tmp_path,monkeypatch):
    root = tmp_path/"data"
    c = paid(root)
    c.send("turn",text="装裱改到周日")
    challenge = c.send("review",action="save")["review"]["challenge"]
    future = local_desk.monotonic()+125
    monkeypatch.setattr(local_desk,"monotonic",lambda:future)
    with pytest.raises(PermissionError):
        c.send("confirm",action="save",confirm=True,challenge=challenge)
    class Tomorrow(date):
        @classmethod
        def today(cls):
            return date.today()+timedelta(days=1)
    monkeypatch.setattr(local_desk,"date",Tomorrow)
    with pytest.raises(ValueError):
        c.send("resume")
    c = Client(root)
    assert c.send("resume")["trial"]["status"]=="ARCHIVED"
    with pytest.raises(ValueError):
        c.send("turn",text="装裱改到周日")


def test_question_and_scope(tmp_path):
    c = Client(tmp_path/"data")
    first = c.send("ask",text=SCOPE)
    second = c.send("ask",text=SCOPE)
    with pytest.raises(ValueError):
        c.send("answer",question=first["question"],text="包含")
    assert c.send("answer",question=second["question"],text="包含")["trial"]["status"]=="INSUFFICIENT"
    assert not c.d.store.root.exists()
    assert not intake(SCOPE.replace("301","200")).get("question")
    assert intake(SCOPE.replace("301","200")+"，差多少")["question"]
    assert intake("今天有100元，买2件商品每件0.01元，商品打9折")["status"]=="UNKNOWN"
    assert intake("本月有200元，退款100元已到账，买画板250元")["status"]=="UNKNOWN"


def test_event_conflicts():
    rows = [("p","A",-3000,"settled",None),("r","A",2000,"pending","p")]
    def compute(data):
        return funds(dict(A=5000,B=1),data,dict(A=500,B=0))
    assert compute(rows*2)==dict(A=1500,B=1)
    for row in [("p","A",-1,"settled",None),("r","A",2000,"settled","p"),
                ("x","A",1001,"settled","p"),("x","B",1,"settled","p"),
                ("x","A",1,"pending","missing"),("x","A",-1,"pending",None)]:
        with pytest.raises(ValueError):
            compute(rows+[row])
    with pytest.raises(ValueError):
        cost(1,1,9,0)


def test_hard_and_unknown():
    t = intake(GOALS.replace("可选X","必须X"))
    assert t["choices"] and all("X" in c["goals"] for c in t["choices"])
    assert intake("X改为99元",1,t)["status"]=="INFEASIBLE"
    assert options(Comparison(**t["comparison"]),t["roles"],0)["status"]=="UNKNOWN"
    assert intake(GOALS+"，A卡必留110元")["status"]=="INFEASIBLE"
    assert not t.get("plan")


def test_price_revision_store_question_and_replay(tmp_path):
    root = tmp_path/"home"
    c = Client(root)
    c.send("grant",confirm=True)
    c.send("ask",text="上月结余480元，本月新到账90元，预留70元，买3本画册每本180元，商品打9折，另收手续费8元")
    challenge = c.send("review",action="save")["review"]["challenge"]
    c.send("turn",text="每本改为190元")
    with pytest.raises(PermissionError):
        c.send("confirm",confirm=True,action="save",challenge=challenge)
    c.accept("save")
    t = Client(root).send("resume")["trial"]
    assert t["dimensions"]["cash"]["remaining"]==-2100
    for e in t["evidence"]:
        assert e["literal"]==t["sources"][e["turn"]][e["start"]:e["end"]]
    c.send("ask",text=GOALS)
    c.accept("save")
    with pytest.raises(ValueError):
        c.accept("reserve")
    trial = Client(root).send("resume")["trial"]
    assert len(trial["choices"])==3 and not trial["write"]


def test_refund_commit_idempotent(tmp_path):
    c = paid(tmp_path/"same")
    key = c.send("review",action="refund",cash=1000,name="摄影",settled=True,event_id="r1")["review"]["challenge"]
    req = dict(op="confirm",session=c.state["session"],revision=c.state["revision"],
               action="refund",challenge=key,confirm=True)
    assert c.d.run(req)["generation"]==5
    replay = c.d.run(req)
    assert replay["replayed"] and replay["generation"]==5
    assert replay["home"]["balances"][0]["remaining"]==25000
