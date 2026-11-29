"""Compare method discovery on author-created expressions and decision scenarios."""
import argparse
import json
from pathlib import Path
from statistics import median
import sys
from time import perf_counter_ns


GATE = "c028_interval_feasibility@1.0.0"
PARETO = "pareto@1.0.0"
WEIGHT = "weight_sensitivity@1.0.0"
REGRET = "C029@1.0.0"
INTERVAL = "C030@1.0.0"
TIMING = "timing_actions@1.0.0"

# Author-created examples, with no independent holdout. A family specifies the
# presentation, while scenario and expected method keys mark the semantic task.
CASES = [
    ("fixed", "materials", "判断方案是否违反底线", (GATE,)),
    ("fixed", "housing", "比较各目标的优势", (PARETO,)),
    ("fixed", "insurance", "比较最坏情景的后悔值", (REGRET,)),
    ("request", "clinic", "请检查几个排班办法能否满足硬性要求", (GATE,)),
    ("request", "hiring", "想看看各项指标之间各有长短的地方", (PARETO,)),
    ("request", "school", "帮我分析偏好重要程度调整之后的排序", (WEIGHT,)),
    ("request", "renovation", "想看看最糟情况下哪种装修安排机会损失更小", (REGRET,)),
    ("request", "shipping", "请核算极端情况下的遗憾在效用浮动范围内会有多大", (INTERVAL,)),
    ("request", "calendar", "麻烦对比今天交回执和延后再交", (TIMING,)),
    ("question", "scheduling", "哪些安排过不了硬约束的下限？", (GATE,)),
    ("question", "commute", "如何权衡多个维度的取舍？", (PARETO,)),
    ("question", "catering", "到底调整了权重会不会重排首选？", (WEIGHT,)),
    ("question", "equipment", "哪个型号在极端情况下的机会损失更小？", (REGRET,)),
    ("question", "travel", "要不要马上订，还是再等等？", (TIMING,)),
    ("multiple", "work-study", "先判断底线能否达标；再看各目标的优劣。", (GATE, PARETO)),
    ("multiple", "renovation-loan", "比较多项目标的取舍，接下来看看权重变动对首选的影响。", (PARETO, WEIGHT)),
    ("negated", "housing", "我不想比较多项指标的长短", ()),
    ("negated", "calendar", "请先别看现在办还是再等等", ()),
    ("quoted", "insurance", "同事念过『开篇。比较最坏情景的后悔值。』", ()),
    ("quoted-option", "maintenance", "请比较「马上等一等」和「后来」的各项目标取舍", (PARETO,)),
    ("typed-range", "insurance", "请比较接下来一年的时间范围内最糟情景的后悔值", (REGRET,)),
    ("reported", "hiring", "老板想看看各项指标之间各有长短的地方", ()),
    ("hypothetical", "training", "若是明天拿到准入证明，我想比较多个维度的取舍", ()),
    ("incidental", "equipment", "这个排名又换了，权重在纸上。", ()),
    ("incidental", "shipping", "今天的邮件建议推迟到货。", ()),
    ("incidental", "materials", "上限预设好了，明明上次就达标了。", ()),
    ("indirect", "calendar", "这件事拖两天会不会划不来？", (TIMING,)),
    ("indirect", "catering", "预算能咬得住么？", (GATE,)),
]


def concept_bag(text):
    from psychohistory.decision_method_goals import concept_mentions, matching_methods

    return set(matching_methods({concept for concept, _ in concept_mentions(text)}))


def candidates(text):
    from psychohistory.decision_knowledge import discover_knowledge
    from psychohistory.decision_language import interpret

    reading = interpret(text, compose=True)
    result = discover_knowledge(text, semantic=reading["semantic"])
    assert result["authority"] == "NONE"
    assert all(row["authority"] == "NONE" and row["status"] in {"NEEDS_SCOPE", "REVIEW_REQUIRED"}
               for row in result["methods"])
    assert all(card["decision_evidence"] == "NOT_QUALIFIED" for row in result["methods"]
               for card in row.get("reference_cards", ()))
    return {row["method"] for row in result["methods"]}


def replay(algorithm):
    elapsed, failures = [], []
    true_positives = false_positives = missing = 0
    for family, scenario, text, expected in CASES:
        start = perf_counter_ns()
        actual = algorithm(text)
        elapsed.append((perf_counter_ns() - start) / 1e6)
        expected = set(expected)
        true_positives += len(expected & actual)
        false_positives += len(actual - expected)
        missing += len(expected - actual)
        if actual != expected:
            failures.append({"family": family, "scenario": scenario, "text": text,
                             "missing": sorted(expected - actual), "unexpected": sorted(actual - expected)})
    return {"exact_cases": len(CASES) - len(failures), "total": len(CASES), "expected_hits": true_positives,
            "false_candidates": false_positives, "missing_candidates": missing,
            "median_ms": round(median(elapsed), 4), "failures": failures}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--checkout", type=Path, help="Run the same native pipeline at this repository root")
    args = parser.parse_args()
    platform = args.checkout / "platform/future_model" if args.checkout else Path(__file__).resolve().parents[1]
    sys.path.insert(0, str(platform.resolve() / "src"))
    report = {"evidence": "AUTHOR_SYNTHETIC_DEVELOPMENT", "native": replay(candidates)}
    if not args.checkout:
        report["unscoped_concept_bag"] = replay(concept_bag)
    encoded = json.dumps(report, ensure_ascii=False, indent=2)
    if args.output:
        args.output.write_text(encoded + "\n", encoding="utf-8")
    else:
        print(encoded)
