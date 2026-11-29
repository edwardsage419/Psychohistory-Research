"""Replay explicit nested guard attachment on paired author fixtures."""
import json

from psychohistory.decision_language import interpret

OUTER = "如果下雨"
INNER = "如果停运"
TARGET = "我就不出门"
CASES = {
    "baseline": (f"{OUTER}，{INNER}，{TARGET}。", (OUTER, INNER)),
    "inner_negative": (f"{OUTER}，如果不停运，{TARGET}。", (OUTER, "如果不停运")),
    "outer_negative": (f"如果没下雨，{INNER}，{TARGET}。", ("如果没下雨", INNER)),
    "target_positive": (f"{OUTER}，{INNER}，我就留在家里。", (OUTER, INNER)),
    "ascii_comma": (f"{OUTER},{INNER},{TARGET}。", (OUTER, INNER)),
    "semicolon": (f"{OUTER}；{INNER}，{TARGET}。", None),
    "outer_alternative": (f"如果下雨或下雪，{INNER}，{TARGET}。", None),
    "inner_alternative": (f"{OUTER}，如果停运或晚点，{TARGET}。", None),
    "conjunction": (f"{OUTER}，而且{INNER}，{TARGET}。", None),
    "coordinated_targets": (f"{OUTER}，{INNER}，{TARGET}，或者我改坐地铁。", None),
    "reported": (f"店主说{OUTER}，{INNER}，{TARGET}。", None),
    "quotation": (f"「{OUTER}，{INNER}，{TARGET}」只是样稿。", None),
    "question": (f"{OUTER}，{INNER}，{TARGET}？", None),
    "sample_suffix": (f"{OUTER}，{INNER}，{TARGET}只是样稿。", None),
}


def anchor(text, value):
    start, end = (value["span"][key] for key in ("start", "end"))
    assert text[start:end] == value["source"]
    return value["source"]


def run():
    results = {}
    for label, (text, expected) in CASES.items():
        semantic = interpret(text, compose=True)["semantic"]
        descriptive = []
        for item in semantic.get("nested_guard_candidates", []):
            assert item["authority"] == "NONE"
            descriptive.append(tuple(anchor(text, item[key]) for key in ("outer", "inner")))
        assert len(descriptive) <= 1
        native = [
            [anchor(text, item["guard"]), anchor(text, item["target"]), item["polarity"]]
            for item in semantic["relations"] if item["kind"] == "condition"
        ]
        results[label] = {"expected": expected, "descriptive": descriptive, "native": native}

    positive = [row for row in results.values() if row["expected"] is not None]
    negative = [row for row in results.values() if row["expected"] is None]
    return {"cases": results, "exact": sum(row["descriptive"] == [row["expected"]] for row in positive),
            "positives": len(positive), "false_candidates": sum(bool(row["descriptive"]) for row in negative),
            "abstention_cases": len(negative)}


if __name__ == "__main__":
    print(json.dumps(run(), ensure_ascii=False, indent=2))
