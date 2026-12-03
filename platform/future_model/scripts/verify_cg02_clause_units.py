"""Verify declared units against exact original amounts and two release transports."""

import argparse
import asyncio
from collections import Counter, defaultdict
from hashlib import sha256
import json
from pathlib import Path

from diagnose_cg02_attribution import fixed_scores
from evaluate_v07_public import bind
from psychohistory.decision_parser_registry import RawTurn, _ground
from psychohistory.decision_structured_language import load_candidate
from verify_v14_runtime import authenticated_api, offline_cli


FIXTURE = Path(__file__).resolve().parents[1] / "data/cg02_declared_unit_families.tsv"


def evaluate(model):
    counts, rows = defaultdict(Counter), []
    for line in FIXTURE.read_text().splitlines():
        if line.startswith("#"):
            continue
        family, value, unit, period, text = line.split("\t")
        frames = _ground(text, model.parse(RawTurn(text, "unit-declaration-check", 1, 0, 1)))
        actual = [item["qualified_quantity"] for item in frames if "qualified_quantity" in item]
        expected = [] if value == "-" else [{"value": value, "unit": unit, "period": None if period == "-" else period}]
        matched = actual == expected
        counts[family].update(rows=1, matched=matched)
        rows.append({"family": family, "text": text, "expected": expected, "actual": actual, "matched": matched})
    return {"fixture_sha256": sha256(FIXTURE.read_bytes()).hexdigest(), "families": counts, "rows": rows}


async def replay(client):
    results = []
    for text, expected in (
        ("网架安装费用每月最多四千，币种为港元。", ("4000", "HKD", "month")),
        ("背景纸的宽度最少三，计量单位为厘米。", ("3", "centimeter", None)),
        ("关于水桐岛的备件预留费用，预计是九千，币种为日元。", ("9000", "JPY", None)),
        ("清理费用上限是负四千，币种为加元。", None),
        ("清理费用上限是四千。币种为人民币。", None),
    ):
        view = await client.request("start", {"question": text})
        [turn] = view["semantic"]["turns"]
        [parser] = [item for item in turn["alternative_parses"] if item["key"] == "sequence_fusion_zh@0.15.14"]
        [frame] = parser["candidates"]
        actual = frame.get("qualified_quantity")
        assert (tuple(actual[key] for key in ("value", "unit", "period")) if actual else None) == expected
        assert parser["authority"] == "NONE" and not view["state"]["confirmed"] and view["analysis"] is None
        assert not any(claim["status"] == "USER_CONFIRMED" for claim in view["claims"])
        for source in frame["parts"].values():
            start, end = (source["span"][key] for key in ("start", "end"))
            assert text[start:end] == source["source"]
        results.append(frame)
        await client.request("end", bind(view))
    return results


async def native(path, digest):
    result = {}
    for transport in (authenticated_api, offline_cli):
        async with transport(path, digest) as client:
            result[transport.__name__] = await replay(client)
    assert result["authenticated_api"] == result["offline_cli"]
    encoded = json.dumps(result, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()
    return {**result, "sha256": sha256(encoded).hexdigest()}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("model", type=Path)
    parser.add_argument("sha256")
    parser.add_argument("--fixed", action="store_true")
    parser.add_argument("--native", action="store_true")
    args = parser.parse_args()
    path = args.model.resolve()
    result = evaluate(load_candidate(path, args.sha256))
    if args.fixed:
        result["fixed"] = fixed_scores(path, args.sha256)
    if args.native:
        result["native"] = asyncio.run(native(path, args.sha256))
    print(json.dumps(result, ensure_ascii=False, sort_keys=True, indent=2))
