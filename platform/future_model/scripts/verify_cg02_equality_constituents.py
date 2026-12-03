"""Measure equality predicates and effective time in the local Chinese candidate."""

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


ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ROOT / "data/cg02_equality_predicate_families.tsv"
BASELINE = ROOT / "models/v15_revision_discourse_fusion_zh.json"
BASELINE_SHA256 = "b1859b8fff98e7c21dea3808a7567bc747017623534718c04fe630a997beee68"


def cases():
    return [line.split("\t") for line in FIXTURE.read_text().splitlines() if line and not line.startswith("#")]


def relevant_roles(frames, quantity):
    return [[frame["kind"], frame["reading"], *(frame["parts"].get(role, {}).get("source", "-")
             for role in ("metric", "operator", "time"))]
            for frame in frames if frame.get("parts", {}).get("quantity", {}).get("source") == quantity]


def author_scores(path, digest):
    models = load_candidate(BASELINE, BASELINE_SHA256), load_candidate(path, digest)
    families, details = defaultdict(Counter), []
    for family, kind, reading, quantity, metric, operator, time, text in cases():
        raw = RawTurn(text, "author-equality-constituents", 1, 0, 1)
        prior, current = (_ground(text, candidate.parse(raw)) for candidate in models)
        before, after = (relevant_roles(items, quantity) for items in (prior, current))
        expected = None if kind == "-" else [[kind, reading, metric, operator, time]]
        baseline_ok, current_ok = (True, prior == current) if expected is None else (before == expected, after == expected)
        families[family].update(rows=1, baseline_exact=int(baseline_ok), candidate_exact=int(current_ok))
        details.append({"family": family, "expected": expected, "before": before, "after": after, "text": text})
    return {"fixture_sha256": sha256(FIXTURE.read_bytes()).hexdigest(), "families": families, "rows": details}


async def replay(client):
    receipts = {}
    for family, kind, reading, quantity, metric, operator, time, text in cases():
        if family in receipts:
            continue
        view = await client.request("start", {"question": text})
        [turn] = view["semantic"]["turns"]
        [candidate] = [item for item in turn["alternative_parses"] if item["key"] == "sequence_fusion_zh@0.15.19"]
        frames = candidate["candidates"]
        if kind != "-":
            assert relevant_roles(frames, quantity) == [[kind, reading, metric, operator, time]], family
        else:
            assert all(frame["reading"] != "direct" or frame["kind"] != "measurement" for frame in frames), family
        assert candidate["authority"] == "NONE" and view["analysis"] is None and not view["state"]["confirmed"]
        assert all(item["status"] != "USER_CONFIRMED" for item in view["claims"])
        for frame in frames:
            for anchor in [*frame["parts"].values(), *frame["scopes"]]:
                start, end = (anchor["span"][key] for key in ("start", "end"))
                assert text[start:end] == anchor["source"]
        receipts[family] = {"text": text, "frames": frames, "authority": candidate["authority"]}
        await client.request("end", bind(view))
    return receipts


async def native(path, digest):
    receipts = {}
    for transport in (authenticated_api, offline_cli):
        async with transport(path, digest) as client:
            receipts[transport.__name__] = await replay(client)
    assert receipts["authenticated_api"] == receipts["offline_cli"]
    canonical = json.dumps(receipts, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()
    return {**receipts, "sha256": sha256(canonical).hexdigest()}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("model", type=Path)
    parser.add_argument("sha256")
    parser.add_argument("--fixed", action="store_true")
    parser.add_argument("--native", action="store_true")
    args = parser.parse_args()
    path = args.model.resolve()
    result = author_scores(path, args.sha256)
    if args.fixed:
        result["fixed"] = fixed_scores(path, args.sha256)
    if args.native:
        result["native"] = asyncio.run(native(path, args.sha256))
    print(json.dumps(result, ensure_ascii=False, sort_keys=True, indent=2))
