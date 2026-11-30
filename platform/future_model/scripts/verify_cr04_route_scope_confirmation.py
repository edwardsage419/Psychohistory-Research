"""Replay explicit confirmation of public S02 route scope in both native entry points."""

import argparse
import asyncio
import json
from pathlib import Path

from diagnose_cr04_unnamed_route_revision import EDIT, STATION, public_probe
from evaluate_v07_public import bind
from verify_cr12_budget_edit_transport import assert_rejected
from verify_cr12_refund_transport import turn
from verify_cr12_route_scope_transport import claim_summary, confirm_route
from verify_v14_runtime import authenticated_api, offline_cli


OP = "confirm_route_scope_revision"


async def say(client, view, text):
    return await client.request("turn", {**bind(view), "text": text})


def selected(view):
    review = turn(view)["route_scope_review"]
    assert review["authority"] == "NONE"
    return {"candidate_id": review["current"]["target"]["id"], "source_revision": review["source_revision"]}


async def public_comparison(client):
    probe = public_probe()
    start = await client.request("start", {"question": probe.before})
    unconfirmed = await say(client, start, probe.change)
    await assert_rejected(client, OP, unconfirmed, http_status=422, confirmed=True,
                          prior_claim_id="0" * 32, **selected(unconfirmed))
    assert not unconfirmed["claims"] and unconfirmed["analysis"] is None
    await client.request("end", bind(unconfirmed))
    outputs = {}
    for named in (False, True):
        initial = await client.request("start", {"question": probe.before})
        verified = await confirm_route(client, initial, "车站")
        [original] = verified["claims"]
        phrase = "车站的步行上限改为十二分钟，其他条件保留。" if named else probe.change
        review = await say(client, verified, phrase)
        if named:
            [edit] = turn(review)["destination_edit_candidates"]
            result = await client.request("confirm_destination_bound", {**bind(review),
                "candidate_id": edit["destination"]["id"], "prior_claim_id": original["id"], "confirmed": True})
        else:
            options = {**selected(review), "prior_claim_id": original["id"]}
            await assert_rejected(client, OP, review, http_status=403, **options)
            await assert_rejected(client, OP, verified, http_status=422, confirmed=True, **options)
            result = await client.request(OP, {**bind(review), **options, "confirmed": True})
            await assert_rejected(client, OP, result, http_status=422, confirmed=True, **options)
        first, second = result["claims"]
        assert second["supersedes"] == first["id"] and result["analysis"] is None
        outputs["named" if named else "receipt"] = claim_summary(result)
        if not named:
            held = await say(client, result, "步行上限改为十分钟。")
            assert turn(held)["route_revision_hold"]["reason"] == "CONFIRMED_ROUTE_SCOPE"
            assert claim_summary(held) == outputs["receipt"]
            explicit = await say(client, held, "车站的步行上限改为十分钟。")
            [edit] = turn(explicit)["destination_edit_candidates"]
            result = await client.request("confirm_destination_bound", {**bind(explicit),
                "candidate_id": edit["destination"]["id"], "prior_claim_id": second["id"], "confirmed": True})
            assert result["claims"][-1]["supersedes"] == second["id"]
            outputs["qualified_followup"] = claim_summary(result)
        await client.request("end", bind(result))
    assert outputs["named"] == outputs["receipt"] == [
        ["route_walk_max::任何一套都", "车站", "15", "SUPERSEDED"],
        ["route_walk_max::任何一套都", "车站", "12", "USER_CONFIRMED"],
    ]
    assert outputs["qualified_followup"][-1] == ["route_walk_max::任何一套都", "车站", "10", "USER_CONFIRMED"]
    first = await client.request("start", {"question": probe.before})
    confirmed = await confirm_route(client, first, "车站")
    [route] = confirmed["claims"]
    qualified = await say(client, confirmed, "步行上限改为十二分钟。这个只适用于周末。")
    await assert_rejected(client, OP, qualified, http_status=422, confirmed=True,
                          prior_claim_id=route["id"], **selected(qualified))
    assert claim_summary(qualified) == claim_summary(confirmed)
    await client.request("end", bind(qualified))
    outputs["suffix_qualification_rejected"] = True
    return outputs


def screening(view):
    return {item["label"]: item["status"] for item in view["analysis"]["feasibility"]}


async def measured_comparison(client):
    decision = "我该选「方案甲」，还是「方案乙」？方案甲每周到岗1天，方案乙每周到岗4天。我每周最多到岗4天。"
    view = await client.request("start", {"question": decision + STATION})
    view = await confirm_route(client, view, "车站")
    prior = next(claim for claim in view["claims"] if claim["kind"] == "route_bound")
    view = await client.request("confirm", {**bind(view), "accept_context": True,
        "claim_ids": [c["id"] for c in view["claims"] if c["status"] == "PROVISIONAL"],
        "option_ids": [item["id"] for item in view["options"]]})
    assert view["analysis"] is None
    for option in view["options"]:
        minutes = 11 if option["label"] == "方案甲" else 13
        view = await client.request("record_destination_observation", {**bind(view),
            "option_id": option["id"], "confirmed": True, "observation": {"destination": "车站", "all_options": True,
                "interval": {"lower": minutes, "upper": minutes, "unit": "minute", "kind": "fact",
                             "source": option["label"] + "到车站的实测记录"}}})
    original = screening(view)
    assert original == {"方案甲": "ACCEPT", "方案乙": "ACCEPT"}
    review = await say(client, view, EDIT)
    updated = await client.request(OP, {**bind(review), **selected(review), "prior_claim_id": prior["id"], "confirmed": True})
    assert updated["analysis"] is None and not updated["semantic"]["blocking_obligations"]
    view = await client.request("confirm", {**bind(updated), "accept_context": True})
    corrected = screening(view)
    assert corrected == {"方案甲": "ACCEPT", "方案乙": "REJECT"}
    await client.request("end", bind(view))
    return {"at_15_minutes": original, "at_12_minutes": corrected, "requires_context_confirmation": True}


async def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("model", type=Path)
    parser.add_argument("sha256")
    args = parser.parse_args()
    results = {}
    for transport in (authenticated_api, offline_cli):
        async with transport(args.model.resolve(), args.sha256) as client:
            results[transport.__name__] = {"public": await public_comparison(client),
                                           "measured": await measured_comparison(client)}
    assert results["authenticated_api"] == results["offline_cli"]
    print(json.dumps(results, ensure_ascii=False, indent=2, sort_keys=True))


if __name__ == "__main__":
    asyncio.run(main())
