"""Replay the exact S01 option replacement through authenticated API and the offline CLI."""

import argparse
import asyncio
import json
from pathlib import Path

from diagnose_cr04_option_replacement import MEASUREMENTS, NEW, OLD
from evaluate_v07_public import CORPORA, bind, load_corpus
from verify_cr12_budget_edit_transport import assert_rejected
from verify_v14_runtime import authenticated_api, offline_cli


OP = "confirm_option_replacement"


def screening(view):
    return {item["label"]: item["status"] for item in view["analysis"]["feasibility"]}


async def replay(client, before_text, change):
    initial = await client.request("start", {"question": before_text})
    measured = await client.request("turn", {**bind(initial), "text": MEASUREMENTS})
    before = await client.request("confirm", {**bind(measured), "accept_context": True,
        "claim_ids": [claim["id"] for claim in measured["claims"] if claim["status"] == "PROVISIONAL"],
        "option_ids": [item["id"] for item in measured["options"]]})
    baseline = screening(before)
    assert baseline == {"留在维修部": "ACCEPT", OLD: "REJECT"}

    attributed = await client.request("turn", {**bind(before), "text": f"主管说：{change}"})
    assert "option_replacement_review" not in attributed["semantic"]["turns"][-1]
    pending = await client.request("turn", {**bind(attributed), "text": change})
    candidate = pending["semantic"]["turns"][-1]["option_replacement_review"]
    selected = {"candidate_id": candidate["new"]["id"], "prior_option_id": candidate["prior_id"],
                "source_revision": candidate["source_revision"]}
    assert candidate["old"]["source"] == OLD and candidate["new"]["source"] == NEW
    await assert_rejected(client, OP, pending, http_status=403, **selected)
    await assert_rejected(client, OP, before, http_status=422, **selected, confirmed=True)
    await assert_rejected(client, OP, pending, http_status=422, **{**selected, "candidate_id": "0" * 24}, confirmed=True)
    after = await client.request(OP, {**bind(pending), **selected, "confirmed": True})
    assert after["analysis"] is None and not after["selected_option_id"]
    accepted = await client.request("confirm", {**bind(after), "accept_context": True})
    changed = screening(accepted)
    assert changed == {"留在维修部": "ACCEPT", NEW: "UNRESOLVED"}
    old_claim = next(item for item in before["claims"] if item["subject"] == OLD)
    latest = await client.request("turn", {**bind(accepted), "text": "转去调度部每周到岗三天。"})
    assert [item["label"] for item in latest["options"]] == ["留在维修部", NEW]
    assert latest["semantic"]["turns"][-1]["inherited_pair"] is None
    old = next(item for item in latest["claims"] if item["id"] == old_claim["id"])
    assert old["status"] == "OBSOLETE" and old["value"] == old_claim["value"]
    await client.request("end", bind(latest))
    return {"before": baseline, "after": changed, "retired_evidence": old["status"],
            "attributed_preview": False, "stale_or_invalid_refused": 3, "old_reference_pair": None}


async def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("model", type=Path)
    parser.add_argument("sha256")
    args = parser.parse_args()
    [case] = [row for source in CORPORA for row in load_corpus(*source) if row["id"] == "S01"]
    first, change = [row["text"] for row in case["turns"]]
    results = {}
    for transport in (authenticated_api, offline_cli):
        async with transport(args.model.resolve(), args.sha256) as client:
            results[transport.__name__] = await replay(client, first, change)
    assert results["authenticated_api"] == results["offline_cli"]
    print(json.dumps(results, ensure_ascii=False, sort_keys=True, indent=2))


if __name__ == "__main__":
    asyncio.run(main())
