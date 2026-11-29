"""Replay revision authority controls with confirmed prior ledger records."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from diagnose_cr04_revisions import DIGEST, ROOT, call
from psychohistory.decision_conversation_api import create_conversation_root


CONTROLS = {
    "direct_replace": "步行上限改为十二分钟，其他条件保留。",
    "direct_retract": "取消步行上限。",
    "reported": "中介说，步行上限改为十二分钟。",
    "conditional": "如果车站搬迁，步行上限改为十二分钟。",
    "ambiguous": "那个时间上限改成十二分钟。",
}


def snapshot(state, original_ids):
    original = {}
    new = []
    for claim in state["claims"]:
        if claim["id"] in original_ids:
            original[claim["field"]] = claim["status"]
        else:
            new.append({"kind": claim["kind"], "status": claim["status"], "value": claim["value"],
                        "linked": bool(original_ids.intersection(claim["prior_ids"])),
                        "supersedes_original": claim["supersedes"] in original_ids})
    return {"original": original, "new": new}


def replay(hub, name, text):
    state = call(hub, "start", question="步行最多二十分钟。")
    [walking] = state["claims"]
    state = call(hub, "confirm", state, claim_ids=[walking["id"]])
    if name == "ambiguous":
        state = call(hub, "turn", state, text="通勤最多四十分钟。")
        [travel] = [claim for claim in state["claims"] if claim["field"] == "duration_travel_max"]
        state = call(hub, "confirm", state, claim_ids=[travel["id"]])
    prior_ids = {claim["id"] for claim in state["claims"]}
    before = snapshot(state, prior_ids)
    if set(before["original"].values()) != {"USER_CONFIRMED"}:
        raise ValueError(f"Unconfirmed antecedents for {name}")
    proposed = call(hub, "turn", state, text=text)
    acknowledged = call(hub, "turn", proposed, text="对。")
    result = {
        "before": before,
        "after_request": snapshot(proposed, prior_ids),
        "after_acknowledgment": snapshot(acknowledged, prior_ids),
        "edits": [{"operation": edit["operation"], "status": edit["status"],
                   "semantic_link": bool(edit.get("prior_ids")),
                   "ledger_link": bool(edit.get("prior_claim_ids")),
                   "requires": edit.get("requires")}
                  for edit in proposed["semantic"]["turns"][-1]["edits"]],
    }
    call(hub, "end", acknowledged)
    return result


def main():
    with TemporaryDirectory() as directory:
        hub = create_conversation_root(Path(directory), candidate_model=ROOT / "models/v15_sequence_zh.json",
                                       candidate_sha256=DIGEST)
        rows = {name: replay(hub, name, text) for name, text in CONTROLS.items()}
    print(json.dumps(rows, ensure_ascii=False, sort_keys=True, indent=2))


if __name__ == "__main__":
    main()
