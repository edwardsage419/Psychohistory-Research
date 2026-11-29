"""Replay source-grounded refund receipts through authenticated API and offline CLI."""
import argparse
import asyncio
from datetime import UTC, datetime
from hashlib import sha256
import json
from pathlib import Path

from diagnose_cr04_refund_reversal import BEFORE, CASES, Probe, public_case
from evaluate_v07_public import bind
from verify_cr12_budget_edit_transport import assert_rejected
from verify_v14_runtime import authenticated_api, offline_cli
from psychohistory.decision_semantics import source_anchor


CONDITIONS = (
    Probe("condition_over_newline", BEFORE, "如果交回教材\n甲课停课可退款500元，之前说不能退款不对。"),
    Probe("condition_suffix", BEFORE, "甲课停课可退款500元，前提是交回教材，之前说不能退款不对。"),
    Probe("condition_suffix_sentence", BEFORE, "甲课停课可退款500元。前提是交回教材。之前说不能退款不对。"),
)
QUOTED_ASCII = Probe("ascii_single_quoted_example", BEFORE, "'示例。甲课停课可退款500元。之前说不能退款不对。'")


def turn(view):
    return view["semantic"]["turns"][-1]


def check_anchor(anchor, text):
    span = anchor["span"]
    assert text[span["start"]:span["end"]] == anchor["source"], anchor
    assert source_anchor(anchor["source"], span["start"], sha256(text.encode()).hexdigest()) == anchor


async def replay(client, probe):
    before = await client.request("start", {"question": probe.before})
    after = await client.request("turn", {**bind(before), "text": probe.after})
    candidates = turn(after).get("refund_candidates", [])
    for candidate in candidates:
        check_anchor(candidate["anchor"], probe.after)
        if candidate["guard"]:
            check_anchor(candidate["guard"], probe.after)
        assert candidate["authority"] == "NONE", probe.name
    refund = turn(after).get("refund_revision")
    assert (refund["outcome"] if refund else None) == probe.expected, probe.name
    if probe in CONDITIONS:
        [candidate] = candidates
        assert candidate["modality"] == "CONDITIONAL" and candidate["guard"], probe.name
    if probe == QUOTED_ASCII:
        assert not candidates
    if refund:
        assert refund["prior_revision"] == before["revision"] and refund["source_revision"] == after["revision"]
        assert refund["authority"] == "NONE", probe.name
        check_anchor(refund["prior"]["anchor"], probe.before)
        check_anchor(refund["current"]["anchor"], probe.after)
        check_anchor(refund["revision_notice"], probe.after)
        texts = {before["revision"]: probe.before, after["revision"]: probe.after}
        for key in ("prior_subject_reference", "current_subject_reference"):
            if reference := refund[key]:
                check_anchor(reference["anchor"], texts[reference["revision"]])
        readonly = sha256(refund["current"]["anchor"]["id"].encode()).hexdigest()[:32]
        await assert_rejected(client, "confirm", after, http_status=422, claim_ids=[readonly])
    acknowledged = await client.request("turn", {**bind(after), "text": "对。"})
    assert all("refund" not in claim["field"] for view in (before, after, acknowledged) for claim in view["claims"])
    assert "refund_revision" not in turn(acknowledged)
    await client.request("end", bind(acknowledged))
    return {"prior_candidates": turn(before).get("refund_candidates", []), "candidates": candidates,
            "revision": refund, "descriptive_selection_rejected": bool(refund)}


async def cash_replay(client, probe):
    day = datetime.now(UTC).date().isoformat()
    paid = {"id": "paid", "kind": "actual_expense", "amount": "2000", "date": day, "source": "合成课程付款"}
    refund = {"id": "refund", "kind": "actual_refund", "amount": "500", "date": day,
              "source": "合成到账凭证", "refund_of": "paid"}
    view = await client.request("start", {"question": probe.before})
    view = await client.request("update_resources", {
        **bind(view), "confirmed": True,
        "resources": {"as_of": day, "cash": {"currency": "CNY", "opening_balance": "3000",
                      "opening_date": day, "covered_through": day, "events": [paid]}},
    })
    initial = view["resources"]["result"]["cash"]
    view = await client.request("turn", {**bind(view), "text": probe.after})
    assert view["resources"]["result"]["cash"] == initial
    view = await client.request("turn", {**bind(view), "text": "这笔500元退款已到账。"})
    [arrival] = turn(view)["refund_candidates"]
    assert arrival["kind"] == "ARRIVAL_REPORT" and arrival["authority"] == "NONE"
    assert view["resources"]["result"]["cash"] == initial
    await assert_rejected(client, "record_cash_event", view, http_status=403, event=refund, confirmed=False)
    await assert_rejected(client, "record_cash_event", view, http_status=422,
                          event={**refund, "refund_of": "wrong"}, confirmed=True)
    view = await client.request("record_cash_event", {**bind(view), "event": refund, "confirmed": True})
    applied = view["resources"]["result"]["cash"]
    assert initial["balance"] == "1000.00" and applied["balance"] == "1500.00"
    assert applied["applied_event_ids"] == ["paid", "refund"]
    await client.request("end", bind(view))
    return {"unchanged_cash": initial, "arrival_report": arrival, "explicit_linked_refund": applied,
            "no_consent_rejected": True, "wrong_payment_rejected": True}


async def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("model", type=Path)
    parser.add_argument("sha256")
    args = parser.parse_args()
    public = public_case()
    receipts = {}
    for transport in (authenticated_api, offline_cli):
        async with transport(args.model.resolve(), args.sha256) as client:
            receipts[transport.__name__] = {
                "cases": {probe.name: await replay(client, probe)
                          for probe in (public, *CASES, *CONDITIONS, QUOTED_ASCII)},
                "cash_control": await cash_replay(client, public),
            }
    assert receipts["authenticated_api"] == receipts["offline_cli"]
    print(json.dumps(receipts, ensure_ascii=False, sort_keys=True, indent=2))


if __name__ == "__main__":
    asyncio.run(main())
