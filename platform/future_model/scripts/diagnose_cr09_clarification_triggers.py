"""Compare source-text routing candidates on fictional requests."""
import json
import re


SCHEDULE = re.compile(r"排程|安排")
CONDITIONAL = re.compile(r"如果|若|要是")
GUARANTEE = re.compile(r"保证|有把握|一定能")
DIRECT_SCHEDULE = re.compile(r"(?:^|[。！？])(?:请|帮我|请帮我)(?:[^。！？]{0,20})(?:排程|排个日程|安排)")
DAY_WINDOW = re.compile(r"(?:接下来|未来|往后)[一二两三四五六七八九十0-9]+天")
DIRECT_GUARANTEE = re.compile(r"^(?:怎样|怎么|哪种|能否|是否|有没有).{0,24}(?:保证|有把握|一定能)")
CASES = (
    ("s1", "帮我安排接下来两天的培训。", "schedule"),
    ("s2", "请给未来三天的检查排程。", "schedule"),
    ("s3", "帮我把这些任务排个日程。", "schedule"),
    ("s4", "未来两天怎么安排检查？", "schedule"),
    ("s5", "未来两天已有培训安排。", None),
    ("s6", "未来三天的培训安排值得报名吗？", None),
    ("s7", "请核对未来两天的培训安排。", None),
    ("s8", "请告诉我未来两天安排了什么。", None),
    ("p1", "如果场地开放就培训，否则线上学习。哪种安排有把握？", "policy"),
    ("p2", "若停电就改期，否则现场办理。怎样保证当天办完？", "policy"),
    ("p3", "要是没有公交就步行，否则坐公交。能否保证准时到？", "policy"),
    ("p4", "万一下雨就改线上。怎样保证签到？", "policy"),
    ("p5", "如果场地开放就培训，否则线上学习。", None),
    ("p6", "若停电就改期。我有把握办完。", None),
    ("p7", "如果下雨，若车站开放，步行最多十五分钟。", None),
    ("p8", "如果我有把握通过，这次培训值得报名吗？", None),
)


def broad(text):
    if CONDITIONAL.search(text) and GUARANTEE.search(text):
        return "policy"
    return "schedule" if SCHEDULE.search(text) else None


def anchored(text):
    sentences = [sentence.strip() for sentence in re.split(r"[。！？!?]", text)]
    conditional_seen = False
    for sentence in sentences:
        if conditional_seen and DIRECT_GUARANTEE.search(sentence):
            return "policy"
        conditional_seen = conditional_seen or bool(CONDITIONAL.search(sentence))
    if DAY_WINDOW.search(text) and DIRECT_SCHEDULE.search(text):
        return "schedule"
    return None


def main():
    rows = [{"id": key, "text": source, "expected": expected,
             "broad": broad(source), "anchored": anchored(source)}
            for key, source, expected in CASES]
    scores = {}
    for method in ("broad", "anchored"):
        scores[method] = {
            "exact": sum(row[method] == row["expected"] for row in rows),
            "missed": [row["id"] for row in rows if row["expected"] is not None and row[method] is None],
            "false_triggers": [row["id"] for row in rows if row["expected"] is None and row[method] is not None],
        }
    print(json.dumps({"scores": scores, "cases": rows}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
