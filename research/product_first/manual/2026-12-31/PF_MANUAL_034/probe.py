"""PF34: synthetic development diagnostics. Run from platform/future_model with PYTHONPATH=src."""
import json
import platform
from pathlib import Path
from tempfile import TemporaryDirectory
from collections import Counter
import pydantic
from psychohistory.local_desk import Desk

def check_budget(desk, text, expected):
    s = desk.run({"op":"open"})
    r = desk.run(dict(op="ask",session=s["session"],revision=s["revision"],text=text))
    trial = r["trial"]
    actual = trial.get("dimensions",{}).get("cash",{}).get("remaining")
    status = trial["status"]
    assert not r["authorized"] and not r["generation"] and not trial.get("write")
    target = "INSUFFICIENT" if expected < 0 else "TOTAL_ONLY"
    result = ("false_sufficient" if expected < 0 and status == "TOTAL_ONLY" else
              "exact" if actual == expected * 100 and status == target else
              "unknown" if status == "UNKNOWN" else "other")
    return [text,expected*100,actual,status,result]

def budgets(root):
    d=Desk(root)
    groups={"pending":[],"available":[],"unit_price":[],"total_price":[]}
    for price in (300,301,400,500,501):
        groups["pending"].append(check_budget(d,f"本月有500元，其中200元未到账，买书架{price}元，够吗？",300-price))
        groups["available"].append(check_budget(d,f"本月可用300元，另有200元未到账，买书架{price}元，够吗？",300-price))
    for cost in (200,250,251,300,501):
        groups["unit_price"].append(check_budget(d,f"本周可用500元，买两把椅子每把{cost}元，够吗？",500-2*cost))
        groups["total_price"].append(check_budget(d,f"本周可用500元，买椅子共{2*cost}元，够吗？",500-2*cost))
    return {k:dict(summary=Counter(r[-1] for r in rows),rows=rows) for k,rows in groups.items()}

def journey(root,paid):
    d=Desk(root)
    state={}
    def run(op,**kw):
        nonlocal state
        state=d.run(dict(op=op,**{k:state[k] for k in ("session","revision") if k in state},**kw))
        return state
    def approve(action,**kw):
        challenge=run("review",action=action,**kw)["review"]["challenge"]
        return run("confirm",action=action,challenge=challenge,confirm=True)
    def attempt(op,**kw):
        try:
            r=run(op,**kw)
            return (r.get("trial") or {}).get("status")
        except (ValueError, PermissionError) as e:
            return str(e)
    run("open")
    initial=run("ask",text="周六9:00到12:00主卡500人民币，周日9:00到12:00主卡500人民币，摄影200人民币1小时限周六，装裱240人民币1小时限周六依赖摄影")
    assert initial["trial"]["status"]=="SCHEDULED"
    run("grant",confirm=True)
    approve("save")
    if paid is not None:
        approve("reserve")
        approve("report",name="摄影",cash=paid)
        approve("feedback",name="摄影",minutes=60)
        approve("withdraw",name="摄影")
        assert state["home"]["actual"]["摄影"]["cash"]==paid and not state["home"]["feedback"]
        approve("release")
    d=Desk(root)
    state={}
    run("open")
    run("resume")
    home=state["home"]
    assert not home["held"]
    if paid is not None:
        assert [x["remaining"] for x in home["balances"]]==[50000-paid,50000]
    result=attempt("turn",text="装裱改到周日")
    if result=="SCHEDULED":
        assert any(x["name"]=="装裱" and x["day"]=="周日" for x in state["trial"]["schedule"])
    assert home==run("open")["home"]
    run("resume")
    reserve=attempt("review",action="reserve") if paid is not None else None
    return dict(paid=paid,held=home["held"],balances=home["balances"],remaining_move=result,
                original_reserve_review=reserve,history_preserved=True)

def persistence(root):
    d=Desk(root)
    state={}
    def run(op,**kw):
        nonlocal state
        state=d.run(dict(op=op,**{k:state[k] for k in ("session","revision") if k in state},**kw))
        return state
    run("open")
    run("ask",text="本月有500元，其中200元未到账，买书架400元，够吗？")
    run("grant",confirm=True)
    challenge=run("review",action="save")["review"]["challenge"]
    run("confirm",action="save",challenge=challenge,confirm=True)
    d=Desk(root)
    state={}
    run("open")
    r=run("resume")
    try:
        run("review",action="reserve")
        reserve="review accepted"
    except (ValueError,PermissionError) as exc:
        reserve=str(exc)
    return dict(status=r["trial"]["status"],remaining=r["trial"]["dimensions"]["cash"]["remaining"],
                actions=[x["action"] for x in r["home"]["history"]],reserve=reserve)

with TemporaryDirectory() as folder:
    path=Path(folder)
    print(json.dumps(dict(python=platform.python_version(),pydantic=pydantic.__version__,
        budget=budgets(path/"budget"),persistence=persistence(path/"storage"),
        history=[journey(path/str(p),p) for p in (None,20000,26000,31000)]),
        ensure_ascii=False,indent=2))
