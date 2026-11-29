"""Compare clarification triggers across fictional schedule domains."""
import json
import re

from diagnose_cr09_clarification_triggers import anchored

ACTION = re.compile(r"^(?:请帮我|帮我|请)\s*(?P<action>安排|制定|排|重新排)")
INTERROGATIVE = re.compile(r"^(?:未来|接下来|往后)[一二两三四五六七八九十0-9]+天怎么安排")
CASES = {
    "training": (
        ("帮我安排接下来两天的培训。", True),
        ("未来两天怎么安排培训？", True),
        ("请核对未来两天的培训安排。", False),
        ("请告诉我未来两天安排了什么。", False),
    ),
    "maintenance": (
        ("请制定未来三天的检修计划。", True),
        ("请给未来三天的检修排程。", True),
        ("请复核未来三天已经排好的检修计划。", False),
        ("请告诉我未来三天安排了哪些检修。", False),
    ),
    "moving": (
        ("帮我排个搬家日程。", True),
        ("帮我重新排未来两天的搬家任务。", True),
        ("请比较未来两天的搬家安排是否冲突。", False),
        ("帮我安排好的搬家日程是什么？", False),
    ),
    "submission": (
        ("请安排资料提交。", True),
        ("能帮我把提交和领取排在同一天吗？", True),
        ("请检查未来两天的提交安排。", False),
        ("请安排一次未来两天的日程核对。", True),
    ),
}


def action_directed(text):
    return bool(ACTION.match(text) or INTERROGATIVE.match(text))


def main():
    rows = []
    for domain, examples in CASES.items():
        for source, expected in examples:
            rows.append({"domain": domain, "text": source, "expected": expected,
                         "anchored": anchored(source) == "schedule",
                         "action_directed": action_directed(source)})
    scores = {}
    for method in ("anchored", "action_directed"):
        scores[method] = {
            "exact": sum(row[method] == row["expected"] for row in rows),
            "missed": sum(row["expected"] and not row[method] for row in rows),
            "false_triggers": sum(not row["expected"] and row[method] for row in rows),
        }
    print(json.dumps({"scores": scores, "cases": rows}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
