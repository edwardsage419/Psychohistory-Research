"""Identical public inputs and consent actions via authenticated HTTP, CLI and rendered Web."""
import asyncio
import json
from pathlib import Path
from shutil import which
from subprocess import PIPE, Popen
import sys
from tempfile import TemporaryDirectory

from cg12_base import replay_api, ROOT, V09_PREFIX
from v07_offline_check import OFFLINE_BOOTSTRAP
from verify_cg13 import BASE, BUDGETS, BOOK, CARD, GOALS, SCOPE, verify


async def exercise(send):
    state = {}
    async def request(op,**kw):
        nonlocal state
        if op!="open":
            kw.update(session=state["session"],revision=state["revision"])
        if op=="answer":
            kw.update(question=state["question"])
        state = await send(dict(op=op,**kw))
        assert state.get("engine")=="cg13/1",list(state)
        return state["trial"]

    async def approve(action,**kw):
        await request("review",action=action,**kw)
        assert state["review"]["action"]==action
        await request("confirm",action=action,challenge=state["review"]["challenge"],confirm=True)
        return state["home"]

    async def ask(text):
        await request("open")
        return await request("ask",text=text)

    def remaining(t):
        return t["dimensions"]["cash"]["remaining"]

    out = dict(amounts=[],moves=[])
    for text,n in BUDGETS:
        t = await ask(text)
        assert remaining(t)==n and t["status"]==("TOTAL_ONLY" if n>=0 else "INSUFFICIENT")
        assert not state["authorized"] and not state["generation"]
        out["amounts"].append([n,t["status"]])
    b = await ask(BOOK)
    r = await request("turn",text="每本改为190元")
    assert [remaining(b),remaining(r)]==[600,-2100]
    out["revision"] = [remaining(b),remaining(r)]
    for answer,n in (("包含",-100),("另列",19900)):
        assert (await ask(SCOPE))["question"]
        result = await request("answer",text=answer)
        assert remaining(result)==n
        out[answer] = n
    trial = await ask(GOALS)
    names = ["".join(row["goals"]) for row in trial["choices"]]
    diff, = [d for d in trial["differences"] if names[d["origin"]]=="XY" and names[d["target"]]=="YZ"]
    assert diff["extra_cents"]=={"A":-6000,"B":4000} and diff["extra_minutes"]==60
    out["swap"] = diff
    trial = await ask(CARD.replace("未到账","到账未定").replace("用A卡150","用A卡或B卡150")+"，哪些可行")
    assert trial["question"]
    ans = await request("answer",text="未到账")
    assert [r["status"] for r in ans["scenarios"]]==["SHORT","SCHEDULED"]
    revised = await request("turn",text="装订改用B卡")
    assert revised["scenarios"][0]["left"]==dict(A=14000,B=5000)
    out["card"] = revised["scenarios"][0]
    for paid in (None,20000,26000,31000):
        original = await ask(BASE)
        if not state["authorized"]:
            await request("grant",confirm=True)
        await approve("save")
        if paid:
            await approve("reserve")
            await approve("report",name="摄影",cash=paid)
            await approve("feedback",name="摄影",minutes=60)
            await approve("withdraw",name="摄影")
            await approve("release")
        await request("open")
        await request("resume")
        trial = await request("turn",text="装裱改到周日")
        assert trial["status"]=="SCHEDULED" and trial["schedule"][0]==original["schedule"][0]
        assert trial["schedule"][1]["day"]=="周日"
        verify(trial["schedule"],trial["plan"]["jobs"],trial["plan"]["windows"],{"摄影":paid} if paid else {})
        await approve("save")
        await request("open")
        result = await request("resume")
        home = state["home"]
        assert result==trial and not home["held"] and not home["feedback"]
        assert [e["value"] for e in home["history"] if e["action"]=="save"]==[original,trial]
        if paid:
            assert home["actual"]["摄影"]["cash"]==paid
            assert [b["remaining"] for b in home["balances"]]==[50000-paid,50000]
            held = await approve("reserve")
            assert [b["remaining"] for b in held["balances"]]==[50000-paid,26000]
            await approve("release")
        out["moves"].append(dict(paid=paid,actions=[e["action"] for e in home["history"]],
                                 balances=home["balances"],schedule=result["schedule"]))
        if paid==31000:
            refund = dict(name="摄影",event_id="r1",cash=6000)
            pending = await approve("refund",**refund,settled=False)
            assert pending["balances"][0]["remaining"]==19000
            await approve("settle",**refund,settled=True)
            await request("open")
            await request("resume")
            assert state["home"]["balances"][0]["remaining"]==25000
            out["refunded"] = state["home"]["refunds"]
        assert not (await approve("delete"))["saved"]
    return out


