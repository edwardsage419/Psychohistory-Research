"""Verify descriptive windows from fixed L02 and L15 through the two native hosts."""

import argparse
import asyncio
import json
from pathlib import Path

from evaluate_v07_public import CORPORA, bind, load_corpus
from verify_v14_runtime import authenticated_api, offline_cli


KEY = "counted_window_candidates"
HOURS_COMPARISON = "我想在「A」和「B」之间选一个。A每周工作8小时。B每周工作12小时。"


def episodes():
    return {row["id"]: [item["text"] for item in row["turns"]]
            for source in CORPORA for row in load_corpus(*source) if row["id"] in {"L02", "L15"}}


async def replay(client, cases):
    study = await client.request("start", {"question": cases["L15"][0]})
    [finite] = study["semantic"]["turns"][-1][KEY]
    assert (finite["period"], finite["unit"], finite["value"], finite["reading"]) == ("4weeks", "hour", "10", "UNANCHORED_WINDOW")
    assert finite["calendar_anchor"] is None and finite["authority"] == "NONE" and study["analysis"] is None
    explicit = await client.request("turn", {**bind(study), "text": "未来四周最多十小时。"})
    assert KEY not in explicit["semantic"]["turns"][-1]
    assert any(item.get("period_scope", {}).get("kind") == "RELATIVE_WINDOW"
               for item in explicit["semantic"]["turns"][-1]["candidates"])
    await client.request("end", bind(explicit))

    original = await client.request("start", {"question": cases["L02"][0]})
    revised = await client.request("turn", {**bind(original), "text": cases["L02"][1]})
    [rejected] = revised["semantic"]["turns"][-1][KEY]
    assert (rejected["subject"], rejected["period"], rejected["reading"]) == ("A", "year", "REJECTED_BOUND")
    assert rejected["authority"] == "NONE" and revised["analysis"] is None
    assert revised["claims"] == original["claims"]
    await client.request("end", bind(revised))

    comparison = {}
    for label, source in (("finite", "四周内最多十小时。"), ("rejected", "四周内最多十小时也不行。"),
                          ("weekly", "每周最多十小时。")):
        started = await client.request("start", {"question": HOURS_COMPARISON})
        row = await client.request("turn", {**bind(started), "text": source})
        result = await client.request("confirm", {**bind(row), "accept_context": True,
            "claim_ids": [item["id"] for item in row["claims"]], "option_ids": [item["id"] for item in row["options"]]})
        if label == "weekly":
            comparison[label] = {item["label"]: item["status"] for item in result["analysis"]["feasibility"]}
            assert comparison[label] == {"A": "ACCEPT", "B": "REJECT"}
        else:
            assert result["analysis"] is None
            assert not any(item["field"] in {"hours_min", "hours_max"} for item in result["claims"])
            [obligation] = result["semantic"]["blocking_obligations"]
            assert obligation["source"] == source.rstrip("。")
            comparison[label] = obligation["reason"]
        await client.request("end", bind(result))
    return {"unanchored_window": finite, "rejected_bound": rejected, "explicit_native_scope_retained": True,
            "weekly_math_controls": comparison}


async def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("model", type=Path)
    parser.add_argument("sha256")
    args = parser.parse_args()
    cases = episodes()
    receipts = {}
    for transport in (authenticated_api, offline_cli):
        async with transport(args.model.resolve(), args.sha256) as client:
            receipts[transport.__name__] = await replay(client, cases)
    assert receipts["authenticated_api"] == receipts["offline_cli"]
    print(json.dumps(receipts, ensure_ascii=False, sort_keys=True, indent=2))


if __name__ == "__main__":
    asyncio.run(main())
