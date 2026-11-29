"""Replay read-only route scope review through the authenticated API and offline CLI."""
import argparse
import asyncio
import json
from pathlib import Path

from diagnose_cr04_unnamed_route_revision import CASES, CLINIC, EDIT, STATION, WEEKEND, public_probe
from evaluate_v07_public import bind
from verify_cr12_budget_edit_transport import assert_rejected
from verify_cr12_refund_transport import check_anchor, turn
from verify_v14_runtime import authenticated_api, offline_cli


LEGACY_S02_GENERIC = "01a68c5479f5a755d1de0aae58656437"


def claim_summary(view):
    return [[claim[key] for key in ("field", "subject", "value", "status")] for claim in view["claims"]]


async def confirm_route(client, view, destination):
    [frame] = [frame for frame in turn(view)["frames"]
               if frame.get("destination_bound", {}).get("destination", {}).get("source") == destination]
    return await client.request("confirm_destination_bound", {**bind(view), "candidate_id": frame["id"], "confirmed": True})


async def replay(client, probe, *, confirm_prior=False, expect_held=False):
    start = await client.request("start", {"question": probe.before})
    previous = start
    if confirm_prior or probe.withdraw_prior:
        previous = await confirm_route(client, previous, "车站")
        if probe.withdraw_prior:
            [claim] = [item for item in previous["claims"] if item["kind"] == "route_bound"]
            previous = await client.request("withdraw_evidence", {**bind(previous), "claim_ids": [claim["id"]], "confirmed": True})
    for phrase in probe.intervening:
        previous = await client.request("turn", {**bind(previous), "text": phrase})
    after = await client.request("turn", {**bind(previous), "text": probe.change})
    receipt = turn(after).get("route_scope_review")
    assert bool(receipt) == probe.expected, probe.name
    if receipt:
        assert receipt["outcome"] == "PRIOR_ROUTE_SCOPE_REVIEW" and receipt["authority"] == "NONE", probe.name
        assert receipt["prior_revision"] == start["revision"] and receipt["source_revision"] == after["revision"]
        assert receipt["prior_source"]["source"] == (probe.expected_prior or STATION).rstrip("。")
        assert receipt["prior_frame_id"] == receipt["prior_source"]["id"]
        prior, current = receipt["prior"], receipt["current"]
        assert prior["operator"] == current["operator"] == "<=" and current["duration"]["unit"] == "minute"
        assert current["destination"] is None and current["option_scope"] is None
        for anchor in (receipt["prior_source"], prior["destination"], prior["comparison"], prior["duration"]["anchor"],
                       *(prior[name] for name in ("scope", "time_scope") if name in prior)):
            check_anchor(anchor, probe.before)
        for anchor in (current["target"], current["marker"], current["duration"]["anchor"], current["time_scope"]):
            if anchor:
                check_anchor(anchor, probe.change)
        await assert_rejected(client, "confirm_destination_bound", after, http_status=422,
                              candidate_id=current["target"]["id"], confirmed=True)
        if expect_held and receipt.get("generic_draft_withheld"):
            assert any(item["target"] == current["target"] and item["needs_target"] for item in turn(after)["edits"])
            assert not any(claim["field"] == "duration_walk_max" and claim["source"] == current["target"]["source"]
                           for claim in after["claims"]), probe.name
    if confirm_prior and expect_held:
        assert receipt["generic_draft_withheld"] is True
        await assert_rejected(client, "confirm", after, http_status=422, claim_ids=[LEGACY_S02_GENERIC])
    retained = None
    if probe.obligation:
        uses = (*after["semantic"]["blocking_obligations"], *after["claims"])
        retained = any(item["source"] == probe.obligation for item in uses)
        assert retained, probe.name
    ack = await client.request("turn", {**bind(after), "text": "对。"})
    assert "route_scope_review" not in turn(ack)
    if receipt:
        assert claim_summary(after) == claim_summary(ack), probe.name
    if probe.withdraw_prior:
        [old] = [item for item in ack["claims"] if item["kind"] == "route_bound"]
        assert old["status"] == "WITHDRAWN"
    result = {"receipt": receipt, "obligation_retained": retained, "readonly_selection_rejected": bool(receipt),
              "claims_after_short_ack": claim_summary(ack)}
    if confirm_prior:
        await assert_rejected(client, "confirm_destination_bound", after, http_status=422,
                              candidate_id=receipt["current"]["target"]["id"], confirmed=True)
        if expect_held:
            await assert_rejected(client, "confirm", after, http_status=422, claim_ids=[LEGACY_S02_GENERIC])
            [prior] = ack["claims"]
            assert prior["value"] == "15" and prior["status"] == "USER_CONFIRMED"
            named = await client.request("turn", {**bind(ack), "text": "车站的步行上限改为十二分钟。"})
            [edit] = turn(named)["destination_edit_candidates"]
            assert edit["prior_source_revision"] == receipt["prior_revision"]
            ack = await client.request("confirm_destination_bound", {
                **bind(named), "candidate_id": edit["destination"]["id"], "prior_claim_id": prior["id"], "confirmed": True,
            })
            assert [(item["subject"], item["value"], item["status"]) for item in ack["claims"]] == [
                ("车站", "15", "SUPERSEDED"), ("车站", "12", "USER_CONFIRMED"),
            ]
            result["named_followup"] = claim_summary(ack)
            result["generic_confirmation_rejected"] = True
        else:
            [draft] = [item for item in ack["claims"] if item["field"] == "duration_walk_max"]
            assert draft["status"] == "PROVISIONAL" and not draft["prior_ids"]
            ack = await client.request("confirm", {**bind(ack), "claim_ids": [draft["id"]]})
            assert [(item["value"], item["status"]) for item in ack["claims"]] == [
                ("15", "USER_CONFIRMED"), ("12", "USER_CONFIRMED"),
            ]
            result["explicit_generic_confirmation"] = claim_summary(ack)
    await client.request("end", bind(ack))
    return result


