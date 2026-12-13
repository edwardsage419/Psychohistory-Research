"""Public development only. Keep diagnostic execution separate."""

from contextlib import redirect_stdout
import ast
import io
import json
from pathlib import Path
from statistics import median
import subprocess
import sys
from time import perf_counter
import tracemalloc
from unittest.mock import patch

from psychohistory import semantic_compiler as compiler
from psychohistory.decision_query import RawTurn, replay
from psychohistory.plan_rules import package_bytes
from verify_cg06 import run
from verify_cg07 import DEV, score
from measure_cg06 import bench
from stop_cg07 import verify


def profile(global_search):
    results = []
    original = compiler.compile_trial

    def measured(turns, confirm):
        start = perf_counter()
        r = original(turns, confirm, global_search=global_search)
        elapsed = perf_counter() - start
        ir = r["semantic_ir"]
        results.append(
            (
                elapsed,
                sum(len(options) for e in ir["events"] for options in e.get("candidates", [])),
                ir.get("unexplored_from") is not None,
            )
        )
        return r

    report = io.StringIO()
    with patch.object(compiler, "compile_trial", measured), redirect_stdout(report):
        score(DEV)
    times, counts, cut = zip(*results)
    summary = report.getvalue().splitlines()[-1].split(" ", 1)
    return dict(
        sha256=summary[0],
        metrics=ast.literal_eval(summary[1]),
        median_ms=median(times) * 1000,
        max_ms=max(times) * 1000,
        lexical_candidates=sum(counts),
        truncated=sum(cut),
    )


def measure():
    legacy = json.loads(Path("reports/CG06_DEV_REPLAY.json").read_text())["diagnostic"]
    public = [[row[1], run(row[0])["outcomes"]["@joint"]] for row in legacy]
    examples = [x.split("|")[1] for x in DEV.splitlines()]
    cold = []
    for _ in range(3):
        start = perf_counter()
        subprocess.run(
            [sys.executable, "-c", "from verify_cg06 import run;run(" + repr(examples[3]) + ")"], check=True
        )
        cold.append(perf_counter() - start)
    warm = {}
    for name, example in [("ordinary", examples[1]), ("complex", examples[26])]:
        raw = [RawTurn(example, "b" * 32, 1, 0, 0)]
        samples = []
        for _ in range(100):
            start = perf_counter()
            replay(raw, revision=1)
            samples.append((perf_counter() - start) * 1000)
        warm[name] = dict(median_ms=median(samples), p95_ms=sorted(samples)[94])
    tracemalloc.start()
    for text in examples:
        run(text)
    peak = tracemalloc.get_traced_memory()[1]
    tracemalloc.stop()
    return dict(
        local=profile(False),
        combined=profile(True),
        public=public,
        stop=list(verify()),
        cold_seconds=cold,
        warm=warm,
        peak_python_bytes=peak,
        method_bytes=len(package_bytes()),
        graph=bench(),
    )


if __name__ == "__main__":
    print(json.dumps(measure(), ensure_ascii=False, indent=2))
