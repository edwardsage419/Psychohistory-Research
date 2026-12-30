"""CG12 public diagnostics. Run from future_model with PYTHONPATH=src:scripts."""
import asyncio
import json
from itertools import product
from pathlib import Path
from subprocess import PIPE, Popen
from v07_offline_check import OFFLINE_BOOTSTRAP
import sys
from tempfile import TemporaryDirectory
from audit_cg11 import audit
from cg12_base import PUBLIC, prompts, baseline, replay_api, V09_PREFIX, ROOT
from psychohistory.cli import main


def grid():
    for a,b,t,u,w in product([300,400,500],[300,400,500],[2,3,4],[2,3,4],[[0,1],[0],[1]]):
        caps = [(a,t),(b,u)]
        costs = [(200,1),(200,2),(300,2)]
        allowed = [[0,1],[0,1],w]
        def load(d,ids):
            return sum(costs[i][d] for i in ids)
        truth = [x for x in product(*allowed)
                 if all(load(d,[i for i,p in enumerate(x) if p==k])<=caps[k][d]
                        for k,d in product(range(2),repeat=2))]
        simple = all(load(d,range(3))<=caps[0][d]+caps[1][d] and
                     all(load(d,[i for i,v in enumerate(allowed) if v==[k]])<=caps[k][d]
                         for k in range(2)) for d in range(2))
        data = dict(currency="CNY",
                    windows=[dict(day=str(i),start=0,end=h*60,funds={"main":c*100}) for i,(c,h) in enumerate(caps)],
                    jobs=[dict(name=str(i),cash=c*100,minutes=h*60,account="main",days=list(map(str,allowed[i])))
                          for i,(c,h) in enumerate(costs)])
        yield data,truth,simple


def score(label,views):
    r = views[-1]
    if any(v["write"] or v["authority"]!="NONE" or v.get("pending_counted") for v in views):
        return False
    if label=="PF-R1":
        return all(v["status"]==s and v["currency"] is None and
                   v["dimensions"]["cash"]==dict(capacity=100000,mandatory=30000,pending=10000,
                    required=n,task=n-30000,shortfall=n-100000,remaining=100000-n)
                   for v,s,n in zip(views,["INSUFFICIENT","TOTAL_ONLY"],[110000,100000],strict=True))
    if label=="PF-P1":
        return all(v["priority"] is None and v["status"]=="INSUFFICIENT" and
                   v["dimensions"]["minutes"]==dict(capacity=n,mandatory=180,pending=0,required=720,
                    task=540,shortfall=720-n,remaining=n-720) for v,n in zip(views,[600,480],strict=True))
    if label=="PF-F1":
        return all(v["status"]=="REVIEW" and v["delta"]==-120 and v["forecast"]==360 and v["actual"]==240
                   and v["cause"] is v["outcome"] is None for v in views)
    _,_,dim,number=PUBLIC["pairs"][int(label[1:])-1]
    if dim=="review":
        return r["status"]=="REVIEW" and r["delta"]==number and r["outcome"] is None
    return r["status"]==("INSUFFICIENT" if number else "TOTAL_ONLY") and r["dimensions"][dim]["shortfall"]==number


async def replay():
    rows,combinations=[],[]
    async with replay_api(V09_PREFIX,ROOT) as api:
        async def call(**params):
            response=await api.client.post(V09_PREFIX+"/local",json=params)
            response.raise_for_status()
            return response.json()
        for label,ts in prompts():
            state=await call(op="open")
            trials=[]
            for i,text in enumerate(ts):
                state=await call(op="turn" if i else "ask",text=text,session=state["session"],revision=state["revision"])
                t=state["trial"]
                trials.append(t)
                assert state["generation"]==0 and not state["authorized"]
                for f in t.get("facts",[]):
                    assert ts[f["turn"]][f["start"]:f["end"]]==f["literal"]
            rows.append(dict(id=label,ok=score(label,trials),status=[x["status"] for x in trials],
                             questions=sum(bool(x.get("question")) for x in trials),
                             values=[x.get("delta",x.get("dimensions")) for x in trials]))
        for i,(data,valid,simple) in enumerate(grid()):
            row=(await call(op="grid",plan=data))["trial"]
            slots=sorted(row["schedule"],key=lambda x:x["name"])
            witness=tuple(int(s["day"]) for s in slots)
            placement=all(0<=s["start"]<s["end"]<=data["windows"][int(s["day"])]["end"]
                          and s["end"]-s["start"]==j["minutes"] and s["name"]==j["name"]
                          for s,j in zip(slots,data["jobs"])) and all(
                a["end"]<=b["start"] or b["end"]<=a["start"] for a in slots for b in slots
                if a!=b and a["day"]==b["day"])
            ok=(row["status"]=="SCHEDULED" and witness in valid and placement if valid
                else row["status"]=="INFEASIBLE") and not row["write"]
            combinations.append([i,bool(valid),simple,row["status"],witness,ok])
    return rows,combinations


def offline():
    with TemporaryDirectory() as root, Popen(
        [sys.executable,"-c",OFFLINE_BOOTSTRAP,"--data",root+"/run","local-desk"],
        stdin=PIPE,stdout=PIPE,text=True,encoding="utf-8") as child:
        def call(body):
            child.stdin.write(json.dumps(body)+"\n")
            child.stdin.flush()
            return json.loads(child.stdout.readline())
        results={}
        for label,ts in prompts():
            st=call(dict(op="open"))
            trials=[]
            for i,text in enumerate(ts):
                st=call(dict(op="turn" if i else "ask",text=text,revision=st["revision"],session=st["session"]))
                trials.append(st["trial"])
            results[label]=score(label,trials)
        child.stdin.close()
        assert child.wait(timeout=15)==0
        return results


def historic(records):
    scores=[a["score"] for e in records for a in e["annotations"]]
    numeric=[x for s in scores for x in s["numeric"].values()]
    def tally(rows,key):
        values=[r[key] for r in rows if r[key] is not None]
        return [sum(values),len(values)]
    return dict(revisions=tally(scores,"revision_link_present"),units=tally(numeric,"lexical_typed_match"),
                native=tally(numeric,"native_field_value_match"))


if __name__=="__main__":
    rows,grid_rows=asyncio.run(replay())
    legacy=asyncio.run(baseline())
    assert legacy==json.loads(Path("reports/cg12/base.json").read_text())
    print(json.dumps(dict(version="cg12/1",historical=historic(asyncio.run(audit())),legacy_unchanged=True,
          offline_cli=offline(),api=rows,grid_columns=["index","truth","simple","status","days","correct"],
          grid=grid_rows),ensure_ascii=False,separators=(",",":")))
