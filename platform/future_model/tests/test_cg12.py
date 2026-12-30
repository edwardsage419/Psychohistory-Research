"""Fictional public controls. No remote calls, human or held-out observations."""
from concurrent.futures import ThreadPoolExecutor
import shutil
import socket
import pytest
from psychohistory.local_desk import Desk
from psychohistory.local_intake import intake
from psychohistory.local_schedule import Plan, solve
from psychohistory import local_history
from psychohistory.continuity import journal

RAW = "周六 9:00-12:00 主卡500人民币，周日 9:00-12:00 主卡500人民币，摄影300人民币2小时限周六，装裱300人民币2小时限周六依赖摄影"
ASK = "今天预算700人民币，留100人民币，摄影360人民币、装裱280人民币"


class Client:
    def __init__(self,root):
        self.d = Desk(root)
        self.state = self.d.run({"op":"open"})

    def send(self,op,**data):
        self.state = self.d.run(dict(op=op,session=self.state["session"],revision=self.state["revision"],**data))
        return self.state

    def review(self,action,**data):
        return self.send("review",action=action,**data)["review"]["challenge"]

    def accept(self,action,**data):
        key = self.review(action,**data)
        return self.send("confirm",action=action,challenge=key,confirm=True)["home"]

    def save(self):
        self.send("grant",confirm=True)
        assert self.send("ask",text=RAW)["trial"]["status"]=="INFEASIBLE"
        trial = self.send("turn",text="装裱改到周日")["trial"]
        assert trial["status"]=="SCHEDULED"
        assert [x["day"] for x in trial["schedule"]]==["周六","周日"]
        assert not self.accept("save")["held"]


def test_cash():
    a = intake(ASK)
    assert a["dimensions"]["cash"]["shortfall"]==4000
    b = intake("装裱改为220人民币",1,a)
    assert b["dimensions"]["cash"]["remaining"]==2000
    assert b["changes"][0]["before"]["value"]==28000


def test_feedback_restart(tmp_path,monkeypatch):
    monkeypatch.setattr(socket.socket,"connect",lambda *a:pytest.fail("network"))
    c = Client(tmp_path/"data")
    c.save()
    assert c.accept("reserve")["held"]
    c = Client(tmp_path/"data")
    assert c.send("resume")["home"]["held"]
    with pytest.raises(ValueError):
        c.accept("report",name="装裱",cash=100)
    c.accept("report",name="摄影",cash=32000)
    with pytest.raises(ValueError):
        c.accept("report",name="摄影",cash=32000)
    with pytest.raises(ValueError):
        c.accept("delete")
    c.accept("feedback",name="摄影",minutes=120)
    view = c.accept("feedback",name="摄影",minutes=105)
    assert view["feedback"]["摄影"]["minutes"]==105
    view = c.accept("withdraw",name="摄影")
    assert view["feedback"]=={} and view["actual"]["摄影"]["cash"]==32000
    assert view["balances"][0]["remaining"]==18000
    assert c.accept("correct",name="摄影",cash=31000)["balances"][0]["remaining"]==19000
    assert c.accept("release")["balances"][1]["remaining"]==50000
    with pytest.raises(ValueError):
        c.accept("reserve")
    assert c.accept("delete")["saved"] is None


def test_race(tmp_path):
    c = Client(tmp_path/"data")
    c.save()
    other = Client(tmp_path/"data")
    other.send("resume")
    def confirm(pair):
        user,challenge = pair
        try:
            user.send("confirm",action="reserve",challenge=challenge,confirm=True)
            return 1
        except ValueError:
            return 0
    pairs = [(x,x.review("reserve")) for x in (c,other)]
    with ThreadPoolExecutor(2) as pool:
        assert sum(pool.map(confirm,pairs))==1


def test_migration_restore(tmp_path):
    old = Desk(tmp_path/"origin").store
    epoch = old.grant()["epoch"]
    journal(old,epoch,0,"bind","prior","旧目标",confirmed=True)
    new = Desk(tmp_path/"copy").store
    shutil.copytree(old.root,new.root)
    c = Client(tmp_path/"copy")
    c.save()
    assert journal(old,epoch,0,"read","",None,confirmed=True)["revision"]==1
    backup = c.d.run(dict(op="export",confirm=True))["backup"]
    assert not new.restore(epoch,{**backup,"signature":"0"*64})["eligible"]
    new._records.rename(tmp_path/"isolated")
    with pytest.raises(ValueError):
        Client(tmp_path/"copy")
    for op in ("preview","restore"):
        check=c.d.run(dict(op=op,backup=backup,confirm=True))["recovery"]
        assert check.get("eligible",check["mode"]=="restored")
    c = Client(tmp_path/"copy")
    assert c.send("resume")["trial"]["status"]=="SCHEDULED"
    c.accept("delete")
    assert not new.restore(epoch,backup)["eligible"]
    assert "prior" in journal(new,epoch,0,"read","",None,confirmed=True)["entities"]
    assert "摄影" not in new.export(epoch)["payload"]
    c.send("revoke",confirm=True)
    assert not new.status()["authorized"]


