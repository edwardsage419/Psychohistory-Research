"""Verify cross-turn quantity/period and explicitly named unit source anchors on both entries."""

import argparse
import asyncio
from hashlib import sha256
import json
from pathlib import Path

from evaluate_v07_public import bind
from verify_cg02_dated_eligibility import source_roles
from verify_v14_runtime import authenticated_api, offline_cli


CASES = (
    ("membership_cost", "海棠社的会员费用每年最多九百。", "海棠社的会员费用的币种为港元。", ("900", "HKD", "year")),
    ("warehouse_cost", "新库房的运输费用不得超过1250。", "新库房的运输费用的币种是美元。", ("1250", "USD", None)),
    ("parcel_mass", "配送组的包裹重量上限30。", "配送组的包裹重量的单位为公斤。", ("30", "kilogram", None)),
    ("travel_distance", "江北站的运输距离至多85。", "江北站的运输距离计量单位是公里。", ("85", "kilometer", None)),
    ("activity_duration", "彩排场的单次时长最多四十五。", "彩排场的单次时长的计量单位为分钟。", ("45", "minute", "event")),
    ("wrong_dimension", "江北站的运输距离至多85。", "江北站的运输距离计量单位是小时。", None),
    ("unnamed_target", "海棠社的会员费用每年最多九百。", "币种为港元。", None),
    ("quoted_amount", "海棠社的会员费用每年最多“900.2”。", "海棠社的会员费用的币种为港元。", None),
    ("contending_scopes", "海棠社的会员费用每年最多九百，试课费用最多三百。", "海棠社的会员费用的币种为港元。", None),
    ("intervention", "海棠社的会员费用每年最多九百。", "海棠社的会员费用的币种为港元。", None),
)


async def replay(client):
    results = {}
    for label, original, declaration, expected in CASES:
        parent = await client.request("start", {"question": original})
        view = parent
        if label == "intervention":
            view = await client.request("turn", {**bind(view), "text": "这个费用上限先撤回。"})
        view = await client.request("turn", {**bind(view), "text": declaration})
        review = view["semantic"]["turns"][-1].get("named_unit_review")
        if expected is None:
            assert review is None, label
            results[label] = None
        else:
            assert (review["value"], review["unit"], review["period"]) == expected, label
            assert review["status"] == "REVIEW_REQUIRED" and review["authority"] == "NONE"
            sources = source_roles({side: review[side] for side in ("original", "declaration")},
                                   [(original, parent["revision"]), (declaration, view["revision"])])
            assert sources["original"]["target"]["source"] == sources["declaration"]["target"]["source"]
            assert view["analysis"] is None and not any(row["status"] == "USER_CONFIRMED" for row in view["claims"])
            results[label] = review
        await client.request("end", bind(view))
    for label, text, expected in (
        ("complete_decimal", "南区仓储费用最多0.25，币种为加元。", ("0.25", "CAD", None)),
        ("clipped_decimal", "南区仓储费用最多.25，币种为加元。", None),
        ("adjunct_in_amount", "南区仓储费用最多不含税五百，币种为加元。", None),
    ):
        view = await client.request("start", {"question": text})
        [turn] = view["semantic"]["turns"]
        [parser] = [entry for entry in turn["alternative_parses"] if entry["key"] == "sequence_fusion_zh@0.15.16"]
        units = [frame["qualified_quantity"] for frame in parser["candidates"] if "qualified_quantity" in frame]
        assert parser["authority"] == "NONE" and view["analysis"] is None
        if expected is None:
            assert not units, label
        else:
            assert units == [dict(zip(("value", "unit", "period"), expected, strict=True))], label
        results[label] = units
        await client.request("end", bind(view))
    return results


async def native(path, model_digest):
    values = {}
    for transport in (authenticated_api, offline_cli):
        async with transport(path, model_digest) as client:
            values[transport.__name__] = await replay(client)
    assert values["authenticated_api"] == values["offline_cli"]
    encoded = json.dumps(values, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()
    return {**values, "sha256": sha256(encoded).hexdigest()}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("model", type=Path)
    parser.add_argument("sha256")
    args = parser.parse_args()
    print(json.dumps(asyncio.run(native(args.model.resolve(), args.sha256)), ensure_ascii=False, sort_keys=True, indent=2))
