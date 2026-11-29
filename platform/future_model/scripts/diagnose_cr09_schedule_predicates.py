"""Compare predicate scopes using paired fictional schedule requests."""
import json
import re

from diagnose_cr09_schedule_intents import CASES, action_directed

COMPLETED_MODIFIER = re.compile(r"^(?:请帮我|帮我|请)(?:安排|排)(?:好|完)的")
INDIRECT = re.compile(
    r"^(?:请给[^。！？]+排程[。！？]?$|(?:能|可以)帮我把[^。！？]+排在[^。！？]+吗[？?]?$)"
)
PAIRS = (
    ("帮我安排好周末的搬家日程。", "帮我安排好的搬家日程是什么？"),
    ("请安排明天的检修。", "请排除明天无法完成的检修。"),
    ("请给下周的现场检查排程。", "请告诉我下周检查的现有排程。"),
    ("能帮我把面谈排在周五吗？", "能帮我查一下面谈排在周五几点吗？"),
    ("帮我重新排这周的活动。", "帮我重新排过的活动在哪天？"),
    ("帮我安排已完成检修的设备复查。", "帮我安排完的复查项目有哪些？"),
)


def predicate_directed(text):
    if COMPLETED_MODIFIER.match(text) or text.startswith(("请排除", "帮我排除", "请帮我排除")):
        return False
    return action_directed(text) or bool(INDIRECT.match(text))


def main():
    rows = []
    for pair_id, pair in enumerate(PAIRS, 1):
        for text, expected in zip(pair, (True, False), strict=True):
            rows.append({"pair": pair_id, "text": text, "expected": expected,
                         "action_directed": action_directed(text), "predicate_directed": predicate_directed(text)})
    scores = {
        method: {
            "correct": sum(row[method] == row["expected"] for row in rows),
            "false_triggers": [row["pair"] for row in rows if row[method] and not row["expected"]],
            "misses": [row["pair"] for row in rows if not row[method] and row["expected"]],
        }
        for method in ("action_directed", "predicate_directed")
    }
    previous = [example for group in CASES.values() for example in group]
    rerun = {method.__name__: sum(method(text) == expected for text, expected in previous)
             for method in (action_directed, predicate_directed)}
    print(json.dumps({"scores": scores, "previous_batch_correct": rerun, "cases": rows},
                     ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
