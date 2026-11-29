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


def screening(view):
    return [item["status"] for item in (view["analysis"] or {}).get("feasibility", ())]


async def replay(transport, model, digest):
    receipts = {}
    async with transport(model, digest) as client:
        for name, text, expectation in CASES:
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
            drafts = [item for item in edit["claims"] if item["id"] not in initial_ids and item["kind"] == "revision"]
            final = edit
            if expectation == "withdrawal":
                assert not drafts
                final = await client.request("turn", {**bind(edit), "text": "对。"})
            elif expectation in {"bound_replacement", "replacement"} or expectation == "observe" and drafts:
                [draft] = drafts
                assert prior["id"] in draft["prior_ids"] and draft["value"] == "450", name
                if expectation == "bound_replacement":
                    assert draft["metadata"]["revision_binding"]["prior_claim_id"] == prior["id"]
                final = await client.request("confirm", {**bind(edit), "accept_context": True,
                    "corrections": [{"claim_id": draft["id"], "supersedes": prior["id"]}]})
            else:
                assert not drafts, name
                if expectation == "withheld":
                    assert not any(item["id"] not in initial_ids and item["field"] == "cost_max" and
                                   item["kind"] in {"constraint", "strict_constraint"} for item in edit["claims"])
                    [operation] = edit["semantic"]["turns"][-1]["edits"]
                    assert not operation.get("prior_ids") and not operation.get("prior_claim_ids")

            [old] = [item for item in final["claims"] if item["id"] == prior["id"]]
            replacement = [item["value"] for item in final["claims"] if item["supersedes"] == prior["id"]]
            expected_status = {"withheld": "USER_CONFIRMED", "withdrawal": "WITHDRAWN",
                               "bound_replacement": "SUPERSEDED", "replacement": "SUPERSEDED"}
            if expectation != "observe":
                assert old["status"] == expected_status[expectation], name
                assert replacement == (["450"] if old["status"] == "SUPERSEDED" else []), name
            if name == "standalone_correction":
                assert before_screening == ["ACCEPT", "ACCEPT"] and screening(final) == ["ACCEPT", "REJECT"]
            receipts[name] = {"expected": expectation, "original_status": old["status"], "replacement": replacement,
                              "screening_before": before_screening, "screening_after": screening(final)}
            await client.request("end", bind(final))
    return receipts


async def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("model", type=Path)
    parser.add_argument("sha256")
    args = parser.parse_args()
    outcomes = {transport.__name__: await replay(transport, args.model.resolve(), args.sha256)
                for transport in (authenticated_api, offline_cli)}
    assert outcomes["authenticated_api"] == outcomes["offline_cli"]
    print(json.dumps(outcomes, ensure_ascii=False, sort_keys=True, indent=2))


if __name__ == "__main__":
    asyncio.run(main())
