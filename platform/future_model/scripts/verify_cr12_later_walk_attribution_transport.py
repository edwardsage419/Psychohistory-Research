"""Verify later walk reports with the authenticated API and the offline CLI."""

import argparse
import asyncio
import json
from pathlib import Path

from diagnose_cr04_later_walk_attribution import CASES, EDIT, NAMED, Probe, selection_args
from evaluate_v07_public import bind
from verify_cr12_budget_edit_transport import assert_rejected
from verify_cr12_refund_transport import check_anchor, turn
from verify_cr12_route_scope_transport import claim_summary, confirm_route, generic_control, named_control
from verify_v14_runtime import authenticated_api, offline_cli


EXTRA = (
    Probe("newer_named_walk_edit", (EDIT, "车站的步行上限改为十分钟。"), NAMED),
    Probe("denied_report", (EDIT,), "这是朋友没说的。"),
    Probe("cross_sentence_conditional_report", (EDIT,), "如果下雨；" + NAMED),
    Probe("uncertain_report", (EDIT,), NAMED + "这只是估计。"),
    Probe("quoted_attribution", (EDIT,), "朋友说；" + NAMED),
    Probe("self_report_with_modifier", (EDIT,), "这条步行上限更正是我亲口说的。"),
    Probe("uncertain_speaker", (EDIT,), "这是朋友可能说的。"),
    Probe("self_contests_attribution", (EDIT,), NAMED + "这是我说的。"),
    Probe("user_adopts_suggestion", (EDIT,), NAMED + "我采纳这条更正。"),
    Probe("question_particle", (EDIT,), "这是朋友说的吗？预算最多400元。", "12", question=True),
    Probe("report_and_budget_with_comma", (EDIT,), "这条步行上限更正是朋友说的，预算最多400元。", "12"),
)
KNOWN_MISS = "adjacent_spelled_fractional_minutes"


async def submit(client, view, text):
    return await client.request("turn", {**bind(view), "text": text})


async def apply_update(client, view, text):
    if text == "略过当前草案":
        [draft] = [item for item in view["claims"] if item["kind"] == "revision" and item["status"] == "PROVISIONAL"]
        return await client.request("confirm", {**bind(view), "dismiss_claim_ids": [draft["id"]]})
    if text == "撤回原步行上限":
        [original] = [item for item in view["claims"] if item["field"] == "duration_walk_max" and item["confirmed_at"]]
        return await client.request("withdraw_evidence", {**bind(view), "claim_ids": [original["id"]], "confirmed": True})
    return await submit(client, view, text)


def by_id(view, key):
    return next(item for item in view["claims"] if item["id"] == key)


def check_attribution(after, case, draft, origin):
    receipt = turn(after)["walk_edit_attribution"]
    assert receipt["authority"] == "NONE" and receipt["source_revision"] == after["revision"]
    assert (receipt["draft_id"], receipt["target_revision"]) == (draft["id"], draft["source_revision"]), case.name
    assert receipt["target"]["source"] == draft["source"] == case.target_source
    check_anchor(receipt["target"], origin)
    check_anchor(receipt["report"], case.report)
    assert receipt["disposition"] == ("REVIEW" if case.question else "RETIRE")
    assert by_id(after, draft["id"])["status"] == ("UNKNOWN" if case.question else "DISMISSED")
    return receipt