async def named_control(client):
    before = await client.request("start", {"question": WEEKEND})
    station = await confirm_route(client, before, "车站")
    [original] = station["claims"]
    other_turn = await client.request("turn", {**bind(station), "text": "周末" + CLINIC})
    other = await confirm_route(client, other_turn, "诊所")
    [clinic] = [item for item in other["claims"] if item["subject"] == "诊所"]
    draft = await client.request("turn", {**bind(other), "text": "周末车站的步行上限改为十二分钟。"})
    [edit] = turn(draft)["destination_edit_candidates"]
    assert edit["prior_source_revision"] == before["revision"]
    base = {"candidate_id": edit["destination"]["id"], "confirmed": True}
    await assert_rejected(client, "confirm_destination_bound", other, http_status=422, **base, prior_claim_id=original["id"])
    await assert_rejected(client, "confirm_destination_bound", draft, http_status=422, **base, prior_claim_id=clinic["id"])
    await assert_rejected(client, "confirm_destination_bound", draft, http_status=422, **base)
    checked = await client.request("confirm_destination_bound", {**bind(draft), **base, "prior_claim_id": original["id"]})
    assert [(item["subject"], item["value"], item["status"]) for item in checked["claims"]] == [
        ("车站", "15", "SUPERSEDED"), ("诊所", "20", "USER_CONFIRMED"), ("车站", "12", "USER_CONFIRMED"),
    ]
    await client.request("end", bind(checked))
    return claim_summary(checked)


async def generic_control(client, *, with_route=False):
    view = await client.request("start", {"question": "步行最多二十分钟。"})
    [original] = view["claims"]
    view = await client.request("confirm", {**bind(view), "claim_ids": [original["id"]]})
    if with_route:
        view = await client.request("turn", {**bind(view), "text": STATION})
        view = await confirm_route(client, view, "车站")
    changed = await client.request("turn", {**bind(view), "text": EDIT})
    [draft] = [item for item in changed["claims"] if item["kind"] == "revision"]
    assert draft["prior_ids"] == [original["id"]] and "route_scope_review" not in turn(changed)
    expected = [("20", "SUPERSEDED"), ("12", "USER_CONFIRMED")]
    if with_route:
        ack = await client.request("confirm", {
            **bind(changed), "corrections": [{"claim_id": draft["id"], "supersedes": original["id"]}],
        })
        expected.insert(1, ("15", "USER_CONFIRMED"))
    else:
        ack = await client.request("turn", {**bind(changed), "text": "对。"})
    assert [(item["value"], item["status"]) for item in ack["claims"]] == expected
    await client.request("end", bind(ack))
    return claim_summary(ack)


async def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("model", type=Path)
    parser.add_argument("sha256")
    parser.add_argument("--expect-held", action="store_true", help="Verify the source-bound generic-draft hold.")
    args = parser.parse_args()
    public = public_probe()
    results = {}
    for transport in (authenticated_api, offline_cli):
        async with transport(args.model.resolve(), args.sha256) as client:
            controls = {
                "cases": {probe.name: await replay(client, probe, expect_held=args.expect_held) for probe in (public, *CASES)},
                "confirmed_s02": await replay(client, public, confirm_prior=True, expect_held=args.expect_held),
                "named_control": await named_control(client), "generic_control": await generic_control(client),
            }
            if args.expect_held:
                controls["generic_with_route"] = await generic_control(client, with_route=True)
            results[transport.__name__] = controls
    assert results["authenticated_api"] == results["offline_cli"]
    print(json.dumps(results, ensure_ascii=False, indent=2, sort_keys=True))


if __name__ == "__main__":
    asyncio.run(main())
