"""Measure descriptive bound coverage and ledger isolation on new author controls."""
import json
import re
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from diagnose_cr04_revisions import call, create_conversation_root, DIGEST, ROOT

CASES = (
    ("tour", "票价：八十元以下才考虑。", "<="),
    ("training", "费用 六百元 以内 才考虑。", "<="),
    ("freelance", "补贴两百元以上才考虑。", ">="),
    ("workshop", "预算500元以内才考虑。", "<="),
    ("paraphrase", "价格三百元以内我才会考虑。", "<="),
    ("open_metric", "押金五百元以内才考虑。", "<="),
    ("alternative", "价格三百元以内或者提供接送才考虑。", None),
    ("question", "票价八十元以下才考虑吗？", None),
    ("approximation", "费用大概六百元以内才考虑。", None),
    ("attribution", "师傅说费用六百元以内才考虑。", None),
    ("condition", "如果能换时间，费用六百元以内才考虑。", None),
    ("time_qualifier", "费用六百元以内才考虑，但只适用于周末。", None),
    ("quote", "费用六百元以内才考虑只是广告语。", None),
    ("withdrawal", "费用六百元以内才考虑这条已取消。", None),
)


def measure(hub, case, text, expected):
    state = call(hub, "start", question=text)
    turn = state["semantic"]["turns"][-1]
    candidates = [frame["qualified_bound"] for frame in turn["frames"] if "qualified_bound" in frame]
    for item in candidates:
        assert item["authority"] == "NONE"
        for key in ("comparison", "qualification"):
            anchor = item[key]
            assert text[anchor["span"]["start"]:anchor["span"]["end"]] == anchor["source"]
    claims = [{key: item[key] for key in ("kind", "field", "status")} for item in state["claims"] if item["kind"] in {"constraint", "strict_constraint"}]
    assert state["analysis"] is None
    call(hub, "end", state)
    return {"case": case, "text": text, "expected": expected, "operators": [item["operator"] for item in candidates], "ledger_constraints": claims}


def main():
    with TemporaryDirectory() as directory:
        hub = create_conversation_root(Path(directory), candidate_model=ROOT / "models/v15_sequence_zh.json",
                                       candidate_sha256=DIGEST)
        rows = [measure(hub, *case) for case in CASES]
        with patch("psychohistory.decision_cognition._DECISION_BOUND_HEAD", re.compile(r"(?!)")):
            disabled = [measure(hub, *case) for case in CASES]
    assert all(not row["operators"] for row in disabled)
    assert [row["ledger_constraints"] for row in rows] == [row["ledger_constraints"] for row in disabled]
    metrics = {"positive_matches": sum(row["expected"] in row["operators"] for row in rows if row["expected"]),
               "positives": sum(row["expected"] is not None for row in rows),
               "false_candidates": sum(bool(row["operators"]) for row in rows if row["expected"] is None),
               "negatives": sum(row["expected"] is None for row in rows)}
    print(json.dumps({"cases": rows, "metrics": metrics}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
