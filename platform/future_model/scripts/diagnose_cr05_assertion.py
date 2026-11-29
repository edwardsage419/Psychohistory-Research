"""Compare assertion qualification without changing the native condition graph."""
import json
import re
from pathlib import Path
from tempfile import TemporaryDirectory

from diagnose_cr04_revisions import call, create_conversation_root, DIGEST, ROOT

CASES = (
    ("direct", "如果东门关闭，步行最多十五分钟。", True),
    ("strict", "如果窗口开放，等待少于十分钟。", True),
    ("prefix_report", "如果下雨，维修店说等待最多十分钟。", False),
    ("suffix_quote", "如果东门关闭，步行最多十五分钟只是广告文案。", False),
    ("withdrawal", "若活动延迟，等待最多十分钟不再是要求。", False),
    ("narrow_scope", "如果开门，等待最多十分钟只适用于夜班。", False),
    ("suffix_report", "如果改走北门，等待最多十分钟是供应商的估计。", False),
    ("qualified_true", "如果叫到号，排队时间不得超过十五分钟。", True),
    ("suffix_bound", "如果车门打开，等待十分钟以内。", True),
)
DIRECT = re.compile(r"(?:步行|等待|排队时间)(?:最多|少于|不得超过)")


def study(hub, case, text, gold):
    state = call(hub, "start", question=text)
    turn = state["semantic"]["turns"][-1]
    relations = [item for item in turn["relations"] if item["kind"] == "condition"]
    assert len(relations) == 1, case
    [relation] = relations
    target = relation["target"]
    [frame] = [item for item in turn["frames"] if item["span"] == target["span"]]
    lo, hi = target["span"]["start"], target["span"]["end"]
    assert text[lo:hi] == target["source"]
    expression = frame.get("quantity_expression")
    span = expression["anchor"]["span"] if expression else None
    native_asserted = frame["epistemic"] == "ASSERTED" and not frame["actor"]
    bounded = bool(native_asserted and span and expression["kind"] == "scalar"
                   and expression["unit"] == "minute" and span["end"] == hi
                   and DIRECT.fullmatch(text[lo:span["start"]])
                   and frame["operator"] in {"<", "<="})
    constraint = any(claim["kind"] in {"constraint", "strict_constraint"} for claim in state["claims"])
    assert not constraint
    call(hub, "end", state)
    return {"case": case, "text": text, "guard": relation["guard"]["source"], "target_span": [lo, hi],
            "epistemic": frame["epistemic"], "expected": gold, "native_asserted": native_asserted,
            "bounded": bounded, "native_ledger_constraint": constraint}


def main():
    with TemporaryDirectory() as directory:
        hub = create_conversation_root(Path(directory), candidate_model=ROOT / "models/v15_sequence_zh.json",
                                       candidate_sha256=DIGEST)
        rows = [study(hub, *case) for case in CASES]
    scores = {arm: {"correct_positive": sum(row[arm] and row["expected"] for row in rows),
                    "false_positive": sum(row[arm] and not row["expected"] for row in rows)}
              for arm in ("native_asserted", "bounded")}
    print(json.dumps({"rows": rows, "scores": scores}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
