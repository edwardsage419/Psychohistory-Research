"""Public development only. All cases except cold start are in-process."""

import json
import subprocess
import sys
import tracemalloc
from statistics import median
from tempfile import TemporaryDirectory
from time import perf_counter

from psychohistory.continuity import journal
from psychohistory.decision_query import CONFIRM, RawTurn, replay
from psychohistory.decision_records import DecisionRecords
from psychohistory.frontier import Frontier
from psychohistory.horizon import Job, Window, solve
from psychohistory.semantic_compiler import compile_trial
from verify_cg08 import DEV


def measure():
    groups = {}
    for mode in (False, True, "forest"):
        ms = []
        structures = 0
        candidates = cuts = 0
        for line in DEV.splitlines():
            story, name, price, minutes, _ = line.split("|")
            src = [RawTurn(story, "b" * 32, 1, 0, 0)]
            start = perf_counter()
            ir = compile_trial(src, CONFIRM, global_search=mode)["semantic_ir"]
            ms.append((perf_counter() - start) * 1000)
            candidates += sum(
                len(group) for e in ir["events"] for group in e.get("candidates", [])
            )
            cuts += int(bool(ir.get("unexplored_from")))
            structures += int(
                ir["frame"]["costs"]
                == {name: [None if price == "?" else int(price), int(minutes)]}
            )
        groups[str(mode)] = dict(
            task_pair=structures,
            n=len(ms),
            median_ms=median(ms),
            candidates=candidates,
            cuts=cuts,
        )
    cache = Frontier()
    timings = [[], []]
    statement = (
        "今天预算100美元，时间2小时，预约要40美元和30分钟，打印要20美元和10分钟，够吗"
    )
    for i in range(100):
        turns = [
            RawTurn(statement, "a" * 32, 1, 0, 0),
            RawTurn(f"更正打印费用为{i}美元", "a" * 32, 2, 1, 0),
        ]
        results = []
        for index, state in enumerate((None, cache)):
            start = perf_counter()
            results.append(replay(turns, revision=2, frontier=state))
            timings[index].append((perf_counter() - start) * 1000)
        assert results[0] == results[1]
    plans = []
    for n in (3, 4, 6):
        for memo in (False, True):
            jobs = [
                Job(str(i), 0, n - 1, 30, 5, mandatory=False, value=i + 1)
                for i in range(5)
            ]
            tracemalloc.start()
            start = perf_counter()
            r = solve(
                ("me", "account", "USD"),
                20,
                [Window(60) for _ in range(n)],
                jobs,
                carry=True,
                memo=memo,
                limit=8000,
            )
            elapsed = perf_counter() - start
            peak = tracemalloc.get_traced_memory()[1]
            tracemalloc.stop()
            plans.append(
                dict(
                    n=n,
                    memo=memo,
                    seconds=elapsed,
                    peak_bytes=peak,
                    merged=r["merged"],
                    explored=r["explored"],
                    complete=r["complete"],
                    value=r["witness"]["value"] if r["witness"] else None,
                )
            )
    with TemporaryDirectory() as root:
        db = DecisionRecords(root)
        epoch = db.grant()["epoch"]
        sizes = {}
        for i in range(100):
            journal(db, epoch, i, "bind", f"task{i}", "同名", confirmed=True)
            if i in (0, 9, 99):
                sizes[i + 1] = sum(p.stat().st_size for p in (db._ledger, db._records))
    cold = []
    for _ in range(3):
        start = perf_counter()
        subprocess.run(
            [
                sys.executable,
                "-c",
                "from psychohistory.decision_query import replay,RawTurn;assert replay([RawTurn("
                + repr(statement)
                + ",'b'*32,1,0,0)],revision=1)['outcomes']['@joint']=='PASS'",
            ],
            check=True,
        )
        cold.append(perf_counter() - start)
    return dict(
        chart=groups,
        cold_seconds=cold,
        planning=plans,
        sqlite_bytes=sizes,
        frontier=dict(
            equal=100,
            hits=cache.hits,
            misses=cache.misses,
            median_ms=list(map(median, timings)),
        ),
    )


if __name__ == "__main__":
    print(json.dumps(measure(), indent=2))
