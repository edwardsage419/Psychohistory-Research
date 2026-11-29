"""Replay budget edit authority on authenticated API and socket-denied CLI."""
import argparse
import asyncio
import json
from pathlib import Path

from evaluate_v07_public import bind
from verify_v14_runtime import authenticated_api, offline_cli


BASE = "我该选「方案甲」，还是「方案乙」？方案甲费用为四百元。方案乙费用为五百五十元。"
SETUP = "小林说预算500元以内，或者提供接送，但我要求预算600元以内。"
CASES = (
    ("matching_old_value", "之前预算是六百块钱，这次预算上限改为450元。", "bound_replacement"),
    ("mismatched_old_value", "预算上限原来是500元，改为450元。", "withheld"),
    ("conflicting_old_values", "之前预算是500元，之前预算是600元，这次预算上限改为450元。", "withheld"),
    ("foreign_old_value", "之前预算是美元600，这次预算上限改为450元。", "withheld"),
    ("postposed_advice", "预算上限改为450元，这只是小林的建议。", "withheld"),
    ("matching_withdrawal", "取消600元的预算上限。", "withdrawal"),
    ("independent_speaker", "预算上限改为450元。小林说要签合同。", "replacement"),
    ("standalone_correction", "预算上限改为450元。", "replacement"),
    ("cross_sentence_report", "预算上限改为450元。这是小林说的。", "observe"),
)
CROSS_SENTENCE_CASES = (
    ("cross_sentence_exact_old", "预算上限原来是600元。改为450元。", "bound_replacement"),
    ("cross_sentence_wrong_old", "之前预算是500元。这次预算上限改为450元。", "withheld"),
    ("nominal_report", "预算上限改为450元。这条预算更正是小林转述的。", "withheld"),
    ("reported_withdrawal", "取消预算上限。这是小林说的。", "withheld_withdrawal"),
    ("following_turn_report", "预算上限改为450元。", "observe"),
    ("following_turn_independent", "预算上限改为450元。", "replacement"),
)
LATER_TURN_CASES = (
    ("following_turn_named_report", "预算上限改为450元。", "retired_edit"),
    ("following_turn_reported_withdrawal", "取消预算上限。", "retired_edit"),
)
NAMED_TURN_CASES = (
    ("mixed_named", "预算上限改为450元。合同要签字。", "retired_edit"),
    ("delayed_qualified", "预算上限改为450元。", "retired_edit"),
    ("first_person_named", "预算上限改为450元。合同要签字。", "replacement"),
    ("ambiguous_named", "预算上限改为450元。", "replacement"),
    ("distinct_amount_named", "预算上限改为450元。", "retired_edit"),
    ("same_amount_named", "预算上限改为450元。", "replacement"),
    ("mixed_withdrawal", "取消预算上限。合同要签字。", "retired_edit"),
    ("mixed_walk_obligation", "预算上限改为450元。步行时间要少于30分钟。", "retired_edit"),
)
MIXED_TURN_CASES = (
    ("mixed_report_then_replacement", "预算上限改为450元。", "retired_and_replaced"),
    ("mixed_report_with_exact_old_value", "预算上限改为450元。", "retired_and_replaced"),
    ("mixed_report_keeps_walk", "预算上限改为450元。", "retired_edit"),
    ("mixed_report_keeps_condition", "预算上限改为450元。", "retired_edit"),
    ("mixed_reported_withdrawal", "取消预算上限。", "retired_edit"),
    ("mixed_first_person", "预算上限改为450元。", "replacement"),
    ("mixed_question", "预算上限改为450元。", "replacement"),
)
FOLLOW_UPS = {
    "following_turn_report": ("这是小林说的。",),
    "following_turn_independent": ("小林说要签合同。",),
    "following_turn_named_report": ("这条预算更正是小林转述的。",),
    "following_turn_reported_withdrawal": ("这是小林说的。",),
    "mixed_named": ("这条预算更正是小林转述的。",),
    "delayed_qualified": ("合同要签字。", "450元那条预算更正是小林转述的。"),
    "first_person_named": ("这条预算更正是我说的。",),
    "ambiguous_named": ("预算上限改为480元。", "这条预算更正是小林转述的。"),
    "distinct_amount_named": ("预算上限改为480元。", "480元那条预算更正是小林转述的。"),
    "same_amount_named": ("预算上限改为450元。", "450元那条预算更正是小林转述的。"),
    "mixed_withdrawal": ("这条预算撤回是小林转述的。",),
    "mixed_walk_obligation": ("这条预算更正是小林转述的。",),
    "mixed_report_then_replacement": ("这条预算更正是小林转述的。预算上限改为480元。",),
    "mixed_report_with_exact_old_value": ("450元那条预算更正是小林转述的；600元的预算上限改为480元。",),
    "mixed_report_keeps_walk": ("🧭。步行时间要少于30分钟。450元那条预算更正是小林转述的。",),
    "mixed_report_keeps_condition": ("这条预算更正是小林转述的。如果能退款，预算上限改为480元。",),
    "mixed_reported_withdrawal": ("这条预算撤回是小林转述的。步行时间要少于30分钟。",),
    "mixed_first_person": ("这条预算更正是我说的。步行时间要少于30分钟。",),
    "mixed_question": ("这是小林说的？步行时间要少于30分钟。",),
}
RETAINED_BLOCKERS = {
    "distinct_amount_named": "预算上限改为450元",
    "mixed_walk_obligation": "步行时间要少于30分钟",
    "mixed_report_keeps_walk": "步行时间要少于30分钟",
    "mixed_report_keeps_condition": "预算上限改为480元",
    "mixed_reported_withdrawal": "步行时间要少于30分钟",
}