async def http():
    async with replay_api(V09_PREFIX,ROOT) as api:
        async def send(body):
            r = await api.client.post(V09_PREFIX+"/local",json=body)
            r.raise_for_status()
            return r.json()
        return await exercise(send)


async def offline():
    with TemporaryDirectory() as tmp, Popen([sys.executable,"-c",OFFLINE_BOOTSTRAP,
            "--data",tmp+"/demo","local-desk"],stdin=PIPE,stdout=PIPE,text=True,encoding="utf-8") as child:
        async def send(body):
            child.stdin.write(json.dumps(body)+"\n")
            child.stdin.flush()
            return json.loads(child.stdout.readline())
        out = await exercise(send)
        child.stdin.close()
        assert child.wait(timeout=15)==0
        return out


def web():
    from browser_v05 import browser_session,post
    from playwright.sync_api import sync_playwright,expect
    labels = dict(save="保存当前方案",reserve="预留整组资源",release="释放未执行预留",report="记录已完成和实付",
                  refund="登记待收退款",settle="记录退款已到账",feedback="记录或更正投入",withdraw="撤回投入反馈",delete="删除本工作台方案及关联历史")
    with TemporaryDirectory() as folder,sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=which("chromium"),args=["--no-sandbox"])
        with browser_session(browser,Path(folder)/"web") as (page,url,token,posts):
            page.goto(url+"/?workflow=local")
            page.get_by_label("本地访问令牌").fill(token)
            page.get_by_role("button",name="连接工作空间").click()
            panel = page.locator(".localDesk")
            expect(panel.get_by_label("安排和条件")).to_be_visible()
            def send(body):
                op = body["op"]
                label = dict(open="重新打开",resume="继续已保存的安排 · 摄影、装裱",ask="开始试算",
                             turn="修改并重算",answer="回答当前追问",grant="允许本机存储").get(op)
                if "text" in body:
                    panel.get_by_label("安排和条件").fill(body["text"])
                if op in ("review","confirm"):
                    label = ("确认" if op=="confirm" else "")+labels[body["action"]]
                    if body["action"]=="refund" and op=="review":
                        panel.get_by_text("原路退款 · 绑定 摄影",exact=True).click()
                        panel.get_by_label("退款编号").fill(body["event_id"])
                        panel.get_by_label("退款金额（主币单位）").fill(str(body["cash"]//100))
                    elif body["action"]=="report" and op=="review":
                        panel.get_by_label("实付金额（主币单位）").fill(str(body["cash"]//100))
                    if "minutes" in body:
                        panel.get_by_label("投入分钟").fill(str(body["minutes"]))
                    if op=="review" and body["action"]=="delete":
                        details = panel.get_by_text("本机数据、备份与恢复",exact=True)
                        if not panel.get_by_role("button",name=label,exact=True).is_visible():
                            details.click()
                result = post(page,"local",panel.get_by_role("button",name=label,exact=True).click,
                              prefix=V09_PREFIX,request_matches=lambda req:req["op"]==op)
                expect(panel).to_be_enabled()
                assert not panel.get_by_role("alert").count()
                t = result.get("trial") or {}
                if op in ("ask","answer","turn") and t.get("dimensions"):
                    n = t["dimensions"]["cash"]["remaining"]
                    expect(panel).to_contain_text(("缺 " if n<0 else "余 ")+str(abs(n)//100))
                if body.get("text")==GOALS:
                    expect(panel).to_contain_text("A卡释放 60 元")
                    page.set_viewport_size(dict(width=390,height=844))
                    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
                return result
            # Drive the same sequence without nesting Playwright's event loop.
            async def adapter(body):
                return send(body)
            flow = exercise(adapter)
            try:
                flow.send(None)
            except StopIteration as done:
                result = done.value
            else:
                raise AssertionError("unexpected suspended browser step")
        browser.close()
        return result


if __name__=="__main__":
    a = asyncio.run(http())
    b = asyncio.run(offline())
    assert a==b
    if "--web" in sys.argv:
        assert a==web()
    print(json.dumps(dict(interfaces=["api","offline"]+(["web"] if "--web" in sys.argv else []),
                          same=True,results=a),ensure_ascii=False,indent=2))
