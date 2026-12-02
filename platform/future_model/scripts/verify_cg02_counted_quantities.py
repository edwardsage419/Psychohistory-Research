"""Verify window scope across the semantic views and native math gates."""

import argparse
import asyncio
import hashlib
import json
from pathlib import Path

from evaluate_v07_public import bind
from verify_cr04_counted_windows import KEY, episodes, replay as verify_existing_gates
from verify_v14_runtime import authenticated_api, offline_cli


CASES = (
    ("三天内最多四次。", "3days", "count", "4", "UNANCHORED_WINDOW"),
    ("六个星期至少两小时。", "6weeks", "minute", "120", "UNANCHORED_WINDOW"),
    ("两个月内最多三次也不合适。", "2months", "count", "3", "REJECTED_BOUND"),
)


async def replay(client):
    results = {}
    for text, period, unit, amount, reading in CASES:
        view = await client.request("start", {"question": text})
        turn = view["semantic"]["turns"][-1]
        [window] = turn[KEY]
        [frame] = [frame for frame in turn["frames"] if frame["id"] == window["anchor"]["id"]]
        [lexical] = [item for item in turn["candidates"] if item["span"] == window["value_anchor"]["span"]]
        expression = frame["quantity_expression"]
        assert lexical["period_scope"] == expression["period_scope"]
        assert (expression["period"], expression["unit"], expression["lower"]) == (period, unit, amount)
        basis = expression["period_scope"]
        assert basis["reading"] == reading and basis["calendar_anchor"] is None and basis["authority"] == "NONE"
        assert basis["anchor"] == window["period_anchor"]
        for anchor in (expression["anchor"], basis["anchor"]):
            assert text[anchor["span"]["start"]:anchor["span"]["end"]] == anchor["source"]
        assert view["analysis"] is None and not any(row["status"] == "USER_CONFIRMED" for row in view["claims"])
        await client.request("end", bind(view))
        results[text] = expression
    return {"window_expressions": results, "existing_gates": await verify_existing_gates(client, episodes())}


async def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("model", type=Path)
    parser.add_argument("sha256")
    args = parser.parse_args()
    results = {}
    for transport in (authenticated_api, offline_cli):
        async with transport(args.model.resolve(), args.sha256) as client:
            results[transport.__name__] = await replay(client)
    assert results["authenticated_api"] == results["offline_cli"]
    canonical = json.dumps(results, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    print(json.dumps({"sha256": hashlib.sha256(canonical.encode()).hexdigest(), **results},
                     ensure_ascii=False, sort_keys=True, indent=2))


if __name__ == "__main__":
    asyncio.run(main())
