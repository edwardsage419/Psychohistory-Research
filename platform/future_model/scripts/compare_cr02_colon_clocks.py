"""Compare exact colon-clock candidates against frozen host output."""
import json
from pathlib import Path
import re
from tempfile import TemporaryDirectory
import unicodedata

from diagnose_cr04_revisions import DIGEST, ROOT
from diagnose_cr09_clock_history import trace
from psychohistory.decision_conversation_api import create_conversation_root


CASES = (
    ("spoken", "九点半开始检修。", [("九点半", "09:30")]),
    ("ascii", "09:30开始检修。", [("09:30", "09:30")]),
    ("fullwidth", "０９：３０开始巡查。", [("０９：３０", "09:30")]),
    ("mixed", "9：05开始登记。", [("9：05", "09:05")]),
    ("range", "维护窗口09:00到10:30。", [("09:00", "09:00"), ("10:30", "10:30")]),
    ("deadline", "必须11:45前签到。", [("11:45", "11:45")]),
    ("unicode_prefix", "🗓️ 18:30开始整理资料。", [("18:30", "18:30")]),
    ("invalid_hour", "24:30开始检修。", []),
    ("invalid_minute", "09:60开始检修。", []),
    ("ratio", "配比9:05。", []),
    ("version", "版本09:30已归档。", []),
    ("identifier", "编号A09:30已归档。", []),
    ("seconds", "录像片段00:09:30。", []),
    ("heading_ratio", "维护窗口内按9:05的比例分配人员。", []),
    ("literal_collision", "题目中的9:05开始检修是假设。", []),
)
TRANSFER = (
    ("depart", "班车07:15发车。", [("07:15", "07:15")]),
    ("software", "版本更新必须09:30开始。", [("09:30", "09:30")]),
    ("ratio_start", "按9:05掺入后开始搅拌。", []),
    ("short_minute", "09:5开始检修。", []),
)
CLOCK = re.compile(
    r"(?<![A-Za-zＡ-Ｚａ-ｚ0-9０-９:：])"
    r"[0-9０-９]{1,2}[:：][0-9０-９]{2}(?![A-Za-zＡ-Ｚａ-ｚ0-9０-９:：])"
)
SCHEDULE = re.compile(r"开始|签到|开会|维护窗口")
NON_CLOCK = re.compile(r"配比|比例|版本|编号|录像|题目|假设")


def colon_candidates(text):
    rows = []
    for match in CLOCK.finditer(text):
        source = match[0]
        hour, minute = map(int, unicodedata.normalize("NFKC", source).split(":"))
        if hour > 23 or minute > 59:
            continue
        start = len(text[:match.start()].encode("utf-16-le")) // 2
        rows.append({"source": source, "local_time": f"{hour:02d}:{minute:02d}",
                     "span": {"start": start, "end": start + len(source)}})
    return rows


def clock_pairs(rows):
    return [[item["source"], item["local_time"]] for item in sorted(rows, key=lambda item: item["span"]["start"])]


def main():
    with TemporaryDirectory() as root:
        hub = create_conversation_root(Path(root), candidate_model=ROOT / "models/v15_sequence_zh.json",
                                       candidate_sha256=DIGEST)
        rows = {}
        for name, text, expected in (*CASES, *TRANSFER):
            frozen = trace(hub, text)["clock_candidates"]
            proposed = colon_candidates(text)
            guarded = proposed if SCHEDULE.search(text) and not NON_CLOCK.search(text) else []
            raw = text.encode("utf-16-le")
            for item in proposed:
                span = item["span"]
                if raw[2 * span["start"]:2 * span["end"]].decode("utf-16-le") != item["source"]:
                    raise ValueError(f"Invalid clock anchor: {name}")
            rows[name] = {"expected": expected, "frozen": clock_pairs(frozen),
                          "numeric": clock_pairs(frozen + proposed), "guarded": clock_pairs(frozen + guarded)}
    print(json.dumps(rows, ensure_ascii=False, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
