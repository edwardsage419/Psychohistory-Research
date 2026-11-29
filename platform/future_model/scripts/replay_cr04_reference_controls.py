"""Replay author reference controls through the release conversation API."""
import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from diagnose_cr04_revisions import DIGEST, ROOT, call, confirmed_control
from psychohistory.decision_conversation_api import create_conversation_root


def replay(hub, family, case):
    first = call(hub, "start", question=family["prior"])
    second = call(hub, "turn", first, text=case["text"])
    prior = first["semantic"]["turns"][-1]
    anchors = {item["id"]: item.get("source") for item in
               (*prior["frames"], *prior["obligations"], *first["claims"])}
    edits = second["semantic"]["turns"][-1]["edits"]
    possible = [anchors.get(item["id"]) for edit in edits
                for item in edit.get("possible_targets", [])]
    prior_ids = {claim["id"] for claim in first["claims"]}
    fresh = [claim for claim in second["claims"] if claim["id"] not in prior_ids]
    proposals = [claim for claim in fresh if claim["kind"] == "revision"]
    links = {key for item in (*edits, *proposals)
             for field in ("prior_ids", "prior_claim_ids") for key in item.get(field, [])}
    bound = {anchors.get(key) for key in links}
    target = case["target"]
    expected = family["targets"].get(target)
    row = {
        "family": family["id"],
        "assertion": case["assertion"],
        "gold_target": target,
        "expected_transition": case["transition"],
        "expected_candidates": [family["targets"][key] for key in case["candidates"]],
        "visible_gold_frames": sum(item in {frame["source"] for frame in prior["frames"]}
                                   for item in family["targets"].values()),
        "prior_obligations": len(prior["obligations"]),
        "prior_claims": len(prior_ids),
        "operations": [edit["operation"] for edit in edits],
        "operation_detected": case["operation"] in [edit["operation"] for edit in edits],
        "edit_statuses": [edit["status"] for edit in edits],
        "semantic_candidates": possible,
        "exact_binding": bound == {expected} if target else None,
        "bound_anchor_count": len(bound),
        "revision_proposals": len(proposals),
        "new_ledger_claims": len(fresh),
        "ledger_unchanged": first["claims"] == second["claims"],
    }
    call(hub, "end", second)
    return row


def main():
    path = ROOT / "data/cr01_reference_controls.json"
    data = path.read_bytes()
    families = json.loads(data)["families"]
    with TemporaryDirectory() as root:
        hub = create_conversation_root(Path(root), candidate_model=ROOT / "models/v15_sequence_zh.json",
                                       candidate_sha256=DIGEST)
        rows = [replay(hub, family, case) for family in families for case in family["cases"]]
        print(json.dumps({"data_sha256": hashlib.sha256(data).hexdigest(), "model_sha256": DIGEST,
                          "rows": rows, "confirmed_positive_control": confirmed_control(hub)},
                         ensure_ascii=False, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