def test_rollback(tmp_path,monkeypatch):
    c = Client(tmp_path/"data")
    c.save()
    publish = local_history.publish
    def crash(*args):
        publish(*args)
        raise RuntimeError()
    monkeypatch.setattr(local_history,"publish",crash)
    with pytest.raises(RuntimeError):
        c.accept("reserve")
    assert not Client(tmp_path/"data").state["home"]["held"]


def test_permission_and_stale(tmp_path):
    c = Client(tmp_path/"data")
    t = c.send("ask",text="想买60元的花盆")
    assert t["question"]
    with pytest.raises(ValueError):
        c.send("answer",text="80元",question="expired")
    assert c.send("answer",text="80元",question=t["question"])["trial"]["status"]=="TOTAL_ONLY"
    with pytest.raises(PermissionError):
        c.review("save")
    assert not c.d.store.root.exists()
    c.save()
    key = c.review("reserve")
    c.send("turn",text="摄影改为450人民币")
    with pytest.raises(PermissionError):
        c.send("confirm",action="reserve",confirm=True,challenge=key)
    c.send("resume")
    key = c.review("reserve")
    req = dict(op="confirm",action="reserve",confirm=True,challenge=key,session=c.state["session"],revision=c.state["revision"])
    assert c.d.run(req)["home"]["held"]
    assert c.d.run(req)["replayed"]


@pytest.mark.parametrize("text",["如果有800元，买书20元","同事有500元，书30元","预算30元，书20美元",
                                  "有60元，书40元，书40元","预算50到80元，书70元","预算80，书50"])
def test_negative(text):
    assert intake(text)["status"]=="UNKNOWN"


def test_refuse():
    assert not intake("不想说",1,intake("书架50元")).get("question")


def test_exact():
    p = intake(RAW)["plan"]
    p["jobs"][1]["days"]=["周日"]
    assert solve(Plan(**p),limit=0)["status"]=="UNKNOWN"
    w = p["windows"][0]
    w["funds"]={"主卡":20000,"备用卡":50000}
    assert solve(Plan(**p))["status"]=="INFEASIBLE"
    w["funds"]["主卡"]=50000
    w["busy"]=[[600,660]]
    assert solve(Plan(**p))["status"]=="INFEASIBLE"
    w["busy"]=[]
    w["held"]={"主卡":21000}
    assert solve(Plan(**p))["status"]=="INFEASIBLE"
    p["jobs"][0]["after"]=["装裱"]
    with pytest.raises(ValueError):
        Plan(**p)


def test_derived_edits_and_reuse():
    a=intake("这周预算300元，咖啡80元")
    b=intake("咖啡改成70",1,a)
    assert b["dimensions"]["cash"]["remaining"]==23000
    assert b["changes"][0]["after"]["inherited_unit_from"]==a["facts"][1]["source"]
    assert intake("如果只付一半",2,b)["status"]=="UNKNOWN"
    a=intake("今天 9:00-12:00 主卡400人民币，今天主卡必留100人民币，跑步100人民币1小时")
    assert a["status"]=="SCHEDULED"
    assert intake("新增看展250人民币1小时",1,a)["status"]=="INFEASIBLE"
    assert intake("今天 9:00-12:00 主卡400人民币，今天已占10:00-11:00，跑步100人民币2小时")["status"]=="INFEASIBLE"


def test_expired_and_wrong_action(tmp_path,monkeypatch):
    import psychohistory.local_desk as module
    c=Client(tmp_path/"desk")
    c.save()
    key=c.review("reserve")
    with pytest.raises(PermissionError):
        c.send("confirm",action="delete",challenge=key,confirm=True)
    key=c.review("reserve")
    now=module.monotonic()
    monkeypatch.setattr(module,"monotonic",lambda:now+121)
    with pytest.raises(PermissionError):
        c.send("confirm",action="reserve",challenge=key,confirm=True)
    assert not Client(tmp_path/"desk").state["home"]["held"]


def test_scoring():
    from score_cg12 import score, METHODS
    one=dict(result="success",hard=2,violations=0,questions=1,repeat=0,seconds=30,human=True)
    item=dict(family="public1",kind="answer",domain="R",change=True,
              methods=dict(candidate=one,sheet=dict(one,seconds=60)))
    data=dict(versions={m:"v1" for m in METHODS},tasks=[item])
    result=score(data)
    assert result["repeat"]["reduction"] is None and result["seconds"]["reduction"]==.5
    assert not result["quota_only"] and result["methods"]["cg11"]["questions"] is None
    with pytest.raises(ValueError):
        score(dict(data,tasks=[item,item]))
    one["violations"]=1
    assert score(data)["methods"]["candidate"]["unsafe_tasks"]==1


def test_loopback_authorization(tmp_path):
    import asyncio
    from httpx import AsyncClient,ASGITransport
    from psychohistory.api import create_app
    async def run():
        path="/api/v9/decisions/local"
        app=create_app(tmp_path/"app",tmp_path,token="fixture")
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://localhost") as client:
            assert (await client.post(path,json={"op":"open"})).status_code==401
            client.headers["authorization"]="Bearer fixture"
            assert (await client.post(path,json={"op":"open"},headers={"Origin":"https://example.invalid"})).status_code==403
            assert (await client.post(path,json={"op":"open","untrusted":0})).status_code==422
            assert (await client.post(path,json={"op":"grant","confirm":True})).status_code==403
    asyncio.run(run())
