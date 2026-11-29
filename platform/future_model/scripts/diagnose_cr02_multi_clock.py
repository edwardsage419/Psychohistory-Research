"""Replay multi-clock clauses on the frozen release entry point."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from diagnose_cr04_revisions import DIGEST, ROOT
from diagnose_cr09_clock_history import trace
from psychohistory.decision_conversation_api import create_conversation_root


CASES = {
    "deadline": "必须十点前开会。",
    "range": "会议安排在九点到十点之间。",
    "range_split": "必须九点后开会，必须十点前开会。",
    "alternatives": "可以九点或十点开会。",
    "conjunction": "九点开会且十点复盘。",
    "revision": "开会时间从九点改到十点。",
    "contrast": "以前九点开会现在十点开会。",
    "condition": "如果九点前到场，必须十点前开会。",
    "ambiguous": "九点十点开会。",
}


def main():
    with TemporaryDirectory() as root:
        hub = create_conversation_root(Path(root), candidate_model=ROOT / "models/v15_sequence_zh.json",
                                       candidate_sha256=DIGEST)
        rows = {name: trace(hub, text) for name, text in CASES.items()}
    for row in rows.values():
        raw = row["text"].encode("utf-16-le")
        row["clock_spans_exact"] = all(
            raw[2 * item["span"]["start"]:2 * item["span"]["end"]].decode("utf-16-le") == item["source"]
            for item in row["clock_candidates"]
        )
    print(json.dumps(rows, ensure_ascii=False, sort_keys=True, indent=2))


if __name__ == "__main__":
    main()
