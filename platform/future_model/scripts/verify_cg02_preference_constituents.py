"""Compare source-bound preferences on author families and native conversations."""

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
FIXTURE = ROOT / "data/cg02_preference_constituent_families.tsv"
BASELINE = ROOT / "models/v15_equality_constituents_fusion_zh.json"
BASELINE_SHA256 = "c42f83dd939d046a9ef8d726ddc1b8feaeb822ba954bb10d7ce30be6bf175672"


def cases():
    return [line.split("\t") for line in FIXTURE.read_text().splitlines() if line and not line.startswith("#")]


def roles_at_quantity(frames, quantity):
    return [[frame["kind"], frame["reading"], *(frame["parts"].get(role, {}).get("source", "-")
            for role in ("metric", "operator", "modal", "guard"))]
            for frame in frames if frame.get("parts", {}).get("quantity", {}).get("source") == quantity]


def author_scores(path, digest):
    models = load_candidate(BASELINE, BASELINE_SHA256), load_candidate(path, digest)
    families, details = defaultdict(Counter), []
    for family, reading, quantity, metric, operator, modal, guard, text in cases():
        turn = RawTurn(text, "author-preference-constituents", 1, 0, 1)
        prior, current = (_ground(text, candidate.parse(turn)) for candidate in models)
        before, after = (roles_at_quantity(items, quantity) for items in (prior, current))
        expected = None if reading == "-" else [["preference", reading, metric, operator, modal, guard]]
        baseline_ok, current_ok = (True, prior == current) if expected is None else (before == expected, after == expected)
        families[family].update(rows=1, baseline_exact=int(baseline_ok), candidate_exact=int(current_ok))
        details.append({"family": family, "expected": expected, "before": before, "after": after, "text": text})
    return {"fixture_sha256": sha256(FIXTURE.read_bytes()).hexdigest(), "families": families, "rows": details}


async def replay(client, baseline):
    receipts = {}
    for family, reading, quantity, metric, operator, modal, guard, text in cases():
        key = (family, reading)
        if key in receipts:
            continue
        view = await client.request("start", {"question": text})
        [turn] = view["semantic"]["turns"]
        [candidate] = [item for item in turn["alternative_parses"] if item["key"] == "sequence_fusion_zh@0.15.20"]
        frames = candidate["candidates"]
        if reading == "-":
            assert frames == _ground(text, baseline.parse(RawTurn(text, "native-preference-control", 1, 0, 1))), family
        else:
            assert roles_at_quantity(frames, quantity) == [["preference", reading, metric, operator, modal, guard]], family
        assert candidate["authority"] == "NONE" and view["analysis"] is None and not view["state"]["confirmed"]
        assert all(item["status"] != "USER_CONFIRMED" for item in view["claims"])
        for frame in frames:
            for anchor in [*frame["parts"].values(), *frame["scopes"]]:
                start, end = (anchor["span"][field] for field in ("start", "end"))
                assert text[start:end] == anchor["source"]
        receipts[key] = {"family": family, "text": text, "frames": frames, "authority": candidate["authority"]}
        await client.request("end", bind(view))
    return list(receipts.values())


async def native(path, digest):
    baseline = load_candidate(BASELINE, BASELINE_SHA256)
    receipts = {}
    for transport in (authenticated_api, offline_cli):
        async with transport(path, digest) as client:
            receipts[transport.__name__] = await replay(client, baseline)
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