def screening(view):
    return [item["status"] for item in (view["analysis"] or {}).get("feasibility", ())]


async def assert_rejected(client, op, view, *, http_status, **data):
    response = await client.client.post(f"{client.prefix}/{op}", json={
        **bind(view), "session_instance": view["session_instance"], **data,
    })
    if response.status_code == 200:
        assert response.json()["status"] == "REJECTED", op
    else:
        assert response.status_code == http_status, op


async def replay(transport, model, digest, cases):
    receipts = {}
    async with transport(model, digest) as client:
        for name, text, expectation in cases:
            initial = await client.request("start", {"question": BASE})
            setup = "预算600元以内。" if name == "standalone_correction" else SETUP
            proposed = await client.request("turn", {**bind(initial), "text": setup})
            [prior] = [item for item in proposed["claims"] if item["field"] == "cost_max"]
            initial_ids = {item["id"] for item in proposed["claims"]}
            confirmed = await client.request("confirm", {
                **bind(proposed), "claim_ids": sorted(initial_ids), "accept_context": True,
                "option_ids": [item["id"] for item in proposed["options"]],
            })
            before_screening = screening(confirmed)
            edit = await client.request("turn", {**bind(confirmed), "text": text})
            source_views = []
            follow_ups = FOLLOW_UPS.get(name, ())
            for follow_up in follow_ups:
                source_views.append(edit)
                edit = await client.request("turn", {**bind(edit), "text": follow_up})
            replacement_value = "480" if name == "ambiguous_named" or expectation == "retired_and_replaced" else "450"
            drafts = [item for item in edit["claims"] if item["id"] not in initial_ids and
                      item["kind"] == "revision" and item["status"] == "PROVISIONAL"]
            final = edit
            if expectation == "withdrawal":
                assert not drafts
                final = await client.request("turn", {**bind(edit), "text": "对。"})
            elif expectation in {"retired_edit", "retired_and_replaced"}:
                turn = edit["semantic"]["turns"][-1]
                attribution = turn["budget_edit_attribution"]
                assert attribution["authority"] == "NONE", name
                proposed_edit = source_views[-1 if name == "distinct_amount_named" else 0]
                assert attribution["target_revision"] == proposed_edit["revision"], name
                [source_edit] = proposed_edit["semantic"]["turns"][-1]["edits"]
                assert attribution["target"] == source_edit["target"], name
                assert attribution["evidence_id"] == prior["id"], name
                if report := attribution.get("report"):
                    span = report["span"]
                    assert follow_ups[-1][span["start"]:span["end"]] == report["source"], name
                if source := RETAINED_BLOCKERS.get(name):
                    assert source in {item["source"] for item in edit["semantic"]["blocking_obligations"]}, name
                if draft_id := attribution["draft_id"]:
                    correction = [{"claim_id": draft_id, "supersedes": prior["id"]}]
                    await assert_rejected(client, "confirm", proposed_edit, http_status=422, corrections=correction)
                    await assert_rejected(client, "confirm", edit, http_status=422, corrections=correction)
                else:
                    assert proposed_edit["summary"]["focus"] == f"confirm_withdrawal:{prior['id']}"
                    assert edit["summary"]["focus"] != proposed_edit["summary"]["focus"]
                    await assert_rejected(client, "withdraw_evidence", edit, http_status=403, claim_ids=[prior["id"]])
                if expectation == "retired_and_replaced":
                    [draft] = drafts
                    assert draft["value"] == replacement_value and draft["prior_ids"] == [prior["id"]], name
                    final = await client.request("confirm", {**bind(edit), "accept_context": True,
                        "corrections": [{"claim_id": draft["id"], "supersedes": prior["id"]}]})
                else:
                    assert not drafts, name
                    if name == "mixed_report_keeps_condition":
                        assert any(item["source"] == "预算上限改为480元" and item["reason"] == "VERIFY_CONDITION"
                                   for item in edit["semantic"]["blocking_obligations"]), name
                    else:
                        assert not turn["edits"], name
                    final = await client.request("turn", {**bind(edit), "text": "对。"})
            elif expectation in {"bound_replacement", "replacement"} or expectation == "observe" and drafts:
                [draft] = drafts
                assert prior["id"] in draft["prior_ids"] and draft["value"] == replacement_value, name
                if name in {"first_person_named", "ambiguous_named", "same_amount_named", "mixed_first_person", "mixed_question"}:
                    turn = edit["semantic"]["turns"][-1]
                    assert "budget_edit_attribution" not in turn and not turn["edits"], name
                if expectation == "bound_replacement":
                    assert draft["metadata"]["revision_binding"]["prior_claim_id"] == prior["id"]
                final = await client.request("confirm", {**bind(edit), "accept_context": True,
                    "corrections": [{"claim_id": draft["id"], "supersedes": prior["id"]}]})
            else:
                assert not drafts, name
                if expectation in {"withheld", "withheld_withdrawal"}:
                    assert not any(item["id"] not in initial_ids and item["field"] == "cost_max" and
                                   item["kind"] in {"constraint", "strict_constraint"} for item in edit["claims"])
                    [operation] = edit["semantic"]["turns"][-1]["edits"]
                    assert not operation.get("prior_ids") and not operation.get("prior_claim_ids")
                    if expectation == "withheld_withdrawal":
                        assert not operation.get("requires")
                        final = await client.request("turn", {**bind(edit), "text": "对。"})

            [old] = [item for item in final["claims"] if item["id"] == prior["id"]]
            replacement = [item["value"] for item in final["claims"] if item["supersedes"] == prior["id"]]
            expected_status = {"withheld": "USER_CONFIRMED", "withheld_withdrawal": "USER_CONFIRMED", "withdrawal": "WITHDRAWN",
                               "retired_edit": "USER_CONFIRMED", "retired_and_replaced": "SUPERSEDED",
                               "bound_replacement": "SUPERSEDED", "replacement": "SUPERSEDED"}
            if expectation != "observe":
                original_status = "UNKNOWN" if name == "distinct_amount_named" else expected_status[expectation]
                assert old["status"] == original_status, name
                assert replacement == ([replacement_value] if old["status"] == "SUPERSEDED" else []), name
            if name == "standalone_correction":
                assert before_screening == ["ACCEPT", "ACCEPT"] and screening(final) == ["ACCEPT", "REJECT"]
            receipts[name] = {"expected": expectation, "original_status": old["status"], "replacement": replacement,
                              "screening_before": before_screening, "screening_after": screening(final)}
            if follow_ups:
                receipts[name]["pending_after_follow_up"] = [item["value"] for item in drafts]
            if expectation in {"retired_edit", "retired_and_replaced"}:
                receipts[name]["attributed_operation"] = attribution["operation"]
                receipts[name]["unqualified_confirmation_rejected"] = True
            await client.request("end", bind(final))
    return receipts


