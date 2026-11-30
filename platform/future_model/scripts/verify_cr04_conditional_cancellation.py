"""Reproduce the fixed S03 read-only link through authenticated API and offline CLI."""

import argparse
import asyncio
import json
from pathlib import Path

from evaluate_v07_public import CORPORA, bind, load_corpus
from verify_v14_runtime import authenticated_api, offline_cli


def public_turns():
    [case] = [row for source in CORPORA for row in load_corpus(*source) if row["id"] == "S03"]
    return tuple(turn["text"] for turn in case["turns"])


async def replay(client, original, change):
    started = await client.request("start", {"question": original})
    reviewed = await client.request("turn", {**bind(started), "text": change})
    link = reviewed["semantic"]["turns"][-1]["conditional_cancellation_review"]
    assert link["authority"] == "NONE" and link["source_revision"] == reviewed["revision"]
    assert (link["predicate"]["status"], link["predicate"]["calendar_date"]) == ("UNKNOWN", None)
    assert link["prior"]["revision"] == started["revision"] and link["prior"]["anchor"]["source"] == "周五参加答疑"
    assert reviewed["semantic"]["turns"][0] == started["semantic"]["turns"][0]
    assert reviewed["analysis"] is None and reviewed["claims"] == started["claims"] and reviewed["options"] == started["options"]
    later = await client.request("turn", {**bind(reviewed), "text": "对。"})
    assert "conditional_cancellation_review" not in later["semantic"]["turns"][-1] and later["analysis"] is None
    assert later["claims"] == started["claims"] and later["options"] == started["options"]
    await client.request("end", bind(later))

    started = await client.request("start", {"question": "周五参加统计答疑，或周五去数学答疑。"})
    withheld = await client.request("turn", {**bind(started), "text": change})
    assert "conditional_cancellation_review" not in withheld["semantic"]["turns"][-1]
    await client.request("end", bind(withheld))
    return {"public_link": link, "ambiguous_antecedent_withheld": True, "acknowledgment_has_no_action_effect": True}


async def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("model", type=Path)
    parser.add_argument("sha256")
    args = parser.parse_args()
    original, change = public_turns()
    results = {}
    for transport in (authenticated_api, offline_cli):
        async with transport(args.model.resolve(), args.sha256) as client:
            results[transport.__name__] = await replay(client, original, change)
    assert results["authenticated_api"] == results["offline_cli"]
    print(json.dumps(results, ensure_ascii=False, sort_keys=True, indent=2))


if __name__ == "__main__":
    asyncio.run(main())
