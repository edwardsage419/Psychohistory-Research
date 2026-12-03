"""Compare source constituents on author families and public development references."""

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
FIXTURE = ROOT / "data/cg02_estimate_roles_families.tsv"
BASELINE = ROOT / "models/v15_declared_unit_fusion_zh.json"
BASELINE_DIGEST = "6c65bb79df21c3113007c286121f057228e94bf574bb33f843efef36f1a4608c"


def rows():
    for line in FIXTURE.read_text().splitlines():
        if not line.startswith("#"):
            yield line.split("\t")


def exact_readback(frames):
    if len(frames) != 1 or frames[0]["reading"] != "estimated" or frames[0]["kind"] != "none":
        return None
    [frame] = frames
    metric, operator, quantity = (frame["parts"].get(role, {}).get("source") for role in ("metric", "operator", "quantity"))
    cue = next((scope["source"] for scope in frame["scopes"] if scope["kind"] == "uncertainty"), None)
    return [metric, operator, cue, quantity]


def constrained_score_gaps(sequence, text, frame):
    [unconstrained] = sequence.tag_variants(text, [_quantity_span(frame)], width=1)
    nominal = [(role, frame["parts"][role]["start"], frame["parts"][role]["end"]) for role in ("metric", "operator")]
    cue = (next(node for node in frame["scopes"] if node["kind"] == "uncertainty"))
    comparisons = {"material": nominal, "material_and_estimate": [*nominal, ("uncertainty", cue["start"], cue["end"])]}
    return {name: round(sequence.tag_variants(text, [_quantity_span(frame)], role_spans=anchors, width=1)[0][0]
                        - unconstrained[0], 4) for name, anchors in comparisons.items()}


def evaluate(path, digest):
    counts, detail = defaultdict(Counter), []
    previous, candidate = load_candidate(BASELINE, BASELINE_DIGEST), load_candidate(path, digest)
    for family, metric, operator, cue, quantity, text in rows():
        turn = RawTurn(text, "estimate-families", 1, 0, 1)
        prior, proposed = (model.parse(turn) for model in (previous, candidate))
        before, after = (exact_readback(_ground(text, frames)) for frames in (prior, proposed))
        control = metric == "-"
        expected = None if control else [metric, operator, cue, quantity]
        matched = prior == proposed if control else after == expected
        counts[family].update(rows=1, baseline_exact=control or before == expected, candidate_exact=matched,
                              controls_unchanged=control and matched)
        row = {"family": family, "raw": text, "expected": expected, "before": before, "after": after, "matched": matched}
        if matched and not control:
            row["anchored_score_gap"] = constrained_score_gaps(candidate.sequence, text, proposed[0])
        detail.append(row)
    return {"fixture_sha256": sha256(FIXTURE.read_bytes()).hexdigest(), "families": counts, "rows": detail}


async def replay(client):
    outputs = []
    for text, expected in (
        ("休息厅的降噪费用预估着是四百元。", ["降噪费用", "是", "预估着", "四百元"]),
        ("大概通行附加费只要十九美元。", ["通行附加费", "只要", "大概", "十九美元"]),
        ("费用估摸着有三百元，这是采购员说的。", ["费用估摸着", "有", None, "三百元"]),
    ):
        view = await client.request("start", {"question": text})
        [turn] = view["semantic"]["turns"]
        [parser] = [value for value in turn["alternative_parses"] if value["key"] == "sequence_fusion_zh@0.15.15"]
        assert exact_readback(parser["candidates"]) == expected
        assert parser["authority"] == "NONE" and view["analysis"] is None and not view["state"]["confirmed"]
        for frame in parser["candidates"]:
            for anchor in [*frame["parts"].values(), *frame["scopes"]]:
                assert text[anchor["span"]["start"]:anchor["span"]["end"]] == anchor["source"]
        outputs.append(parser["candidates"])
        await client.request("end", bind(view))
    return outputs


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
    result = evaluate(path, args.sha256)
    if args.fixed:
        result["fixed"] = fixed_scores(path, args.sha256)
    if args.native:
        result["native"] = asyncio.run(native(path, args.sha256))
    print(json.dumps(result, ensure_ascii=False, sort_keys=True, indent=2))
