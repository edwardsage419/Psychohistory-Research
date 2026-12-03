"""Measure role assignments on author expression families and native conversations."""

import argparse
import asyncio
from collections import Counter, defaultdict
from hashlib import sha256
import json
from pathlib import Path

from diagnose_cg02_attribution import fixed_scores
from evaluate_v07_public import bind
from psychohistory.decision_parser_registry import RawTurn, _ground
from psychohistory.decision_sequence_language import _quantity_span
from psychohistory.decision_structured_language import load_candidate
from verify_v14_runtime import authenticated_api, offline_cli


ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ROOT / "data/cg02_competing_nominal_roles.tsv"
BASELINE = ROOT / "models/v15_documentary_source_fusion_zh.json"
BASELINE_SHA256 = "6a013ccafa82de896f0c97d54f575f1bb36a9b92f5021b6ca50f85c21350a494"


def cases():
    return [line.split("\t") for line in FIXTURE.read_text().splitlines() if line and not line.startswith("#")]


def expected_roles(reading, subject, metric, time, hypothesis):
    kind = "upper_inclusive" if reading == "conditional" else "none"
    return [kind, reading, subject, metric, time, hypothesis]


def material_roles(row):
    parts = row["parts"]
    scopes = {item["kind"]: item["source"] for item in row["scopes"]}
    return [row["kind"], row["reading"], *(parts.get(key, {}).get("source", "-") for key in ("subject", "metric", "time")),
            scopes.get("hypothesis", "-")]


def author_scores(prior, candidate):
    families, rows = defaultdict(Counter), []
    for family, reading, subject, metric, time, hypothesis, text in cases():
        raw = RawTurn(text, "author-competing-nominals", 1, 0, 1)
        before, after = (_ground(text, model.parse(raw), closed_scalar=True) for model in (prior, candidate))
        expected = None if reading == "-" else [expected_roles(reading, subject, metric, time, hypothesis)]
        previous_roles, current_roles = ([material_roles(item) for item in result] for result in (before, after))
        baseline_ok, final_ok = ((True, before == after) if expected is None
                                 else (previous_roles == expected, current_roles == expected))
        families[family].update(total=1, baseline_exact=int(baseline_ok), candidate_exact=int(final_ok))
        rows.append({"family": family, "prior": previous_roles, "current": current_roles, "expectation": expected})
    return {"fixture_sha256": sha256(FIXTURE.read_bytes()).hexdigest(), "families": families, "rows": rows}


def competing_scores(prior):
    """Compare the two feasible role assignments under the existing character model."""
    comparisons = []
    for family, reading, _, _, _, _, text in cases():
        raw = RawTurn(text, "author-competing-nominals", 1, 0, 1)
        if reading != "conditional" and family not in {"weekday", "event_time", "period", "day_part", "calendar"}:
            continue
        if len(rows := prior.parse(raw)) != 1:
            continue
        [row] = rows
        prefix, metric = (row["parts"].get(key) for key in ("time", "metric"))
        if not prefix or not metric or prefix["end"] != metric["start"]:
            continue
        quantity = [_quantity_span(row)]
        split_anchors = [("time", prefix["start"], prefix["end"]), ("metric", metric["start"], metric["end"])]
        full_anchors = [("metric", prefix["start"], metric["end"])]
        [(split, _)] = prior.sequence.tag_variants(text, quantity, role_spans=split_anchors, width=1)
        [(full, _)] = prior.sequence.tag_variants(text, quantity, role_spans=full_anchors, width=1)
        comparisons.append({"family": family, "prefix": prefix["source"], "metric": metric["source"],
                            "expected_complete_nominal": reading == "conditional", "complete_minus_split": round(full - split, 6)})
    return comparisons


async def replay(client, prior):
    evidence = {}
    for family, reading, subject, metric, time, hypothesis, text in cases():
        key = (family, reading)
        if key in evidence:
            continue
        view = await client.request("start", {"question": text})
        [turn] = view["semantic"]["turns"]
        [candidate] = [item for item in turn["alternative_parses"] if item["key"] == "sequence_fusion_zh@0.15.22"]
        rows = candidate["candidates"]
        if reading == "-":
            raw = RawTurn(text, "author-competing-nominals", 1, 0, 1)
            assert rows == _ground(text, prior.parse(raw), closed_scalar=True), family
        else:
            assert [material_roles(row) for row in rows] == [expected_roles(reading, subject, metric, time, hypothesis)], family
        assert candidate["authority"] == "NONE" and view["analysis"] is None and not view["state"]["confirmed"]
        assert all(item["status"] != "USER_CONFIRMED" for item in view["claims"])
        for row in rows:
            for anchor in [*row["parts"].values(), *row["scopes"]]:
                assert text[anchor["span"]["start"]:anchor["span"]["end"]] == anchor["source"]
        evidence[key] = {"family": family, "text": text, "frames": rows, "authority": candidate["authority"]}
        await client.request("end", bind(view))
    return list(evidence.values())


async def native(path, model_digest, prior):
    receipts = {}
    for transport in (authenticated_api, offline_cli):
        async with transport(path, model_digest) as client:
            receipts[transport.__name__] = await replay(client, prior)
    assert receipts["authenticated_api"] == receipts["offline_cli"]
    text = json.dumps(receipts, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()
    return {**receipts, "sha256": sha256(text).hexdigest()}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("model", type=Path)
    parser.add_argument("sha256")
    parser.add_argument("--fixed", action="store_true")
    parser.add_argument("--native", action="store_true")
    args = parser.parse_args()
    path = args.model.resolve()
    prior = load_candidate(BASELINE, BASELINE_SHA256)
    result = {"author": author_scores(prior, load_candidate(path, args.sha256)), "character_scores": competing_scores(prior)}
    if args.fixed:
        result["fixed"] = fixed_scores(path, args.sha256)
    if args.native:
        result["native"] = asyncio.run(native(path, args.sha256, prior))
    print(json.dumps(result, ensure_ascii=False, sort_keys=True, indent=2))
