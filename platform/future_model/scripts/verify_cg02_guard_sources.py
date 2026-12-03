"""Compare guard and speaker boundaries on author families and both conversation entries."""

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
FIXTURE = ROOT / "data/cg02_guard_source_families.tsv"
BASELINE = ROOT / "models/v15_closed_unit_sources_fusion_zh.json"
BASELINE_SHA256 = "b65f22b3f698912b968d13a86b48bb778a3665e02f9902e676275c93f18e72fa"


def readback(frames):
    return [(frame["kind"], frame["reading"], frame["parts"].get("guard", {}).get("source")) for frame in frames]


def author_scores(path, digest):
    old = load_candidate(BASELINE, BASELINE_SHA256)
    current = load_candidate(path, digest)
    families, details = defaultdict(Counter), []
    for line in FIXTURE.read_text().splitlines():
        if line.startswith("#"):
            continue
        family, kind, guard, text = line.split("\t")
        raw = RawTurn(text, "author-guard-sources", 1, 0, 1)
        before, after = (_ground(text, model.parse(raw)) for model in (old, current))
        expected = [(kind, "conditional", guard)] if kind != "-" else None
        if expected is None:
            before_ok, after_ok = True, before == after
        else:
            before_ok, after_ok = (readback(frames) == expected for frames in (before, after))
        families[family].update(rows=1, before_exact=int(before_ok), candidate_exact=int(after_ok))
        details.append({"family": family, "text": text, "expected": expected,
                        "before": readback(before), "after": readback(after), "candidate_exact": after_ok})
    return {"fixture_sha256": sha256(FIXTURE.read_bytes()).hexdigest(), "families": families, "rows": details}


async def replay(client):
    outputs = []
    for text, expected_kind, expected_reading, expected_guard in (
        ("倘若许可证延后，禾仓的送达费用上限四百元。", "upper_inclusive", "conditional", "倘若许可证延后"),
        ("倘若样品开封，青斜台的包裹重量必须低于两公斤。", "upper_strict", "conditional", "倘若样品开封"),
        ("倘若司机说故障，松下村的等待至少两分钟。", "none", "reported", "倘若司机说故障"),
        ("倘若棋具破损，云帆教室的单次时长至少两小时。", "none", "reported", "倘若棋具破损"),
    ):
        view = await client.request("start", {"question": text})
        [turn] = view["semantic"]["turns"]
        [candidate] = [item for item in turn["alternative_parses"] if item["key"] == "sequence_fusion_zh@0.15.17"]
        [frame] = candidate["candidates"]
        assert readback([frame]) == [(expected_kind, expected_reading, expected_guard)]
        assert candidate["authority"] == "NONE" and view["analysis"] is None and not view["state"]["confirmed"]
        for part in [*frame["parts"].values(), *frame["scopes"]]:
            assert text[part["span"]["start"]:part["span"]["end"]] == part["source"]
        if expected_reading == "conditional":
            assert "speaker" not in {item["kind"] for item in frame["scopes"]}
        outputs.append(frame)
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
    result = author_scores(path, args.sha256)
    if args.fixed:
        result["fixed"] = fixed_scores(path, args.sha256)
    if args.native:
        result["native"] = asyncio.run(native(path, args.sha256))
    print(json.dumps(result, ensure_ascii=False, sort_keys=True, indent=2))
