"""Verify exact half measures and open volume records through both native entries."""

import argparse
import asyncio
from hashlib import sha256
import json
from pathlib import Path

from diagnose_cg02_number_tails import verify_screening
from evaluate_v07_public import bind
from verify_v14_runtime import authenticated_api, offline_cli


async def replay(client):
    results = {}
    for field, metric, unit, half, larger, numbers in (
        ("transport_distance_max", "运输距离", "meter", "三米半", "3.6米", ("3.5", "3.6")),
        ("parcel_mass_max", "包裹重量", "gram", "二公斤半", "2600克", ("2500", "2600")),
    ):
        text = ("我想在「方案甲」和「方案乙」之间选一个。"
                f"方案甲：{metric}{half}。方案乙：{metric}{larger}。{metric}不能超过{half}。")
        view = await client.request("start", {"question": text})
        [bound] = [item for item in view["claims"] if item["field"] == field]
        assert bound["status"] == "PROVISIONAL" and view["analysis"] is None
        [entry] = [item for item in view["semantic"]["turns"][-1]["alternative_parses"]
                   if item["key"] == "sequence_fusion_zh@0.15.6"]
        [candidate] = [item for item in entry["candidates"] if item["kind"] == "upper_inclusive"]
        assert entry["authority"] == "NONE" and candidate["parts"]["quantity"]["source"] == half
        view = await client.request("confirm", {**bind(view), "accept_context": True,
            "option_ids": [item["id"] for item in view["options"]], "claim_ids": [item["id"] for item in view["claims"]]})
        results[field] = verify_screening(view, field, unit, numbers, numbers[0])
        await client.request("end", bind(view))

    view = await client.request("start", {"question": "记录「储液罐」的「容量」为一升五百毫升。"})
    [original] = [item for item in view["claims"] if item["field"] == "open_quantity:容量"]
    assert original["unit"] == "liter" and original["value"] == "1.5" and original["status"] == "PROVISIONAL"
    view = await client.request("confirm", {**bind(view), "claim_ids": [original["id"]]})
    view = await client.request("turn", {**bind(view), "text": "把「储液罐」的「容量」改为二升半。"})
    [replacement] = [item for item in view["claims"] if item["kind"] == "revision"]
    assert replacement["unit"] == "liter" and replacement["value"] == "2.5"
    assert replacement["prior_ids"] == [original["id"]]
    view = await client.request("confirm", {**bind(view), "corrections": [
        {"claim_id": replacement["id"], "supersedes": original["id"]}]})
    assert next(item for item in view["claims"] if item["id"] == original["id"])["status"] == "SUPERSEDED"
    assert next(item for item in view["claims"] if item["id"] == replacement["id"])["status"] == "USER_CONFIRMED"
    await client.request("end", bind(view))
    results["volume"] = {"original": original["value"], "replacement": replacement["value"], "unit": "liter"}
    return results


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
    body = json.dumps(results, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    print(json.dumps({"sha256": sha256(body.encode()).hexdigest(), **results}, ensure_ascii=False, sort_keys=True, indent=2))


if __name__ == "__main__":
    asyncio.run(main())
