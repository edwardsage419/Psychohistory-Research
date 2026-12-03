"""Replay explicit and conflicting clause topics in the release candidate."""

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


FIXTURE = Path(__file__).resolve().parents[1] / "data/cg02_clause_topic_families.tsv"


def evaluate(model):
    counts, rows = defaultdict(Counter), []
    for line in FIXTURE.read_text().splitlines():
        if line.startswith("#"):
            continue
        family, quantity, subject, metric, text = line.split("\t")
        frames = _ground(text, model.parse(RawTurn(text, "clause-topic-check", 1, 0, 1)))
        readings = [item for item in frames if item["parts"]["quantity"]["source"] == quantity]
        got = None
        if len(readings) == 1:
            [frame] = readings
            got = tuple(frame["parts"].get(role, {}).get("source") or "-" for role in ("subject", "metric"))
        expected = None if metric == "-" else (subject, metric)
        matched = (not any("topic" in item["parts"] for item in frames)) if expected is None else got == expected
        counts[family].update(rows=1, matched=matched)
        rows.append({"family": family, "text": text, "expected": expected, "actual": got, "matched": matched})
    return {"fixture_sha256": sha256(FIXTURE.read_bytes()).hexdigest(), "families": counts, "rows": rows}


async def replay(client):
    results = []
    for text, status, target in (
        ("关于蒲蓝航站的备降等待，不确定能否达到十八分钟。", "unknown", "备降等待"),
        ("至于零件盘的回温用时，请改为二十分钟。", "direct", "回温用时"),
        ("关于晴廊站的误差值，工作人员说是三秒。", "reported", None),
    ):
        view = await client.request("start", {"question": text})
        [turn] = view["semantic"]["turns"]
        [parser] = [item for item in turn["alternative_parses"] if item["key"] == "sequence_fusion_zh@0.15.13"]
        [reading] = parser["candidates"]
        assert reading["reading"] == status and ("topic" in reading["parts"]) == (target is not None)
        if target:
            assert reading["parts"]["metric"]["source"] == target
        assert parser["authority"] == "NONE" and view["analysis"] is None and not view["state"]["confirmed"]
        assert not any(claim["status"] == "USER_CONFIRMED" for claim in view["claims"])
        for anchor in (*reading["parts"].values(), *reading["scopes"]):
            start, end = (anchor["span"][key] for key in ("start", "end"))
            assert text[start:end] == anchor["source"]
        results.append(reading)
        await client.request("end", bind(view))
    return results


async def native(path, digest):
    results = {}
    for transport in (authenticated_api, offline_cli):
        async with transport(path, digest) as client:
            results[transport.__name__] = await replay(client)
    assert results["authenticated_api"] == results["offline_cli"]
    encoded = json.dumps(results, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()
    return {**results, "sha256": sha256(encoded).hexdigest()}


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