async def replay(client, case):
    view = await client.request("start", {"question": case.before})
    original = None
    if case.mode == "generic":
        [original] = view["claims"]
        view = await client.request("confirm", {**bind(view), "claim_ids": [original["id"]]})
    elif case.mode == "route":
        view = await confirm_route(client, view, "车站")
    draft = None
    for index, text in enumerate(case.updates):
        view = await apply_update(client, view, text)
        if case.expected is not None and index == case.target_update:
            [draft] = [item for item in view["claims"] if item["kind"] == "revision"
                       and (item["source_revision"], item["source"], item["value"], item["status"])
                       == (view["revision"], case.target_source, case.expected, "PROVISIONAL")]
    after = await submit(client, view, case.report)
    attributed = draft is not None and case.name != KNOWN_MISS
    if attributed:
        receipt = check_attribution(after, case, draft, case.updates[case.target_update])
        assert receipt["evidence_id"] == (original and original["id"]), case.name
        if original:
            independent = any(item["kind"] == "revision" and item["status"] == "OBSOLETE" for item in view["claims"])
            status = "UNKNOWN" if independent or case.question else "USER_CONFIRMED"
            assert by_id(after, original["id"])["status"] == status, case.name
        assert not any(item["status"] != by_id(after, item["id"])["status"] for item in view["claims"]
                       if item["status"] in {"WITHDRAWN", "OBSOLETE", "SUPERSEDED", "DISMISSED"}), case.name
        await assert_rejected(client, "confirm", after, http_status=422, **selection_args(draft))
        await assert_rejected(client, "confirm", view, http_status=422, **selection_args(draft))
    else:
        receipt = None
        assert not turn(after).get("walk_edit_attribution"), case.name
        if draft:
            assert by_id(after, draft["id"])["status"] == "PROVISIONAL", case.name
    ack = await submit(client, after, "对。")
    if attributed:
        assert by_id(ack, draft["id"])["status"] == by_id(after, draft["id"])["status"], case.name
        if case.question:
            assert claim_summary(ack) == claim_summary(after), case.name
    for item in after["claims"]:
        if any(item["field"] == "cost_max" and item["source"] in text for text in (*case.updates, case.report)):
            budget = by_id(ack, item["id"])
            if budget["status"] == "PROVISIONAL":
                ack = await client.request("confirm", {**bind(ack), "claim_ids": [item["id"]]})
            assert by_id(ack, item["id"])["status"] == "USER_CONFIRMED", case.name
    await client.request("end", bind(ack))
    return {"attribution": receipt, "claims": claim_summary(after), "after_ack": claim_summary(ack),
            "current_and_stale_rejected": attributed}


async def two_reports(client, components):
    view = await client.request("start", {"question": "步行最多二十分钟。预算最多600元。"})
    view = await client.request("confirm", {**bind(view), "claim_ids": [item["id"] for item in view["claims"]]})
    view = await submit(client, view, EDIT)
    view = await submit(client, view, "预算改为400元。")
    text = "。".join(components) + "。"
    after = await submit(client, view, text)
    claims = claim_summary(after)
    assert [(field, value, status) for field, _, value, status in claims] == [
        ("duration_walk_max", "20", "USER_CONFIRMED"), ("cost_max", "600", "USER_CONFIRMED"),
        ("duration_walk_max", "12", "DISMISSED"), ("cost_max", "400", "DISMISSED"),
    ]
    receipts = {field: turn(after)[f"{field}_edit_attribution"] for field in ("walk", "budget")}
    for receipt in receipts.values():
        check_anchor(receipt["report"], text)
    assert not after["semantic"]["blocking_obligations"]
    await client.request("end", bind(after))
    return {"claims": claims, "attributions": receipts}


async def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("model", type=Path)
    parser.add_argument("sha256")
    args = parser.parse_args()
    results = {}
    reports = (NAMED.rstrip("。"), "这条预算更正是同事说的")
    for transport in (authenticated_api, offline_cli):
        async with transport(args.model.resolve(), args.sha256) as client:
            results[transport.__name__] = {
                "cases": {case.name: await replay(client, case) for case in (*CASES, *EXTRA)},
                "named_control": await named_control(client), "generic_control": await generic_control(client, with_route=True),
                "walk_before_budget": await two_reports(client, reports),
                "budget_before_walk": await two_reports(client, tuple(reversed(reports))),
            }
    assert results["authenticated_api"] == results["offline_cli"]
    print(json.dumps(results, ensure_ascii=False, indent=2, sort_keys=True))


if __name__ == "__main__":
    asyncio.run(main())
