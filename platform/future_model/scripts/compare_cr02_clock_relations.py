"""Compare descriptive clock relation cues on fictional connector contrasts."""
import json
from pathlib import Path
import re
from tempfile import TemporaryDirectory

from diagnose_cr04_revisions import DIGEST, ROOT
from diagnose_cr09_clock_history import trace
from psychohistory.decision_conversation_api import create_conversation_root


CASES = (
    ("range", "会议安排在九点到十点之间。", "range"),
    ("alternative", "可以九点或十点开会。", "alternative"),
    ("conjunction", "九点开会且十点复盘。", "conjunction"),
    ("revision", "开会时间从九点改到十点。", "revision"),
    ("different_events", "九点到场十点开会。", None),
    ("bare", "九点十点开会。", None),
    ("guard", "如果九点前到场，必须十点前开会。", None),
    ("discourse", "九点开会，或者说十点只是复盘时间。", None),
    ("ambiguous_revision", "九点改到十点的会议取消了。", None),
    ("bare_range", "会议九点到十点。", "range"),
)


def relation(text, candidates, *, guarded):
    if len(candidates) != 2:
        return None
    raw = text.encode("utf-16-le")
    first, last = [item["span"] for item in candidates]
    start, end = first["end"] * 2, last["start"] * 2
    gap = raw[start:end].decode("utf-16-le")
    prefix = raw[:first["start"] * 2].decode("utf-16-le")
    suffix = raw[last["end"] * 2:].decode("utf-16-le")
    if "改到" in gap and (not guarded or gap == "改到" and prefix.endswith("从") and suffix == "。"):
        return "revision"
    if "或" in gap and (not guarded or gap in {"或", "或者"}):
        return "alternative"
    if "且" in gap and (not guarded or re.fullmatch(r"(?:开会|复盘)且", gap)):
        return "conjunction"
    if "到" in gap and (not guarded or gap == "到" and suffix.startswith("之间")):
        return "range"
    return None


def main():
    with TemporaryDirectory() as root:
        hub = create_conversation_root(Path(root), candidate_model=ROOT / "models/v15_sequence_zh.json",
                                       candidate_sha256=DIGEST)
        rows = {}
        for name, source, expected in CASES:
            candidates = trace(hub, source)["clock_candidates"]
            rows[name] = {"expected": expected, "clocks": candidates, "baseline": None,
                          "lexical": relation(source, candidates, guarded=False),
                          "guarded": relation(source, candidates, guarded=True)}
    print(json.dumps(rows, ensure_ascii=False, sort_keys=True, indent=2))


if __name__ == "__main__":
    main()
