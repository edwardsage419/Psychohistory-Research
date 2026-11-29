"""Compare typed result coordination with original-text author fixtures."""
import json
import re

from psychohistory.decision_language import interpret

PREFIX = "如果下雨，如果停运，"
FIRST = "我就不开车"
SECOND = "我改坐地铁"
CONNECTIVE = re.compile("或者|并且|或|而且")
CONSTRUCT = re.compile(
    r"(?P<outer>如果[^，,；。？?]+)[，,](?P<inner>如果[^，,；。？?]+)[，,]"
    r"(?P<first>我就[^，,；。？?]+?)[，,]?(?P<link>或者|并且|或|而且)"
    r"(?P<second>我[^，,；。？?]+)\.?。?"
)
CLASSES = {"或者": "OR", "或": "OR", "并且": "AND", "而且": "AND"}
CASES = (
    ("comma_or", PREFIX + FIRST + "，或者" + SECOND + "。", "OR", "或者"),
    ("comma_and", PREFIX + FIRST + "，并且" + SECOND + "。", "AND", "并且"),
    ("inline_or", PREFIX + FIRST + "或" + SECOND + "。", "OR", "或"),
    ("inline_and", PREFIX + FIRST + "而且" + SECOND + "。", "AND", "而且"),
    ("ascii_comma", PREFIX.replace("，", ",") + FIRST + ",或者" + SECOND + "。", "OR", "或者"),
    ("guard_or", "如果下雨或下雪，如果停运，" + FIRST + "。", None, None),
    ("guard_and", "如果下雨而且结冰，如果停运，" + FIRST + "。", None, None),
    ("guard_and_result", "如果下雨或下雪，如果停运，" + FIRST + "并且" + SECOND + "。", None, None),
    ("reported", "店主说" + PREFIX + FIRST + "或者" + SECOND + "。", None, None),
    ("quoted", "「" + PREFIX + FIRST + "或者" + SECOND + "」只是样稿。", None, None),
    ("question", PREFIX + FIRST + "或者" + SECOND + "？", None, None),
    ("specimen", PREFIX + FIRST + "或者" + SECOND + "只是样稿。", None, None),
    ("uncertainty", PREFIX + FIRST + "或者我可能改坐地铁。", None, None),
    ("semicolon", PREFIX + FIRST + "；或者" + SECOND + "。", None, None),
    ("third_branch", PREFIX + FIRST + "或者" + SECOND + "或者我步行。", None, None),
    ("plain_choice", "我不开车或者我改坐地铁。", None, None),
)


def bounded(text):
    match = CONSTRUCT.fullmatch(text)
    if (match is None or len(list(CONNECTIVE.finditer(text))) != 1
            or any(marker in text for marker in ("样稿", "可能", "说", "「", "」"))):
        return None
    return [CLASSES[match["link"]], *[list(match.span(key)) for key in ("first", "link", "second")]]


def evaluate(text, kind, link):
    semantic = interpret(text, compose=True)["semantic"]
    edges = []
    for item in semantic["relations"]:
        if item["kind"] != "condition":
            continue
        for key in ("guard", "target"):
            anchor = item[key]
            span = anchor["span"]
            assert text[span["start"]:span["end"]] == anchor["source"]
        edges.append([item["guard"]["source"], item["target"]["source"]])
    expected = None
    if kind:
        start = text.index(FIRST)
        connector = text.index(link, start + len(FIRST))
        end = text.index(SECOND, connector + len(link))
        expected = [kind, [start, start + len(FIRST)], [connector, connector + len(link)], [end, end + len(SECOND)]]
    token = CONNECTIVE.search(text)
    return {"text": text, "expected": expected, "native": edges,
            "first_token_class": CLASSES[token[0]] if token else None, "bounded": bounded(text)}


def main():
    rows = {label: evaluate(text, kind, link) for label, text, kind, link in CASES}
    positive = [row for row in rows.values() if row["expected"] is not None]
    abstain = [row for row in rows.values() if row["expected"] is None]
    result = {
        "cases": rows,
        "positive_count": len(positive),
        "abstention_count": len(abstain),
        "native_edge_counts": [len(row["native"]) for row in positive],
        "first_token_class_correct": sum(row["first_token_class"] == row["expected"][0] for row in positive),
        "first_token_false_proposals": sum(row["first_token_class"] is not None for row in abstain),
        "bounded_exact": sum(row["bounded"] == row["expected"] for row in positive),
        "bounded_false_proposals": sum(row["bounded"] is not None for row in abstain),
    }
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
