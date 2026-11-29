"""Replay ambiguous and attributed walk revisions through both v0.9 transports."""

import argparse
import asyncio
from hashlib import sha256
import json
from pathlib import Path

from diagnose_cr04_route_hold_ambiguity import CASES, GENERIC, probe, public_probe
from evaluate_v07_public import bind
from verify_cr12_budget_edit_transport import assert_rejected
from verify_cr12_refund_transport import check_anchor, turn
from verify_cr12_route_scope_transport import claim_summary, generic_control, named_control
from verify_v14_runtime import authenticated_api, offline_cli


LEGACY_LINKED_WALK_ID = "9e6966136bb6b9107667fb7294ce4bf1"
EXTRA = (
    probe("questioned_attribution", GENERIC, "步行上限改为十二分钟。这是朋友说的？", "HOLD", confirm="generic"),
    probe("ascii_named_attribution", GENERIC, "步行上限改为十二分钟。这是Alice说的。", "HOLD", confirm="generic"),
)


async def setup(client, case):
    view = None
    sources = {}
    for phrase in case.prior:
        if view is None:
            view = await client.request("start", {"question": phrase})
        else:
            view = await client.request("turn", {**bind(view), "text": phrase})
        sources[turn(view)["raw_turn"]["revision"]] = phrase
        if case.confirm in {"generic", "both"}:
            ids = [c["id"] for c in view["claims"] if c["field"] == "duration_walk_max" and c["status"] == "PROVISIONAL"]
            if ids:
                view = await client.request("confirm", {**bind(view), "claim_ids": ids})
        if case.confirm in {"route", "both"}:
            frames = [frame for frame in turn(view)["frames"] if frame.get("destination_bound")]
            for frame in frames:
                view = await client.request("confirm_destination_bound", {
                    **bind(view), "candidate_id": frame["id"], "confirmed": True,
                })
    if case.withdraw:
        [claim] = [c for c in view["claims"] if c["kind"] == "route_bound" and c["subject"] == case.withdraw]
        view = await client.request("withdraw_evidence", {**bind(view), "claim_ids": [claim["id"]], "confirmed": True})
    return view, sources


def hold_receipt(after, sources, case):
    current = turn(after)
    if review := current.get("route_scope_review"):
        assert review["generic_draft_withheld"] and "route_revision_hold" not in current, case.name
        check_anchor(review["prior_source"], sources[review["prior_revision"]])
        check_anchor(review["current"]["target"], case.change)
        return review["current"]["target"], "PRIOR_ROUTE_SCOPE_REVIEW"
    hold = current["route_revision_hold"]
    assert hold["authority"] == "NONE" and hold["source_revision"] == after["revision"]
    assert hold["target"]["source"] == case.source
    check_anchor(hold["target"], case.change)
    if attribution := hold.get("attribution"):
        check_anchor(attribution, case.change)
        [frame] = [frame for frame in current["frames"] if frame["span"] == hold["target"]["span"]]
        expected = "UNKNOWN" if case.name == "questioned_attribution" else "REPORTED"
        assert frame["epistemic"] == expected
        assert hold["reason"] == ("ATTRIBUTION_UNCLEAR" if expected == "UNKNOWN" else "ATTRIBUTED_REVISION")
        assert not any(edit.get("challenged_claim_ids") for edit in current["edits"] if edit["target"] == hold["target"])
    else:
        assert hold["reason"] == "AMBIGUOUS_ROUTE" and len(hold["possible_routes"]) > 1
        assert hold["possible_routes"][-1]["source_revision"] == max(sources)
        for route in hold["possible_routes"]:
            check_anchor(route["anchor"], sources[route["source_revision"]])
            assert route["operator"] in {"<", "<="}
    return hold["target"], hold["reason"]


async def replay(client, case):
    before, sources = await setup(client, case)
    after = await client.request("turn", {**bind(before), "text": case.change})
    drafts = [c for c in after["claims"] if c["field"] == "duration_walk_max" and c["source"] == case.source
              and c["status"] == "PROVISIONAL" and c["source_revision"] == after["revision"]]
    reason = None
    if case.expected == "HOLD":
        assert not drafts, case.name
        target, reason = hold_receipt(after, sources, case)
        assert all(next(item for item in after["claims"] if item["id"] == old["id"])["status"] == "USER_CONFIRMED"
                   for old in before["claims"] if old["status"] == "USER_CONFIRMED"), case.name
        ident = (LEGACY_LINKED_WALK_ID if case.name == "report_of_linked_generic"
                 else sha256(target["id"].encode()).hexdigest()[:32])
        await assert_rejected(client, "confirm", after, http_status=422, claim_ids=[ident])
    else:
        assert not turn(after).get("route_revision_hold"), case.name
        assert bool(drafts) == (case.expected == "KEEP"), case.name
    if case.obligation:
        items = (*after["semantic"]["blocking_obligations"], *after["claims"])
        assert any(item["source"] == case.obligation for item in items), case.name
    ack = await client.request("turn", {**bind(after), "text": "对。"})
    if case.expected == "HOLD":
        assert claim_summary(ack) == claim_summary(after), case.name
        await assert_rejected(client, "confirm", after, http_status=422, claim_ids=[ident])
    named = None
    if case.name == "confirmed_two_destinations":
        [station] = [item for item in before["claims"] if item["subject"] == "车站"]
        draft = await client.request("turn", {**bind(ack), "text": "车站的步行上限改为十二分钟。"})
        [edit] = turn(draft)["destination_edit_candidates"]
        ack = await client.request("confirm_destination_bound", {
            **bind(draft), "candidate_id": edit["destination"]["id"], "prior_claim_id": station["id"], "confirmed": True,
        })
        named = claim_summary(ack)
        assert [(item[1], item[2], item[3]) for item in named] == [
            ("车站", "15", "SUPERSEDED"), ("诊所", "20", "USER_CONFIRMED"), ("车站", "12", "USER_CONFIRMED"),
        ]
    await client.request("end", bind(ack))
    return {"reason": reason, "draft_retained": bool(drafts), "claims": claim_summary(after), "named_followup": named}


async def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("model", type=Path)
    parser.add_argument("sha256")
    args = parser.parse_args()
    fixed = public_probe()
    cases = (probe(fixed.name, fixed.before, fixed.change, "HOLD", obligation=fixed.obligation), *CASES, *EXTRA)
    results = {}
    for transport in (authenticated_api, offline_cli):
        async with transport(args.model.resolve(), args.sha256) as client:
            results[transport.__name__] = {
                "cases": {case.name: await replay(client, case) for case in cases},
                "named_control": await named_control(client), "generic_control": await generic_control(client, with_route=True),
            }
    assert results["authenticated_api"] == results["offline_cli"]
    print(json.dumps(results, ensure_ascii=False, indent=2, sort_keys=True))


if __name__ == "__main__":
    asyncio.run(main())
