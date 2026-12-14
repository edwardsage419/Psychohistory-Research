"""Secondary author diagnostic. Independent nested-loop allocations, no production ledger."""
from itertools import product
from time import perf_counter
import json
import tracemalloc

from psychohistory.portfolio import Job, Account, Window, solve


def reference(a,b,t,u,transfer,late):
    # A has two unit chunks due by month 2 and must pay in month 1.
    # B is a one-period competitor. C can only follow B.
    scores = []
    for split, start, c in product((-1,0,1,2),(-1,0,1),(False,True)):
        if c and start != 0:
            continue
        first = max(split,0) + (start == 0)
        second = (2-split if split >= 0 else 0) + (start == 1) + c
        if first > t or second > u:
            continue
        if a-transfer-2*(split>=0) < 0:
            continue
        open_b = b+transfer-2*(start==0)
        if open_b < 0 or open_b + (0 if late else 2) - 2*(start==1) - c < 0:
            continue
        scores.append(4*(split>=0)+3*(start>=0)+2*c)
    return max(scores, default=None)


def measure():
    jobs = [("a",Job("A",0,1,2,2,mandatory=False,value=4,pay_by=0,split_unit=1)),
            ("b",Job("B",0,1,1,2,mandatory=False,value=3)),
            ("b",Job("C",1,1,1,1,("B",),False,2))]
    count = steps = merged = pruned = 0
    failures = []
    start = perf_counter()
    tracemalloc.start()
    for args in product(range(4), range(3), range(4), range(4), range(2), (False,True)):
        a,b,t,u,move,late = args
        accounts = {"a":Account("x","USD",a,(Window(0),)*2),
                    "b":Account("x","USD",b,(Window(0), Window(0,late=2) if late else Window(0,early=2)))}
        result = solve(accounts,[t,u],jobs,[("a","b",0,move)],utility=True)
        expected = reference(*args)
        actual = (result["witness"] or {}).get("score")
        if expected != actual or not result["complete"]:
            failures.append([args,expected,actual])
        steps += result["steps"]
        merged += result["merged"]
        pruned += result["pruned"]
        count += 1
    accounts = {"a":Account("x","USD",10,(Window(0),)*2)}
    equal = [("a",Job(str(i),0,1,1,1,mandatory=False,value=1)) for i in range(10)]
    runs = []
    for limit in (25,20000):
        result = solve(accounts,[4,4],equal,limit=limit,utility=True)
        assert not result["complete"] or result["witness"]["score"] == 8
        runs.append(dict(limit=limit,score=result["witness"]["score"],
                         **{k:result[k] for k in ("steps","merged","complete","upper_bound")}))
    peak = tracemalloc.get_traced_memory()[1]
    tracemalloc.stop()
    return dict(cases=count, errors=failures, steps=steps, merged=merged, pruned=pruned,
                repeated_jobs=runs, peak_bytes=peak,seconds=perf_counter()-start)


if __name__ == "__main__":
    print(json.dumps(measure(),indent=2))
