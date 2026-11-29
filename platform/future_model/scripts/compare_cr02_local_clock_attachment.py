"""Compare full-sentence and local evidence for colon clocks."""
import json
from pathlib import Path
import re
from tempfile import TemporaryDirectory

from compare_cr02_colon_clocks import CASES, NON_CLOCK, SCHEDULE, TRANSFER, clock_pairs, colon_candidates
from diagnose_cr04_revisions import DIGEST, ROOT
from diagnose_cr09_clock_history import trace
from psychohistory.decision_conversation_api import create_conversation_root


MIXED = (
    ("clock_and_ratio", "09:30开始搅拌，按9:05掺入。", [("09:30", "09:30")]),
    ("ratio_and_clock", "配比9:05，09:30开始搅拌。", [("09:30", "09:30")]),
    ("version_and_clock", "版本09:30已归档，11:15开始升级。", [("11:15", "11:15")]),
    ("same_clause", "按9:05的配比在09:30开始搅拌。", [("09:30", "09:30")]),
    ("same_surface", "配比9:05，9:05开始搅拌。", [("9:05", "09:05")]),
    ("mixed_range", "维护窗口九点到10:30。", [("九点", "09:00"), ("10:30", "10:30")]),
    ("new_verbs", "场馆18:30闭馆。", [("18:30", "18:30")]),
    ("reported_time", "会议记录写着9:05开始检查。", [("9:05", "09:05")]),
)
LEFT_NON_CLOCK = re.compile(r"(?:配比|比例|版本|编号|按|题目中的)\s*$")
RIGHT_NON_CLOCK = re.compile(r"^\s*(?:的比例|的配比|掺入)")
TIME_ACTION = re.compile(r"^\s*(?:前|后)?(?:开始|签到|开会|发车)")
WINDOW = re.compile(r"维护窗口\s*(?:从)?\s*$")


def segment(raw, lo, hi=None):
    return raw[2 * lo: None if hi is None else 2 * hi].decode("utf-16-le")


def local_clocks(text, frozen, proposed):
    raw = text.encode("utf-16-le")
    candidates = sorted((*frozen, *proposed), key=lambda item: item["span"]["start"])
    attached = set()
    for item in proposed:
        span = item["span"]
        left = segment(raw, 0, span["start"])
        right = segment(raw, span["end"])
        if not LEFT_NON_CLOCK.search(left) and not RIGHT_NON_CLOCK.match(right) and TIME_ACTION.match(right):
            attached.add(span["start"])
    for first, last in zip(candidates, candidates[1:]):
        start, end = first["span"], last["span"]
        prefix = segment(raw, 0, start["start"])
        if WINDOW.search(prefix) and segment(raw, start["end"], end["start"]) == "到":
            attached.update((start["start"], end["start"]))
    return [item for item in proposed if item["span"]["start"] in attached]


def main():
    with TemporaryDirectory() as root:
        hub = create_conversation_root(Path(root), candidate_model=ROOT / "models/v15_sequence_zh.json",
                                       candidate_sha256=DIGEST)
        rows = {}
        for name, text, expected in (*CASES, *TRANSFER, *MIXED):
            frozen = trace(hub, text)["clock_candidates"]
            proposed = colon_candidates(text)
            sentence = proposed if SCHEDULE.search(text) and not NON_CLOCK.search(text) else []
            rows[name] = {"expected": expected, "sentence": clock_pairs(frozen + sentence),
                          "local": clock_pairs(frozen + local_clocks(text, frozen, proposed))}
    print(json.dumps(rows, ensure_ascii=False, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
