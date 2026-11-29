"""Probe one-clause reporting continuation and self-reference on frozen clock traces."""
import json
from pathlib import Path
import re
from tempfile import TemporaryDirectory

from diagnose_cr04_revisions import DIGEST, ROOT
from diagnose_cr09_clock_history import trace
from psychohistory.decision_conversation_api import create_conversation_root
from psychohistory.decision_semantics import scope_reference


CASES = (
    ("self", "根据我的要求必须十点前开会。", ["10:00"]),
    ("self_comparison", "按照我的要求必须十点前开会。", ["10:00"]),
    ("external_basis", "根据场地负责人要求必须十点前开会。", []),
    ("chair_guard", "主持人说为我安排的话，必须十点前开会。", []),
    ("broker_guard", "中介说为我安排的话，必须十点前开会。", []),
    ("self_reset", "主持人说为我安排的话，但我要求必须十一点前开会。", ["11:00"]),
    ("sentence_reset", "主持人说为我安排的话。必须十点前开会。", ["10:00"]),
    ("direct_guard", "为我安排的话，必须十点前开会。", ["10:00"]),
    ("ambiguous_adjacency", "主持人说会通知我，必须十点前开会。", ["10:00"]),
)
SELF_BASIS = re.compile(r"^根据我的要求(?=必须)")
CARRY = re.compile(r"^(?:主持人|中介)说[^，。！？]+的话[，,](?P<bound>必须[^，。！？]+)")


def projection(row, carry, self_basis):
    bounds = {item["source"]: item["reason"] for item in row["obligations"]}
    values = []
    for frame in row["frames"]:
        source = frame["source"]
        if not frame["clock"] or source == carry:
            continue
        current = frame["state"] == "ASSERTED" and bounds.get(source) == "VERIFY_BOUND"
        self_recovered = (self_basis and SELF_BASIS.match(source) and scope_reference(source) == "据"
                          and frame["state"] == "REPORTED" and bounds.get(source) == "VERIFY_SUBJECT")
        if current or self_recovered:
            values.append(frame["clock"]["local_time"])
    return values


def main():
    with TemporaryDirectory() as root:
        hub = create_conversation_root(Path(root), candidate_model=ROOT / "models/v15_sequence_zh.json",
                                       candidate_sha256=DIGEST)
        rows = {}
        for name, text, expected in CASES:
            row = trace(hub, text)
            match = CARRY.match(text)
            carry = match["bound"] if match else None
            rows[name] = {
                "expected": expected, "frozen": projection(row, None, False),
                "bounded_probe": projection(row, carry, True),
                "references": [scope_reference(frame["source"]) for frame in row["frames"]],
                "trace": row,
            }
    print(json.dumps(rows, ensure_ascii=False, sort_keys=True, indent=2))


if __name__ == "__main__":
    main()
