"""Compare two offline speaker filters on frozen current clock obligations."""
import json
import re
from pathlib import Path
from tempfile import TemporaryDirectory

from diagnose_cr04_revisions import DIGEST, ROOT
from diagnose_cr09_clock_history import trace
from diagnose_cr09_clock_speakers import CASES
from psychohistory.decision_conversation_api import create_conversation_root


EXTRA = (
    ("staff", "值班员表示必须十点前开会。", []),
    ("org", "协调组说必须十点前开会。", []),
    ("self_say", "我说必须十点前开会。", ["10:00"]),
    ("self_formal", "本人表示必须十点前开会。", ["10:00"]),
    ("metalinguistic", "说明书要求必须十点前开会。", []),
    ("discourse", "换句话说必须十点前开会。", ["10:00"]),
    ("ellipsis", "这么说必须十点前开会。", []),
    ("embedded_self", "按照我的要求必须十点前开会。", ["10:00"]),
)
ROLE = re.compile(r"^(?:主持人|值班员)(?:说|表示|要求)")
SPEAKER = re.compile(r"^(?P<actor>[\u4e00-\u9fff]{1,4}?)(?:说|称|表示|要求)(?=必须)")
SELF = re.compile(r"^(?:我|本人|我们|换句话)$")


def open_speaker(source):
    match = SPEAKER.match(source)
    return bool(match and not SELF.fullmatch(match["actor"]))


def project(row, suppress):
    bounds = {item["source"] for item in row["obligations"] if item["reason"] == "VERIFY_BOUND"}
    return [item["clock"]["local_time"] for item in row["frames"]
            if item["source"] in bounds and item["state"] == "ASSERTED" and item["clock"]
            and not suppress(item["source"])]


def main():
    base = [(name, source, ["11:00"] if name == "reset" else ["10:00"] if current else [])
            for name, source, current in CASES]
    with TemporaryDirectory() as root:
        hub = create_conversation_root(Path(root), candidate_model=ROOT / "models/v15_sequence_zh.json",
                                       candidate_sha256=DIGEST)
        rows = {}
        for name, source, expected in (*base, *EXTRA):
            row = trace(hub, source)
            rows[name] = {"expected": expected, "frozen": project(row, lambda _: False),
                          "role": project(row, ROLE.match), "speaker": project(row, open_speaker)}
    print(json.dumps(rows, ensure_ascii=False, sort_keys=True, indent=2))


if __name__ == "__main__":
    main()
