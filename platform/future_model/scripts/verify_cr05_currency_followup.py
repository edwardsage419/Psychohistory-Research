"""Verify read-only currency clarification and the existing complete restatement."""

import argparse
import asyncio
import json
from pathlib import Path

from diagnose_cr05_currency_followup import CLARIFICATION
from evaluate_v07_public import CORPORA, bind, load_corpus
from verify_v14_runtime import authenticated_api, offline_cli


KEY = "joint_currency_review"
RESTATED = "房租加停车每月最多四千元。"


def public_original():
    [episode] = [row for source in CORPORA for row in load_corpus(*source) if row["id"] == "L01"]
    return episode["turns"][0]["text"]


async def replay(client):
    initial = await client.request("start", {"question": public_original()})
    review = await client.request("turn", {**bind(initial), "text": CLARIFICATION})
    receipt = review["semantic"]["turns"][-1][KEY]
    assert receipt["prior"]["value"] == "4000" and receipt["unit"] == "CNY/month" and receipt["authority"] == "NONE"
    assert receipt["prior"]["revision"] == initial["revision"] and receipt["source_revision"] == review["revision"]
    assert review["analysis"] is None and review["claims"] == initial["claims"]
    assert review["semantic"]["blocking_obligations"] == initial["semantic"]["blocking_obligations"]
    acknowledged = await client.request("turn", {**bind(review), "text": "对。"})
    assert acknowledged["claims"] == initial["claims"] and acknowledged["analysis"] is None
    full = await client.request("turn", {**bind(acknowledged), "text": RESTATED})
    [claim] = [item for item in full["claims"] if item["field"] == "rent_parking_max"]
    confirmed = await client.request("confirm", {**bind(full), "claim_ids": [claim["id"]]})
    assert not confirmed["semantic"]["blocking_obligations"]
    assert [(item["value"], item["unit"], item["status"]) for item in confirmed["claims"]] == [
        ("4000", "yuan/month", "USER_CONFIRMED"),
    ]
    await client.request("end", bind(confirmed))
    return {"review": receipt, "brief_acknowledgment_has_no_effect": True,
            "complete_restatement_preserves_existing_confirmation": True}


async def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("model", type=Path)
    parser.add_argument("sha256")
    args = parser.parse_args()
    output = {}
    for transport in (authenticated_api, offline_cli):
        async with transport(args.model.resolve(), args.sha256) as client:
            output[transport.__name__] = await replay(client)
    assert output["authenticated_api"] == output["offline_cli"]
    print(json.dumps(output, ensure_ascii=False, sort_keys=True, indent=2))


if __name__ == "__main__":
    asyncio.run(main())
