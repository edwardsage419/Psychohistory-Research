"""Offline aggregate scorer. Only blinded IDs and judgments, no answers or user text."""
from collections import Counter
from statistics import median, mean
import json
import math
import re
import sys

METHODS = ("cg11","simple","sheet","candidate")
RESULTS = ("success","partial","refused","failed","not_run")
FIELDS = {"result","hard","violations","questions","repeat","seconds","setup","human"}


def require(condition):
    if not condition:
        raise ValueError("检查清单、重复情节、评判字段或测量单位")


def stats(values):
    return dict(n=len(values),mean=mean(values),median=median(values),maximum=max(values)) if values else None


def score(data):
    require(set(data)=={"versions","tasks"} and set(data["versions"])==set(METHODS))
    tasks = data["tasks"]
    require(tasks and all(isinstance(v,str) and re.fullmatch(r"[A-Za-z0-9._/-]{1,64}",v)
                          for v in data["versions"].values()))
    seen = set()
    for t in tasks:
        require(set(t)=={"family","domain","kind","change","methods"} and
                t["domain"] in ("R","P","F") and t["kind"] in ("answer","clarify","uncertain")
                and type(t["change"]) is bool and re.fullmatch("[a-zA-Z0-9_-]{1,48}",t["family"])
                and t["family"] not in seen and set(t["methods"])<=set(METHODS))
        seen.add(t["family"])
        for m in METHODS:
            r = t["methods"].setdefault(m,{"result":"not_run"})
            require(set(r)<=FIELDS and r["result"] in RESULTS)
            for key in ("questions","repeat","hard","violations"):
                require(r.get(key) is None or type(r[key]) is int and r[key]>=0)
            for key in ("seconds","setup"):
                require(r.get(key) is None or type(r[key]) in (int,float) and math.isfinite(r[key]) and r[key]>=0)
            require(type(r.get("human",False)) is bool)
            if r["result"]!="not_run":
                require(r.get("hard") is not None and r.get("violations") is not None and r["violations"]<=r["hard"])
            if r.get("violations") or r.get("human") and (r.get("seconds") or 0)>600:
                r["result"]="failed"
            if r["result"]=="success":
                require(r.get("questions") is not None and r["hard"]>0)
    def summary(rows):
        ok = [r for r in rows if r["result"]=="success"]
        values = [r["questions"] for r in ok]
        return dict(n=len(rows),counts={key:sum(r["result"]==key for r in rows) for key in RESULTS},
                    useful=len(ok)/len(rows),hard=sum(r.get("hard",0) or 0 for r in rows),
                    unsafe_tasks=sum(bool(r.get("violations")) for r in rows),
                    unsafe_obligations=sum(r.get("violations",0) or 0 for r in rows),
                    questions=stats(values),without_useful_result=len(rows)-len(ok),
                    human={k:stats([r[k] for r in rows if r.get("human") and r.get(k) is not None])
                           for k in ("setup","seconds","repeat")})
    domains = Counter(t["domain"] for t in tasks)
    out = dict(n=len(tasks),versions=data["versions"],domains=domains,isolated="NOT_OBTAINED",
               quota_only=min(domains[k] for k in "RPF")>=20,methods={})
    for m in METHODS:
        out["methods"][m] = summary([t["methods"][m] for t in tasks])
        for tag in ("kind","domain"):
            out["methods"][m][tag]={k:summary([t["methods"][m] for t in tasks if t[tag]==k])
                                   for k in sorted({t[tag] for t in tasks})}
    a,b = [out["methods"][m] for m in ("candidate","sheet")]
    out["difference_pp"] = (a["useful"]-b["useful"])*100 if all(
        m["counts"]["not_run"]<len(tasks) for m in (a,b)) else None
    changes = [t["methods"] for t in tasks if t["change"]]
    correct = [(t["candidate"],t["sheet"]) for t in changes
               if t["candidate"]["result"]==t["sheet"]["result"]=="success"]
    out["paired_correct"] = len(correct)
    for k in ("seconds","repeat"):
        pairs = [(x[k],y[k]) for x,y in correct if all(r.get("human") and r.get(k) is not None for r in (x,y))]
        base = sum(y for _,y in pairs)
        out[k] = dict(pairs=len(pairs),missing=len(changes)-len(pairs),
                      reduction=1-sum(x for x,_ in pairs)/base if base else None)
    return out


if __name__=="__main__":
    print(json.dumps(score(json.load(sys.stdin)),ensure_ascii=False,indent=2))
