"""Compare source-anchored descriptive ranges on the current CR02 host."""
import json
from pathlib import Path
import re
from tempfile import TemporaryDirectory

from diagnose_cr04_revisions import DIGEST, ROOT
from diagnose_cr09_clock_history import trace
from psychohistory.decision_conversation_api import create_conversation_root


CASES = (
    ("spoken", "会议安排在九点到十点之间。", ["09:00", "10:00"]),
    ("colon", "维护窗口09:00到10:30。", ["09:00", "10:30"]),
    ("mixed_left", "维护窗口九点到10:30。", ["09:00", "10:30"]),
    ("mixed_right", "维护窗口０９：００到十点半。", ["09:00", "10:30"]),
    ("non_bmp", "🗓️ 维护窗口09:00到10:30。", ["09:00", "10:30"]),
    ("other_event", "档案室九点到十点。", ["09:00", "10:00"]),
    ("other_event_colon", "档案室09:00到10:30。", ["09:00", "10:30"]),
    ("mixed_revision", "维护窗口从九点改到10:30开始。", None),
    ("sequential", "09:00开始整理，十点开会。", None),
    ("ratio", "配比9:05，维护窗口09:00到10:30。", ["09:00", "10:30"]),
    ("negative", "并非维护窗口09:00到10:30。", None),
    ("question", "维护窗口九点到十点？", None),
    ("extra_bound", "维护窗口九点后到十点前。", None),
    ("other_clause", "维护窗口九点到十点，另外十一点签到。", ["09:00", "10:00"]),
    ("cross_day", "维护窗口二十三点到次日一点。", None),
    ("retrospective", "以前维护窗口九点到十点。", None),
    ("preceding_guard", "如果场地开放，维护窗口九点到十点。", None),
    ("preceding_speaker", "主持人说，维护窗口九点到十点。", None),
    ("following_doubt", "维护窗口九点到十点，还没确认。", None),
)
WINDOW = re.compile(r"维护窗口\s*(?:从)?\s*$")
UNRESOLVED = re.compile(r"以前|原先|曾经|从前|并非|不是|不在|据说|听说|如果|假如|假设")
CLAUSE_END = re.compile(r"[，,。！？!?；;]")


def ranges(text, clocks, *, eligible=None):
    simple = []
    bounded = []
    for left, right in zip(clocks, clocks[1:]):
        start, end = left["span"], right["span"]
        if text[start["end"]:end["start"]] != "到":
            continue
        values = [left["local_time"], right["local_time"]]
        simple.append(values)
        preceding = list(CLAUSE_END.finditer(text, 0, start["start"]))
        following = CLAUSE_END.search(text, end["end"])
        prefix = text[preceding[-1].end() if preceding else 0:start["start"]]
        suffix = text[end["end"]:following.start() if following else len(text)]
        if (values[0] < values[1] and not left["edge"] and not right["edge"]
                and not UNRESOLVED.search(prefix) and not (following and following[0] in "？?")
                and (suffix == "之间" or not suffix.strip() and WINDOW.search(prefix))
                and (eligible is None or eligible(start["start"], end["end"]))):
            bounded.append(values)
    return simple, bounded


def main():
    rows = {}
    with TemporaryDirectory() as root:
        hub = create_conversation_root(Path(root), candidate_model=ROOT / "models/v15_sequence_zh.json",
                                       candidate_sha256=DIGEST)
        for name, text, expected in CASES:
            row = trace(hub, text)
            clocks = row["clock_candidates"]
            for item in clocks:
                span = item["span"]
                if text[span["start"]:span["end"]] != item["source"]:
                    raise ValueError(f"Invalid source anchor: {name}")
            simple, bounded = ranges(text, clocks)
            rows[name] = {"expected": [expected] if expected else [], "simple": simple, "bounded": bounded,
                          "clocks": [[item["source"], item["local_time"]] for item in clocks],
                          "ledger_claims": len(row["ledger"])}
    print(json.dumps(rows, ensure_ascii=False, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
