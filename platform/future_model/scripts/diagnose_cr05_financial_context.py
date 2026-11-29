"""Trace financial comparator and claim qualification on author minimal pairs."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from diagnose_cr04_revisions import call, create_conversation_root, DIGEST, ROOT

CASES = (
    ("prefix_upper", "我最多接受门票120元。", "<=", True),
    ("suffix_upper", "门票120元以内才考虑。", "<=", True),
    ("suffix_lower", "补贴120元以上才考虑。", ">=", True),
    ("strict_upper", "门票低于120元才考虑。", "<", True),
    ("range", "门票预估80-120元。", None, False),
    ("reported", "店主说门票最多120元。", "<=", False),
    ("quoted", "门票最多120元只是广告文案。", "<=", False),
    ("withdrawn", "门票最多120元这条要求作废。", "<=", False),
    ("conditional", "如果能改期，门票最多120元。", "<=", False),
    ("qualified", "门票最多120元只适用于夜场。", "<=", False),
)


def run(hub, name, text, expected, current_hard):
    state = call(hub, "start", question=text)
    turn = state["semantic"]["turns"][-1]
    frames = []
    for frame in turn["frames"]:
        quantity = frame.get("quantity_expression")
        if quantity is None or quantity["unit"] != "CNY":
            continue
        span = quantity["anchor"]["span"]
        assert text[span["start"]:span["end"]] == quantity["anchor"]["source"]
        frames.append({"operator": frame["operator"], "hard": frame["hard"], "epistemic": frame["epistemic"],
                       "guarded": frame["guard"] is not None, "amounts": [quantity["lower"], quantity["upper"]]})
    claims = [{"kind": claim["kind"], "field": claim["field"], "status": claim["status"]}
              for claim in state["claims"] if claim["kind"] in {"constraint", "strict_constraint"}]
    row = {"case": name, "text": text, "surface_operator": expected, "expected_current_hard": current_hard,
           "frames": frames, "ledger_constraints": claims, "analysis_published": state["analysis"] is not None}
    call(hub, "end", state)
    return row


def main():
    with TemporaryDirectory() as directory:
        hub = create_conversation_root(Path(directory), candidate_model=ROOT / "models/v15_sequence_zh.json",
                                       candidate_sha256=DIGEST)
        rows = [run(hub, *case) for case in CASES]
    metrics = {"surface_direction_matches": sum(any(frame["operator"] == row["surface_operator"]
                                                    for frame in row["frames"]) for row in rows),
               "qualified_hard_claims": sum(bool(row["ledger_constraints"]) and row["expected_current_hard"]
                                            for row in rows),
               "out_of_scope_hard_claims": sum(bool(row["ledger_constraints"]) and not row["expected_current_hard"]
                                               for row in rows),
               "analysis_published": sum(row["analysis_published"] for row in rows)}
    print(json.dumps({"cases": rows, "metrics": metrics}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