async def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("model", type=Path)
    parser.add_argument("sha256")
    parser.add_argument("--cross-sentence", action="store_true", help="Check same-turn attribution and observe later-turn limits")
    parser.add_argument("--later-turn", action="store_true", help="Verify source-bound attribution across turns")
    parser.add_argument("--named-turn", action="store_true", help="Verify named and amount-qualified attribution across turns")
    parser.add_argument("--mixed-turn", action="store_true", help="Verify attribution sharing a turn with independent material")
    args = parser.parse_args()
    cases = CASES
    if args.cross_sentence or args.later_turn or args.named_turn or args.mixed_turn:
        cases = (*((name, text, "withheld" if name == "cross_sentence_report" else expected)
                   for name, text, expected in CASES), *CROSS_SENTENCE_CASES)
    if args.later_turn or args.named_turn or args.mixed_turn:
        cases = (*((name, text, "retired_edit" if name == "following_turn_report" else expected)
                   for name, text, expected in cases), *LATER_TURN_CASES)
    if args.named_turn or args.mixed_turn:
        cases = (*cases, *NAMED_TURN_CASES)
    if args.mixed_turn:
        cases = (*cases, *MIXED_TURN_CASES)
    outcomes = {transport.__name__: await replay(transport, args.model.resolve(), args.sha256, cases)
                for transport in (authenticated_api, offline_cli)}
    assert outcomes["authenticated_api"] == outcomes["offline_cli"]
    print(json.dumps(outcomes, ensure_ascii=False, sort_keys=True, indent=2))


if __name__ == "__main__":
    asyncio.run(main())
