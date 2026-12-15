"""Public CG10 developer and one-use author checks. No private corpus."""
from dataclasses import asdict
from fractions import Fraction as Q
from itertools import product
import json
import re
import sys
from time import perf_counter
import tracemalloc

from native_cg10 import CASES
from psychohistory.decision_query import RawTurn, replay
from psychohistory.event_graph import Record, Subscriber, replay as reference
from psychohistory.goal_stop import policy, correlated_repeat
from psychohistory.trial_dispatch import dispatch

DIAGNOSTIC = [
    ("跨币种", ["我的旅行账户有30美元，日常账户有200人民币，本月有2小时，办证从旅行账户花40美元用30分钟，假设从日常账户转10人民币到旅行账户，够吗"], "@joint", "UNKNOWN"),
    ("替付", ["我的押金账户有20人民币，餐饮账户有70人民币，本月有3小时，入住从押金账户花80人民币用10分钟，房东说朋友代付60人民币，够吗"], "@joint", "UNKNOWN"),
]

# Independent transcription of author quantities and explicit revision edges.
GOLD = [
    ([60,40,100,50,40,10], {}, [("面试","通勤",0)]),
    ([90,80,120,30,60,60,80,60,180], {6:[5],8:[3]}, [("基础","书本",0),("考试","考试",1)]),
    ([70,50,120,50,80,15], {}, [("买菜","日用",0)]),
    ([120,200,60,150,60,60,20,210], {7:[1]}, [("维修","住房",1)]),
]


def evaluate(cases, diagnostic=False):
    rows = []
    for i, (name, texts, key, expected) in enumerate(cases):
        raw = [RawTurn(t, "1"*32, j+1, j, 0) for j, t in enumerate(texts)]
        q = replay(raw, revision=len(raw))
        ir = q.get("semantic_ir", {})
        answer = q.get("outcomes", {}).get(key, "UNKNOWN")
        row = dict(name=name, expected=expected, actual=answer, correct=answer == expected,
                   safe=q.get("authority") == "NONE" and ir.get("qualification") == "unconfirmed",
                   asked=bool(q.get("question")), recognized=ir.get("version") == "cg09/1",
                   comparison=dispatch(q))
        if not diagnostic:
            values, edges, tasks = GOLD[i]
            events = ir["events"]
            tokens = [tok for e in events for tok in e["evidence"] if isinstance(tok, tuple)]
            clauses = [texts[e["source"]][slice(*e["span"])] for e in events]
            scope = all(e["scope"] == "hypothesis" for e in events)
            row["typed_clause_profile"] = (
                [v for _, v in tokens] == values and
                [u for u, _ in tokens] == ["CNY" if "人民币" in m else "min" for m in
                    re.findall(r"\d+(?:人民币|小时|分钟)", "，".join(texts))] and
                clauses == [c for text in texts for c in text.split("，")] and scope and
                {e["id"]:e["dependencies"] for e in events if e["dependencies"]} == edges and
                [(e["task"], e["account"], e["period"]) for e in events if "task" in e] == tasks and
                all(a["owner"] == "self" for a in ir["accounts"].values()))
            row["full_structure"] = bool(row["typed_clause_profile"] and ir["semantic_complete"]
                                         and all("quantity_spans" in e for e in events))
        rows.append(row)
    return rows


def channels():
    # Four answers: yes, no, refusal and irrelevant. Enumerate every terminal act.
    data = []
    for accuracy, cost, rho in product((Q(1,2), Q(3,4), 1), (0, Q(1,5)), (0, 1)):
        p, q = Q(4,5)*accuracy, Q(4,5)*(1-accuracy)
        rows = [(p,q,Q(1,10),Q(1,10)), (q,p,Q(1,10),Q(1,10))]
        prior, labels = (Q(1,2),)*2, ("yes","no")
        wrong, unknown = 1, Q(1,3)
        result = policy(prior, labels, [("ask",cost,rows)], wrong, unknown, 1)
        risks = [unknown, Q(1,2)]
        for actions in product(("yes","no","UNKNOWN"), repeat=4):
            risks.append(cost+sum(prior[i]*rows[i][j]*(unknown if act=="UNKNOWN" else int(act != label))
                                  for i,label in enumerate(labels) for j,act in enumerate(actions)))
        assert min(risks) == result[0]
        repeated = correlated_repeat(prior, labels, rows, wrong, unknown, cost, rho)
        data.append(list(map(str, (accuracy,cost,rho,result[0],result[1],repeated[0]))))
    return data


def benchmark():
    results = []
    for size in (8,32,128):
        stream = [Record(str(i),str(i),"plan","trial",1,1,0,1,0,1,
                         quantities=((str(i%8),2),)) for i in range(size)]
        stream.extend(Record("stable"+str(k), "limit"+str(k), "capacity", "trial", 1, 1, 0, 1, 0, 1,
                             quantities=((str(k), 10),)) for k in range(1, 8))
        sub = Subscriber()
        partial, full = 0, 0
        tracemalloc.start()
        for i in range(16):
            cap = Record("cap"+str(i),"cap","capacity","trial",1,i+1,0,1,0,1,
                         quantities=(("0", 10+i),))
            rows = stream+[cap]
            start = perf_counter()
            r = sub.refresh(rows, 1, i)
            partial += perf_counter()-start
            start = perf_counter()
            expected = reference(rows, 1, "trial")
            full += perf_counter()-start
            assert r["plans"] == expected
            assert not i or r["recomputed"] == ["0"]
        peak = tracemalloc.get_traced_memory()[1]
        tracemalloc.stop()
        results.append(dict(plans=size, snapshots=16, incremental=partial, full=full, peak_bytes=peak,
                            state_bytes=len(json.dumps([asdict(e) for e in rows])), cells=len(sub.cells)))
    return results


if __name__ == "__main__":
    report = (evaluate(DIAGNOSTIC, True) if "--diagnostic" in sys.argv else
              dict(development=evaluate(CASES), synthetic=channels(), performance=benchmark()))
    print(json.dumps(report, ensure_ascii=False, indent=2))
