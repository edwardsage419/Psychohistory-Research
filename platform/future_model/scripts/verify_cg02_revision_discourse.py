"""Measure joint revision structure on author families and native conversations."""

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
FIXTURE = ROOT / "data/cg02_revision_discourse_families.tsv"
BASELINE = ROOT / "models/v15_guard_sources_fusion_zh.json"
BASELINE_SHA256 = "ad1a1f9e64833fee6dce99d4004d0638c23ddeeb543a4fe91f1bef3201fa4b8b"


def cases():
    return [line.split("\t") for line in FIXTURE.read_text().splitlines() if not line.startswith("#")]


def selected_revisions(frames):
    """Extract the four fields whose joint identity is scored."""
    return [[frame["kind"], frame["reading"], *(frame["parts"].get(key, {}).get("source")
             for key in ("quantity", "revision_marker", "revision_target"))]
            for frame in frames if frame["kind"] == "revision"]


def author_scores(path, digest):
    models = load_candidate(BASELINE, BASELINE_SHA256), load_candidate(path, digest)
    families, details = defaultdict(Counter), []
    for family, kind, reading, quantity, marker, target, text in cases():
        raw = RawTurn(text, "author-revision-discourse", 1, 0, 1)
        prior, current = (_ground(text, model.parse(raw)) for model in models)
        before, after = selected_revisions(prior), selected_revisions(current)
        expected = None if kind == "-" else [[kind, reading, quantity, marker, target]]
        baseline_ok, current_ok = (True, prior == current) if expected is None else (before == expected, after == expected)
        families[family].update(rows=1, baseline_exact=int(baseline_ok), candidate_exact=int(current_ok))
        details.append({"family": family, "expected": expected, "before": before, "after": after, "text": text})
    return {"fixture_sha256": sha256(FIXTURE.read_bytes()).hexdigest(), "families": families, "rows": details}


async def replay(client):
    outputs = []
    for family, kind, reading, quantity, marker, target, text in cases():
        if any(row["family"] == family for row in outputs):
            continue
        start = await client.request("start", {"question": "我正在了解这些条件。"})
        view = await client.request("turn", {**bind(start), "text": text})
        turn = view["semantic"]["turns"][-1]
        [candidate] = [item for item in turn["alternative_parses"] if item["key"] == "sequence_fusion_zh@0.15.18"]
        frames = candidate["candidates"]
        revisions = selected_revisions(frames)
        if kind != "-":
            assert revisions == [[kind, reading, quantity, marker, target]], family
        else:
            assert not any(record[1] == "direct" and record[-1] for record in revisions), family
        assert candidate["authority"] == "NONE" and view["analysis"] is None and not view["state"]["confirmed"]
        assert all(item["status"] != "USER_CONFIRMED" for item in view["claims"])
        for frame in frames:
            for anchor in [*frame["parts"].values(), *frame["scopes"]]:
                assert text[anchor["span"]["start"]:anchor["span"]["end"]] == anchor["source"]
        outputs.append({"family": family, "text": text, "readings": frames, "authority": candidate["authority"]})
        await client.request("end", bind(view))
    return outputs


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
