"""Replay outlet count receipts through the authenticated API and offline CLI."""
import argparse
import asyncio
from hashlib import sha256
import json
from pathlib import Path

from diagnose_cr04_outlet_count_revision import BEFORE, CASES, EDIT, Probe, public_probe
from evaluate_v07_public import bind
from verify_cr12_budget_edit_transport import assert_rejected
from verify_cr12_refund_transport import check_anchor, turn
from verify_v14_runtime import authenticated_api, offline_cli


ADDITIONAL = (
    Probe("suffix_condition_clause", BEFORE, "家里空插座数量改为两个，前提是拔掉烤箱。"),
    Probe("suffix_condition_sentence", BEFORE, "家里空插座数量改为两个。前提是拔掉烤箱。"),
    Probe("following_report_clause", BEFORE, "家里空插座数量改为两个，这是物业说的。"),
    Probe("following_report_sentence", BEFORE, "家里空插座数量改为两个。这条插座更正是小林转述的。"),
    Probe("only_as_condition", "只有一个空插座，才考虑换烤箱。", EDIT),
    Probe("only_as_condition_over_newline", "只有一个空插座\n才考虑换烤箱。", EDIT),
    Probe("another_reporter", BEFORE, "房东说，" + EDIT),
    Probe("ascii_single_quoted_example", BEFORE, "'示例。" + EDIT + "'"),
    Probe("explicit_negative_old", BEFORE, "家里空插座数量改为两个，之前的-1个不准。"),
    Probe("explicit_old_with_wrong_unit", BEFORE, "家里空插座数量改为两个，之前的两人不准。"),
)


def check_candidate(candidate, text):
    assert candidate["authority"] == "NONE" and candidate["unit"] == "item"
    for key in ("anchor", "property", "quantity", "location_anchor", "availability_anchor"):
        if anchor := candidate[key]:
            check_anchor(anchor, text)
    assert bool(candidate["location"]) == bool(candidate["location_anchor"])
    assert bool(candidate["availability"]) == bool(candidate["availability_anchor"])


async def replay(client, probe):
    before = await client.request("start", {"question": probe.before})
    input_view = before
    if probe.name == "S04":
        input_view = await client.request("confirm", {**bind(before), "accept_context": True})
    after = await client.request("turn", {**bind(input_view), "text": probe.after})
    prior_candidates = turn(before).get("outlet_count_candidates", [])
    candidates = turn(after).get("outlet_count_candidates", [])
    for origins, text in ((prior_candidates, probe.before), (candidates, probe.after)):
        for candidate in origins:
            check_candidate(candidate, text)
    revision = turn(after).get("outlet_count_revision")
    assert (revision["outcome"] if revision else None) == probe.expected, probe.name
    if revision:
        assert revision["authority"] == "NONE", probe.name
        assert revision["prior_revision"] == before["revision"] and revision["source_revision"] == after["revision"]
        assert revision["prior"] in prior_candidates and revision["current"] in candidates
        if notice := revision["revision_notice"]:
            check_anchor(notice, probe.after)
        readonly = sha256(revision["current"]["anchor"]["id"].encode()).hexdigest()[:32]
        await assert_rejected(client, "confirm", after, http_status=422, claim_ids=[readonly])
    retained = None
    if probe.obligation:
        retained = [item["source"] for item in after["semantic"]["blocking_obligations"]
                    if item["source"] == probe.obligation]
        assert retained, probe.name
    ack = await client.request("turn", {**bind(after), "text": "对。"})
    assert all(not claim["field"].startswith("open_quantity:") for view in (before, after, ack)
               for claim in view["claims"]), probe.name
    assert "outlet_count_revision" not in turn(ack), probe.name
    if probe.name == "S04":
        assert revision["current"]["location"] is None and revision["current"]["availability"] is None
        await assert_rejected(client, "confirm", after, http_status=422, claim_ids=[readonly])
    await client.request("end", bind(ack))
    return {
        "prior_candidates": prior_candidates, "candidates": candidates, "revision": revision,
        "descriptive_selection_rejected": bool(revision), "retained_obligation": retained,
        "stale_confirmation_rejected": probe.name == "S04",
    }


async def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("model", type=Path)
    parser.add_argument("sha256")
    args = parser.parse_args()
    probes = (public_probe(), *CASES, *ADDITIONAL)
    receipts = {}
    for transport in (authenticated_api, offline_cli):
        async with transport(args.model.resolve(), args.sha256) as client:
            receipts[transport.__name__] = {probe.name: await replay(client, probe) for probe in probes}
    assert receipts["authenticated_api"] == receipts["offline_cli"]
    print(json.dumps(receipts, ensure_ascii=False, sort_keys=True, indent=2))


if __name__ == "__main__":
    asyncio.run(main())
