"""Verify walk-revision condition receipts through the authenticated API and offline CLI."""

import argparse
import asyncio
from hashlib import sha256
import json
from pathlib import Path

from diagnose_cr04_walk_condition_boundary import CASES
from evaluate_v07_public import bind
from verify_cr12_budget_edit_transport import assert_rejected
from verify_cr12_refund_transport import check_anchor, turn
from verify_cr12_route_scope_transport import claim_summary, confirm_route, generic_control, named_control
from verify_v14_runtime import authenticated_api, offline_cli


LEGACY_LINKED_WALK_ID = "9e6966136bb6b9107667fb7294ce4bf1"
NEGATIVE_BRANCHES = {"unless", "alternative_branch_after_completed_first"}


async def setup(client, case):
    before = await client.request("start", {"question": case.before})
    if case.mode == "route":
        return await confirm_route(client, before, "车站")
    if case.mode == "generic":
        [original] = before["claims"]
        return await client.request("confirm", {**bind(before), "claim_ids": [original["id"]]})
    return before


def former_route_selection(before, case):
    [old] = [claim for claim in before["claims"] if claim["kind"] == "route_bound"]
    digest = sha256(case.text.encode()).hexdigest()
    start = case.text.index("车站", case.text.index(case.target))
    candidate = sha256(f"{digest}:{start}:{start + len('车站')}".encode()).hexdigest()[:24]
    return {"candidate_id": candidate, "prior_claim_id": old["id"], "confirmed": True}


async def replay_condition(client, case, before, after):
    current = turn(after)
    [receipt] = [item for item in current["walk_revision_conditions"] if item["target"]["source"] == case.target]
    assert receipt["authority"] == "NONE" and receipt["source_revision"] == after["revision"]
    assert receipt["polarity"] == ("when_false" if case.name in NEGATIVE_BRANCHES else "when_true"), case.name
    for anchor in (receipt["target"], receipt["guard"], receipt["duration"]["anchor"]):
        check_anchor(anchor, case.text)
    assert receipt["duration"]["unit"] == "minute" and receipt["duration"]["lower"] == "12"
    assert not any(item["target"]["source"] == case.target for item in current.get("destination_edit_candidates", ()))
    assert not any(item["field"] == "duration_walk_max" and item["source"] == case.target for item in after["claims"])
    assert any(item["span"] == receipt["target"]["span"] and item["condition"] == receipt["guard"]["source"]
               and item["reason"] == "VERIFY_CONDITION" for item in after["semantic"]["blocking_obligations"])
    for old in before["claims"]:
        if old["status"] == "USER_CONFIRMED":
            [same] = [item for item in after["claims"] if item["id"] == old["id"]]
            assert (same["value"], same["status"]) == (old["value"], "USER_CONFIRMED")
    if case.mode == "route":
        operation, args = "confirm_destination_bound", former_route_selection(before, case)
    else:
        ident = (LEGACY_LINKED_WALK_ID if case.name == "newline"
                 else sha256(receipt["target"]["id"].encode()).hexdigest()[:32])
        operation, args = "confirm", {"claim_ids": [ident]}
    await assert_rejected(client, operation, after, http_status=422, **args)
    ack = await client.request("turn", {**bind(after), "text": "对。"})
    assert [item for item in claim_summary(ack) if item[0].startswith(("route_walk_max:", "duration_walk_max"))] == [
        item for item in claim_summary(after) if item[0].startswith(("route_walk_max:", "duration_walk_max"))
    ], case.name
    await assert_rejected(client, operation, after, http_status=422, **args)
    if case.obligation and "预算" in case.obligation:
        [budget] = [item for item in ack["claims"] if item["field"] == "cost_max" and item["source"] == case.obligation]
        if budget["status"] == "PROVISIONAL":
            ack = await client.request("confirm", {**bind(ack), "claim_ids": [budget["id"]]})
        assert next(item["status"] for item in ack["claims"] if item["id"] == budget["id"]) == "USER_CONFIRMED"
    await client.request("end", bind(ack))
    return {"condition": receipt, "claims": claim_summary(ack), "current_and_stale_rejected": True}


async def replay_independent(client, case, before, after):
    assert not turn(after).get("walk_revision_conditions"), case.name
    [original] = before["claims"]
    if case.mode == "route":
        [candidate] = turn(after)["destination_edit_candidates"]
        checked = await client.request("confirm_destination_bound", {
            **bind(after), "candidate_id": candidate["destination"]["id"], "prior_claim_id": original["id"], "confirmed": True,
        })
    else:
        [draft] = [item for item in after["claims"] if item["kind"] == "revision" and item["source"] == case.target]
        assert draft["prior_ids"] == [original["id"]]
        checked = await client.request("confirm", {
            **bind(after), "corrections": [{"claim_id": draft["id"], "supersedes": original["id"]}],
        })
    assert [(item["value"], item["status"]) for item in checked["claims"]] == [
        (original["value"], "SUPERSEDED"), ("12", "USER_CONFIRMED"),
    ]
    await client.request("end", bind(checked))
    return {"condition": None, "claims": claim_summary(checked)}


async def replay(client, case):
    before = await setup(client, case)
    after = await client.request("turn", {**bind(before), "text": case.text})
    if case.obligation:
        sources = (*after["semantic"]["blocking_obligations"], *after["claims"])
        assert any(item["source"] == case.obligation for item in sources), case.name
    if case.conditioned:
        return await replay_condition(client, case, before, after)
    return await replay_independent(client, case, before, after)


async def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("model", type=Path)
    parser.add_argument("sha256")
    args = parser.parse_args()
    results = {}
    for transport in (authenticated_api, offline_cli):
        async with transport(args.model.resolve(), args.sha256) as client:
            results[transport.__name__] = {
                "cases": {case.name: await replay(client, case) for case in CASES},
                "named_control": await named_control(client), "generic_control": await generic_control(client, with_route=True),
            }
    assert results["authenticated_api"] == results["offline_cli"]
    print(json.dumps(results, ensure_ascii=False, indent=2, sort_keys=True))


if __name__ == "__main__":
    asyncio.run(main())
