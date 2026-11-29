"""Probe transfer and abstention for implicit same-day clock ranges."""
import json
from pathlib import Path
import re
from tempfile import TemporaryDirectory

from diagnose_cr04_revisions import DIGEST, ROOT
from diagnose_cr09_clock_history import trace
from psychohistory.decision_conversation_api import create_conversation_root


CASES = (
    ("workshop", "展厅开放时间九点到十点。", True),
    ("colon", "维护窗口09:00到10:30。", True),
    ("half", "档案室九点半到十一点。", True),
    ("from", "联调从下午两点到下午四点。", True),
    ("predicate_suffix", "九点到十点开放档案室。", True),
    ("midnight", "值班二十三点到次日一点。", True),
    ("arrive_then_act", "九点到场十点试音。", False),
    ("disjunction", "九点或十点访谈。", False),
    ("revision", "访谈从九点改到十点。", False),
    ("spoken_list", "口令里有九点到十点这几个字。", False),
    ("negated_range", "开放时间不是九点到十点。", False),
    ("question_range", "开放时间九点到十点吗？", False),
    ("descending", "档案室十点到九点。", False),
)
TERMINAL = re.compile(r"[。！!]?\s*\Z")
NON_ASSERTED = re.compile(r"不是|并非|不在|原话|只写着")


def predictions(text, clocks):
    if len(clocks) != 2:
        return False, False
    first, last = clocks
    raw = text.encode("utf-16-le")
    prefix = raw[:2 * first["span"]["start"]].decode("utf-16-le")
    gap = raw[2 * first["span"]["end"]:2 * last["span"]["start"]].decode("utf-16-le")
    suffix = raw[2 * last["span"]["end"]:].decode("utf-16-le")
    terminal = gap == "到" and bool(TERMINAL.fullmatch(suffix))
    ordered = (terminal and first["local_time"] < last["local_time"]
               and not first["edge"] and not last["edge"] and not NON_ASSERTED.search(prefix))
    return terminal, ordered


def main():
    with TemporaryDirectory() as root:
        hub = create_conversation_root(Path(root), candidate_model=ROOT / "models/v15_sequence_zh.json",
                                       candidate_sha256=DIGEST)
        rows = {}
        for name, text, expected in CASES:
            clocks = trace(hub, text)["clock_candidates"]
            terminal, guarded = predictions(text, clocks)
            rows[name] = {"expected": expected, "terminal": terminal, "guarded": guarded,
                          "clocks": [[item["source"], item["local_time"]] for item in clocks]}
    print(json.dumps(rows, ensure_ascii=False, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
