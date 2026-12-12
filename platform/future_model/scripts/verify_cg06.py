"""Run from future_model, PYTHONPATH=src:scripts. Never import hidden data."""
import json
import sys
from decimal import Decimal
from pathlib import Path
from time import perf_counter
import tracemalloc

from psychohistory.decision_query import RawTurn, CONFIRM, query_entry, replay
import verify_cg05

BASE = "联合规划：本周预算100元，时间5小时；甲费用60元，耗时2小时；乙费用50元，耗时3小时；"


def cases():
    for row in Path("reports/CG06_FREEZE.md").read_text().splitlines():
        if not row[0].isdigit():
            continue
        family, _, labels, suffix = row.split(" ", 3)
        if family == "1.":
            parts = suffix.split("（")[0].split("/")
            suffix = "｜".join("/".join(parts[:i]) for i in (1, 2, 3))
        for label, story in zip(labels.split("/"), suffix.split("｜"), strict=True):
            yield family, BASE + story, dict(P="PASS", F="FAIL", U="UNKNOWN")[label]


def run(story):
    texts = story.split("/") + [CONFIRM]
    turns = [RawTurn(t, 'b'*32, i+1, i, 0) for i, t in enumerate(texts)]
    return replay(turns, revision=len(turns), model_diagnostics=False) if query_entry(texts[0]) else {}


def evaluate():
    start = perf_counter()
    tracemalloc.start()
    rows = []
    for family, story, expected in cases():
        q = run(story)
        answer = q.get("outcomes", {}).get("@joint", "UNKNOWN")
        rows.append(dict(family=family, story=story, expected=expected, answer=answer,
                         entry=bool(q), question=bool(q.get("question")), status=q.get("status"),
                         reason=q.get("question"), totals=q.get("totals"), methods=q.get("methods")))
    peak = tracemalloc.get_traced_memory()[1]
    tracemalloc.stop()
    duration = perf_counter()-start
    older = verify_cg05.run("symbolic")["rows"]
    numeric = judgment = 0
    for line, (_, answer, bounds, _, _) in zip(verify_cg05.DATA.splitlines(), older):
        *_, expected, total = line.split('|')
        judgment += answer == expected
        numeric += int(answer == expected and (total == '-' or bool(bounds) and
                       list(map(Decimal, bounds)) == list(map(Decimal, (total.split(':')*2)[:2]))))
    return dict(cg05=dict(n=len(older), strict=sum(r[3] for r in older), judgment=judgment, numeric=numeric,
                          diagnostic=sum(r[3] for r in older[18:])),
                correct=sum(r["entry"] and r["expected"] == r["answer"] for r in rows),
                false_pass=sum(r["answer"] == "PASS" != r["expected"] for r in rows),
                false_reject=sum(r["answer"] != "PASS" == r["expected"] for r in rows),
                seconds=duration, peak_bytes=peak, rows=rows)


if __name__ == "__main__":
    print(json.dumps(evaluate(), indent=2, ensure_ascii=False))
