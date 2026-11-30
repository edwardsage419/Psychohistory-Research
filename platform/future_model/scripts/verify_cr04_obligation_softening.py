"""Verify explicit S10 qualitative softening across the two native entry points."""

import argparse
import asyncio
import json
from pathlib import Path

from evaluate_v07_public import CORPORA, bind, load_corpus
from psychohistory.decision_obligation_revision import HALF_DAY_GOAL_FIELD
from verify_cr04_option_replacement import screening
from verify_cr12_budget_edit_transport import assert_rejected
from verify_v14_runtime import authenticated_api, offline_cli


OP = "confirm_obligation_softening"
QUESTION = "我想在「方案甲」和「方案乙」之间选一个。每周至少保留半天。方案甲：费用400元。方案乙：费用600元。预算最多500元。"


def selection(view):
    review = view["semantic"]["turns"][-1]["obligation_softening_review"]
    assert review["authority"] == "NONE"
    return {"candidate_id": review["target"]["id"], "source_revision": review["source_revision"],
            "prior_obligation_id": review["prior"]["id"], "prior_source_revision": review["prior"]["revision"]}


async def replay(client, original, change):
    public = await client.request("start", {"question": original})
    public_review = await client.request("turn", {**bind(public), "text": change})
    assert public_review["semantic"]["blocking_obligations"]
    assert selection(public_review)["prior_source_revision"] == public["revision"]
    public_result = await client.request(OP, {**bind(public_review), **selection(public_review), "confirmed": True})
    assert not public_result["semantic"]["blocking_obligations"] and public_result["analysis"] is None
    assert any((item["field"], item["value"], item["unit"]) == (HALF_DAY_GOAL_FIELD, "半天", "") for item in public_result["claims"])
    await client.request("end", bind(public_result))

    initial = await client.request("start", {"question": QUESTION})
    before = await client.request("confirm", {**bind(initial), "accept_context": True,
        "claim_ids": [item["id"] for item in initial["claims"]], "option_ids": [item["id"] for item in initial["options"]]})
    assert before["analysis"] is None
    reviewed = await client.request("turn", {**bind(before), "text": change})
    picked = selection(reviewed)
    await assert_rejected(client, OP, reviewed, http_status=403, **picked)
    await assert_rejected(client, OP, before, http_status=422, **picked, confirmed=True)
    wrong = {**picked, "prior_source_revision": reviewed["revision"]}
    await assert_rejected(client, OP, reviewed, http_status=422, **wrong, confirmed=True)
    applied = await client.request(OP, {**bind(reviewed), **picked, "confirmed": True})
    assert applied["analysis"] is None
    checked = await client.request("confirm", {**bind(applied), "accept_context": True})
    outcome = screening(checked)
    assert outcome == {"方案甲": "ACCEPT", "方案乙": "REJECT"}
    again = await client.request("turn", {**bind(checked), "text": "每周至少保留半天。"})
    assert again["analysis"] is None and again["semantic"]["blocking_obligations"]
    candidate = await client.request("turn", {**bind(again), "text": change})
    assert selection(candidate)["prior_source_revision"] == again["revision"]
    await client.request("end", bind(candidate))
    return {"public_qualitative_confirmed": True, "budget_comparison": outcome,
            "restated_hard_bound_retained": True, "incorrect_or_stale_rejected": 3}


async def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("model", type=Path)
    parser.add_argument("sha256")
    args = parser.parse_args()
    [case] = [row for source in CORPORA for row in load_corpus(*source) if row["id"] == "S10"]
    original, change = [row["text"] for row in case["turns"]]
    results = {}
    for transport in (authenticated_api, offline_cli):
        async with transport(args.model.resolve(), args.sha256) as client:
            results[transport.__name__] = await replay(client, original, change)
    assert results["authenticated_api"] == results["offline_cli"]
    print(json.dumps(results, ensure_ascii=False, sort_keys=True, indent=2))


if __name__ == "__main__":
    asyncio.run(main())
