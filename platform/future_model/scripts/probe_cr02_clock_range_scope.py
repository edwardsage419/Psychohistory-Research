"""Compare contextual eligibility gates for source-anchored clock ranges."""
import json
from pathlib import Path
import re
from tempfile import TemporaryDirectory

from diagnose_cr04_revisions import DIGEST, ROOT, call
from probe_cr02_mixed_clock_ranges import CASES, ranges
from psychohistory.decision_conversation_api import create_conversation_root


TRANSFER = (
    ("ratio_unknown", "配比还没确认，维护窗口九点到十点。", ["09:00", "10:00"]),
    ("unrelated_unknown", "维护窗口九点到十点，配比还没确认。", ["09:00", "10:00"]),
    ("separate_statement", "主持人说稍后再回复。维护窗口九点到十点。", ["09:00", "10:00"]),
    ("known_speaker", "中介说，维护窗口九点到十点。", None),
    ("reported_reset", "中介说清晨可能有雨，但我定的维护窗口九点到十点。", ["09:00", "10:00"]),
    ("carried_speaker", "主持人说，大家先别离开，维护窗口九点到十点。", None),
    ("guarded_with_other_time", "如果场地开放，维护窗口九点到十点，另约十一点签到。", None),
    ("trailing_unknown_alias", "维护窗口九点到十点，时间还没定。", None),
)
SENTENCE_END = re.compile(r"[。！？!?；;\n]")
BROAD = re.compile(r"如果|假如|说|未确认|还没确认|还没定")
REPORT_TAIL = re.compile(r"(?:说|称|表示|转述)\s*$")
TRAILING_DOUBT = re.compile(r"^(?:时间)?(?:尚未确认|未确认|还没确认|还没定)(?:[。！？!?；;]|$)")


def sentence_bounds(text, start, end):
    before = list(SENTENCE_END.finditer(text, 0, start))
    after = SENTENCE_END.search(text, end)
    return before[-1].end() if before else 0, after.start() if after else len(text)


def whole_eligibility(text, start, end):
    lo, hi = sentence_bounds(text, start, end)
    return not BROAD.search(text[lo:hi])


def adjacent_eligibility(text, turn, start, end):
    if any(relation["kind"] in {"condition", "attribution"}
           and relation["target"]["span"]["start"] <= start
           and end <= relation["target"]["span"]["end"] for relation in turn["relations"]):
        return False
    sentence_start, sentence_end = sentence_bounds(text, start, end)
    right = re.split(r"[，,]", text[end:sentence_end], maxsplit=2)
    parts = re.split(r"[，,]", text[sentence_start:start])
    previous = parts[-2] if len(parts) > 1 else ""
    following = right[1].strip() if len(right) > 1 else ""
    return not (REPORT_TAIL.search(previous) or TRAILING_DOUBT.match(following))


def main():
    rows = {}
    with TemporaryDirectory() as root:
        hub = create_conversation_root(Path(root), candidate_model=ROOT / "models/v15_sequence_zh.json",
                                       candidate_sha256=DIGEST)
        for name, text, expected in (*CASES, *TRANSFER):
            state = call(hub, "start", question=text)
            turn = state["semantic"]["turns"][-1]
            clocks = [item for item in turn["candidates"] if item["kind"] == "clock"]
            _, local = ranges(text, clocks)
            _, whole = ranges(text, clocks, eligible=lambda lo, hi: whole_eligibility(text, lo, hi))
            _, adjacent = ranges(text, clocks, eligible=lambda lo, hi: adjacent_eligibility(text, turn, lo, hi))
            rows[name] = {"expected": [expected] if expected else [], "local": local,
                          "whole": whole, "adjacent": adjacent}
            call(hub, "end", state)
    print(json.dumps(rows, ensure_ascii=False, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
