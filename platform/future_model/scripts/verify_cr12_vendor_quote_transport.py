"""Replay source-bound vendor quotes through the authenticated API and offline CLI."""

import argparse
import asyncio
from hashlib import sha256
import json
from pathlib import Path

from diagnose_cr04_vendor_quotes import CASES, PRIOR, REPORT, latest, observe, public_s12, snapshot
from evaluate_v07_public import bind
from verify_cr12_budget_edit_transport import assert_rejected
from verify_cr12_refund_transport import check_anchor
from verify_v14_runtime import authenticated_api, offline_cli


async def say(client, view, text):
    return await client.request("turn", {**bind(view), "text": text})


async def select(client, view, ids):
    return await client.request("confirm", {**bind(view), "claim_ids": ids})


def verify_anchors(quote, raw_text, previous):
    amount = quote["amount"]
    for anchor in (quote["anchor"], quote["actor"], quote["cue"], quote["guard"], quote["document_status"],
                   amount["number"], *amount["currency_anchors"]):
        if anchor:
            check_anchor(anchor, raw_text)
    if target := quote["target"]:
        check_anchor(target["anchor"], raw_text if target["origin"] == "EXPLICIT" else previous)


async def replay(client, case):
    before = await client.request("start", {"question": case.prior})
    if case.intervening:
        before = await say(client, before, case.intervening)
    previous = case.intervening or case.prior
    after = await say(client, before, case.report)
    outcome = observe(case, previous, before, after)
    if quote := outcome["quote"]:
        verify_anchors(quote, case.report, previous)
        selection_id = sha256(quote["anchor"]["id"].encode()).hexdigest()[:32]
        await assert_rejected(client, "confirm", after, http_status=422, claim_ids=[selection_id])
    ack = await say(client, after, "对。")
    outcome["after_short_ack"] = snapshot(ack)
    if outcome["quote"]:
        assert all(item[0] == "cost_max" for item in outcome["after_short_ack"]), case.name
        await assert_rejected(client, "confirm", after, http_status=422, claim_ids=[selection_id])
    await client.request("end", bind(ack))
    return outcome


async def two_suppliers(client):
    text = "维修店A说修旧相机要700元，维修店B说修旧相机要800元，但还没有书面报价。"
    start = await client.request("start", {"question": PRIOR})
    after = await say(client, start, text)
    quotes = latest(after)["vendor_quote_candidates"]
    assert [(q["actor"]["source"], q["amount"]["value"], q["evidence"]) for q in quotes] == [
        ("维修店A", "700", "UNSPECIFIED"), ("维修店B", "800", "NO_WRITTEN_QUOTE_REPORTED"),
    ]
    for quote in quotes:
        verify_anchors(quote, text, PRIOR)
    assert after["claims"] == []
    await client.request("end", bind(after))
    return quotes


async def question_with_budget(client):
    start = await client.request("start", {"question": "修旧相机。预算最多六百元。"})
    [budget] = start["claims"]
    after = await say(client, start, "维修店说要七百元吗？")
    assert after["summary"]["focus"] is None
    ack = await say(client, after, "对。")
    assert snapshot(ack) == [["cost_max", "", "600", "yuan", "PROVISIONAL"]]
    confirmed = await select(client, ack, [budget["id"]])
    assert snapshot(confirmed) == [["cost_max", "", "600", "yuan", "USER_CONFIRMED"]]
    await client.request("end", bind(confirmed))
    return {"after_ack": snapshot(ack), "after_confirmation": snapshot(confirmed)}


async def affirmed_measurements(client):
    start = await client.request("start", {"question": "甲：费用为五百元。乙：费用为六百元。修甲相机。"})
    before = await select(client, start, [item["id"] for item in start["claims"]])
    after = await say(client, before, "维修店说修甲相机要七百元。")
    assert snapshot(after) == snapshot(before) and len(latest(after)["vendor_quote_candidates"]) == 1
    own = await say(client, after, "甲：费用为七百元。")
    [draft] = [item for item in own["claims"] if item["value"] == "700"]
    assert not latest(own).get("vendor_quote_candidates") and draft["status"] == "PROVISIONAL"
    confirmed = await select(client, own, [draft["id"]])
    assert any(item["id"] == draft["id"] and item["confirmed_at"] for item in confirmed["claims"])
    await client.request("end", bind(confirmed))
    return {"after_report": snapshot(after), "after_user_confirmation": snapshot(confirmed)}


async def independent_budget(client):
    start = await client.request("start", {"question": PRIOR})
    after = await say(client, start, REPORT + "预算最多八百元。")
    [budget] = after["claims"]
    assert snapshot(after) == [["cost_max", "", "800", "yuan", "PROVISIONAL"]]
    assert len(latest(after)["vendor_quote_candidates"]) == 1
    confirmed = await select(client, after, [budget["id"]])
    assert snapshot(confirmed) == [["cost_max", "", "800", "yuan", "USER_CONFIRMED"]]
    await client.request("end", bind(confirmed))
    return snapshot(confirmed)


async def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("model", type=Path)
    parser.add_argument("sha256")
    args = parser.parse_args()
    public_s12(Path(__file__).resolve().parents[1] / "reports/v07/PUBLIC_DEVELOPMENT.json")
    results = {}
    for transport in (authenticated_api, offline_cli):
        async with transport(args.model.resolve(), args.sha256) as client:
            results[transport.__name__] = {
                "cases": [await replay(client, case) for case in CASES],
                "two_suppliers": await two_suppliers(client), "question_with_budget": await question_with_budget(client),
                "affirmed_measurements": await affirmed_measurements(client), "independent_budget": await independent_budget(client),
            }
    assert results["authenticated_api"] == results["offline_cli"]
    print(json.dumps(results, ensure_ascii=False, indent=2, sort_keys=True))


if __name__ == "__main__":
    asyncio.run(main())
