#!/usr/bin/env python3
"""Track 语言. Compare native v0.11 frames and the v0.12 registry candidate.

Run from platform/future_model with PYTHONPATH=src. The cases below are
author-written synthetic development fixtures, visible to the implementer.
"""

import argparse
import json
import os
from pathlib import Path
from statistics import median
import subprocess
import sys
from time import perf_counter_ns

from psychohistory.decision_language import interpret
from psychohistory.decision_parser_registry import RawTurn


# Each row labels operator, quantity surface, subject and guard surface.
CASES = (
    ("strict", "我的步行时间必须低于二十分钟", (("<", "二十分钟", "", ""),)),
    ("inclusive", "等待时间至少五分钟", ((">=", "五分钟", "", ""),)),
    ("symbol", "准确率 >= 92%", ((">=", "92%", "", ""),)),
    ("compound", "步行时间不超过一小时十五分钟", (("<=", "一小时十五分钟", "", ""),)),
    ("named_range", "比较方案甲和方案乙。方案乙的等待时间为六到九分钟。",
     ((None, "六到九分钟", "方案乙", ""),)),
    ("named_measurement", "方案乙的运输距离为两公里", ((None, "两公里", "方案乙", ""),)),
    ("conjunction", "包裹重量低于2千克且运输距离不超过300米",
     (("<", "2千克", "", ""), ("<=", "300米", "", ""))),
    ("shared_guard", "🧭。如果下雨，就步行时间低于二十分钟且等待时间至少五分钟。",
     (("<", "二十分钟", "", "如果下雨"), (">=", "五分钟", "", "如果下雨"))),
    ("single_guard", "如果下雪，就通勤时间最多三十分钟",
     (("<=", "三十分钟", "", "如果下雪"),)),
    ("baseline_suffix", "等待时间五分钟以内", (("<=", "五分钟", "", ""),)),
    ("baseline_option", "比较方案甲和方案乙。方案甲：等待时间五分钟。",
     ((None, "五分钟", "方案甲", ""),)),
    ("question", "等待时间至少五分钟？", ()),
    ("reported", "教练说等待时间至少五分钟。", ()),
    ("quoted", "他说：「等待时间至少五分钟。」", ()),
    ("negated", "不是等待时间至少五分钟。", ()),
    ("wrong_dimension", "等待时间至少五米。", ()),
    ("unparsed_arm", "如果下雪，就等待时间最多十分钟且找个地方休息。", ()),
    ("disjunction", "等待时间至少五分钟或者步行时间最多十分钟", ()),
    ("ambiguous_range_bound", "等待时间最多五到十分钟", ()),
    ("necessary_only", "如果下雪，才等待时间至少五分钟", ()),
)

_OPERATORS = dict(measurement=None, upper_strict="<", upper_inclusive="<=",
                  lower_strict=">", lower_inclusive=">=")


def coordinates(anchor):
    return (anchor["span"]["start"], anchor["span"]["end"]) if anchor else ()


def expected_rows(text, labels):
    def span(surface):
        if not surface:
            return ()
        if text.count(surface) != 1:
            raise ValueError(f"Ambiguous development label {surface!r}")
        start = text.index(surface)
        return start, start + len(surface)

    return {(op, span(quantity), subject, span(guard)) for op, quantity, subject, guard in labels}


def native_v11(text):
    rows = set()
    for frame in interpret(text, compose=True)["semantic"]["frames"]:
        expression = frame.get("quantity_expression")
        if (not frame["concept"] or not expression or frame["actor"] or frame["ambiguous_subject"]
                or frame["epistemic"] != "ASSERTED" or frame["modality"] == "PREFERENCE"
                or frame["operator"] not in _OPERATORS.values()
                or frame["guard"] and frame["polarity"] != "when_true"):
            continue
        rows.add((frame["operator"], coordinates(expression["anchor"]), frame["subject"],
                  coordinates(frame["guard"])))
    return rows


def first_quantity(text):
    """A weak baseline that emits the first recognized quantity without attachments."""
    from psychohistory.decision_language import _lexical_candidates

    from hashlib import sha256

    digest = sha256(text.encode("utf-8")).hexdigest()
    for item in _lexical_candidates(text, digest, compose=True):
        if item["kind"] == "quantity":
            return {(None, coordinates(item), "", ())}
    return set()


def candidate(registry, text):
    [reading] = registry.propose(RawTurn(text, "development", 1, 0, 1))
    if reading["authority"] != "NONE" or reading["status"] != "NEEDS_CONFIRMATION":
        raise RuntimeError(f"Unexpected development parser result {reading['status']}")
    return {
        (_OPERATORS[row["kind"]], coordinates(row["parts"]["quantity"]),
         row["parts"].get("subject", {}).get("source", ""), coordinates(row["parts"].get("guard")))
        for row in reading["candidates"]
    }


def evaluate(read):
    results = {}
    durations = []
    for name, text, labels in CASES:
        expected = expected_rows(text, labels)
        started = perf_counter_ns()
        actual = read(text)
        durations.append(perf_counter_ns() - started)
        results[name] = {"expected": len(expected), "matched": len(expected & actual),
                         "extra": len(actual - expected), "exact": expected == actual}
    return {
        "case_count": len(results),
        "exact_cases": sum(row["exact"] for row in results.values()),
        "matched_readings": sum(row["matched"] for row in results.values()),
        "expected_readings": sum(row["expected"] for row in results.values()),
        "extra_readings": sum(row["extra"] for row in results.values()),
        "negative_cases_with_readings": sum(not row["expected"] and bool(row["extra"])
                                            for row in results.values()),
        "median_parse_and_projection_ms": round(median(durations) / 10**6, 3),
        "by_case": results,
    }


def main():
    args = argparse.ArgumentParser(description=__doc__)
    mode = args.add_mutually_exclusive_group(required=True)
    mode.add_argument("--baseline-src", type=Path, help="src directory from the fixed v0.11 checkout")
    mode.add_argument("--baseline-only", action="store_true")
    options = args.parse_args()
    if options.baseline_only:
        print(json.dumps(evaluate(native_v11), ensure_ascii=False))
        return

    from psychohistory.decision_parser_registry import compositional_registry

    baseline = subprocess.check_output(
        [sys.executable, str(Path(__file__).resolve()), "--baseline-only"],
        env={**os.environ, "PYTHONPATH": str(options.baseline_src.resolve())}, text=True,
    )
    registry = compositional_registry()
    result = {
        "track": "语言",
        "partition": "author_written_development",
        "v0.11_native_frames": json.loads(baseline),
        "v0.12_native_frames": evaluate(native_v11),
        "first_quantity_baseline": evaluate(first_quantity),
        registry.describe()[0]["key"]: evaluate(lambda text: candidate(registry, text)),
    }
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
