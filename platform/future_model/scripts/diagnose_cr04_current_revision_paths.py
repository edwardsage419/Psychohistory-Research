"""Replay the ten fixed public revisions through current author-only conversation paths."""

import json
from pathlib import Path
from tempfile import TemporaryDirectory

from diagnose_cr04_revisions import DIGEST, ROOT, call, create_conversation_root
from evaluate_v07_public import CORPORA, load_corpus


CASES = {
    "L03": ("refund_revision",),
    "S01": ("reference_pair",),
    "S02": ("route_scope_review",),
    "S03": ("condition_rules", "conditional_cancellation_review"),
    "S04": ("outlet_count_revision",),
    "S08": ("historical_tardiness_revision",),
    "S10": ("obligation_softening_review",),
    "S11": (),
    "S12": ("vendor_quote_candidates",),
    "S13": ("scope_narrowing_candidates", "condition_rules"),
}


def readback(view, previous_claims, receipt_keys):
    semantic = view["semantic"]
    turn = semantic["turns"][-1]
    return {
        "options": [[option["label"], option["status"]] for option in view["options"]],
        "claims": [{"field": claim["field"], "kind": claim["kind"], "status": claim["status"],
                    "existing": claim["id"] in previous_claims,
                    "bound": bool({claim["supersedes"], *claim["prior_ids"]} & previous_claims)}
                   for claim in view["claims"]],
        "edits": [[edit["operation"], edit["status"], edit.get("requires")] for edit in turn["edits"]],
        "receipts": [key for key in receipt_keys if turn.get(key)],
        "route_review_actions": ["correct" if item["prior"] else "record"
                                 for item in semantic.get("pending_route_confirmations", ())],
        "tardiness_review_actions": ["correct" if item["prior"] else "record"
                                     for item in semantic.get("pending_tardiness_confirmations", ())],
        "condition_results": [[value["status"], value["reason"]] for value in semantic["condition_evaluations"]],
        "outstanding_obligations": [[item["field"], item["reason"]] for item in semantic["blocking_obligations"]],
        "focus": (view["summary"]["focus"] or "").split(":", 1)[0] or None,
        "question": view["summary"]["question"],
        "analysis": view["analysis"] is not None,
        "purpose_authorized": sorted(key for key, value in view["purpose_consent"].items() if value["authorized"]),
    }


def authorize_visible_prior(hub, view, original_text):
    for candidate in view["semantic"].get("pending_route_confirmations", ()):
        if candidate["prior"] is None:
            view = call(hub, "confirm_destination_bound", view, candidate_id=candidate["candidate_id"], confirmed=True)
    for candidate in view["semantic"].get("pending_tardiness_confirmations", ()):
        if candidate["prior"] is None:
            view = call(hub, "confirm_tardiness_observation", view, candidate_id=candidate["candidate_id"],
                        source_revision=candidate["source_revision"], confirmed=True)
    claims = [row["id"] for row in view["claims"] if row["status"] == "PROVISIONAL" and row["source"] in original_text]
    options = [row["id"] for row in view["options"] if row["status"] == "PROVISIONAL" and row["label"] in original_text]
    if claims or options:
        view = call(hub, "confirm", view, claim_ids=claims, option_ids=options)
    return view


def replay(hub, turns, receipt_keys, *, confirm_prior):
    before, change = [turn["text"] for turn in turns]
    first = call(hub, "start", question=before)
    if confirm_prior:
        first = authorize_visible_prior(hub, first, before)
    previous_claims = {claim["id"] for claim in first["claims"]}
    after = call(hub, "turn", first, text=change)
    if after.get("temporary_analysis_withdrawn"):
        try:
            call(hub, "turn", after, text="对。")
        except ValueError as failure:
            assert "临时分析已停止" in str(failure)
        else:
            raise AssertionError("A withdrawn session accepted a new turn")
        result = {"before": readback(first, previous_claims, receipt_keys),
                  "after": readback(after, previous_claims, receipt_keys), "acknowledgment_refused": True}
        call(hub, "end", after)
        return result
    ack = call(hub, "turn", after, text="对。")
    result = {"before": readback(first, previous_claims, receipt_keys),
              "after": readback(after, previous_claims, receipt_keys),
              "acknowledged": readback(ack, previous_claims, receipt_keys)}
    call(hub, "end", ack)
    return result


def main():
    cases = {row["id"]: row["turns"] for source in CORPORA for row in load_corpus(*source) if row["id"] in CASES}
    assert cases.keys() == CASES.keys()
    with TemporaryDirectory(prefix="ph-cr04-revision-paths-") as target:
        hub = create_conversation_root(Path(target), candidate_model=ROOT / "models/v15_sequence_zh.json",
                                       candidate_sha256=DIGEST)
        rows = {key: {"raw": replay(hub, case, CASES[key], confirm_prior=False),
                      "prior_confirmed": replay(hub, case, CASES[key], confirm_prior=True)}
                for key, case in cases.items()}
    print(json.dumps({"corpora": dict(CORPORA), "model_sha256": DIGEST, "cases": rows},
                     ensure_ascii=False, sort_keys=True, indent=2))


if __name__ == "__main__":
    main()
