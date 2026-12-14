import json
import tracemalloc
from itertools import product
from time import perf_counter
from verify_cg09 import oracle
from psychohistory.portfolio import Account, Job, Window, solve


def measure():
    start = perf_counter()
    tracemalloc.start()
    errors = []
    steps = merged = pruned = 0
    for a,b,time,late in product(range(6), range(6), range(4), (False,True)):
        accounts = {
            "a":Account("self","CNY",a,(Window(0),)*2),
            "b":Account("self","CNY",b,(Window(0),Window(0,late=2 if late else 0,early=0 if late else 2))),
        }
        jobs = [("a",Job("A",0,1,2,3,mandatory=False,value=3)),
                ("b",Job("B",0,1,1,4,("A",),False,5))]
        r = solve(accounts,[time]*2,jobs,utility=True)
        assert r["complete"]
        errors.append(abs(r["witness"]["score"] - oracle(a,b,time,late)))
        steps += r["steps"]
        merged += r["merged"]
        pruned += r["pruned"]
    peak = tracemalloc.get_traced_memory()[1]
    tracemalloc.stop()
    return dict(n=len(errors), maximum=max(errors), wrong=sum(map(bool,errors)),
                steps=steps, merged=merged, pruned=pruned, peak_bytes=peak, seconds=perf_counter()-start)


if __name__ == "__main__":
    print(json.dumps(measure()))
