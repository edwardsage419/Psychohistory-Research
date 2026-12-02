"""Compare raw quantity coverage, exact fractions, and trusted calculation inputs."""

import argparse
import asyncio
from copy import deepcopy
from decimal import Decimal
from fractions import Fraction
from hashlib import sha256
import json
from pathlib import Path

from diagnose_cg02_attribution import fixed_scores
from evaluate_v07_public import bind
from psychohistory.decision_parser_registry import RawTurn, _ground
from psychohistory.decision_structured_language import HARD, hypotheses, load_candidate
from verify_v14_runtime import authenticated_api, offline_cli


FIXTURE = Path(__file__).resolve().parents[1] / "data" / "cg02_exact_quantity_frames.tsv"
GATE = "c028_interval_feasibility@1.0.0"


def exact_expression(frame, target):
    number, unit = target.split()
    low, _, high = number.partition("..")
    if frame is None or frame.quantity["unit"] != unit:
        return False
    q = frame.quantity
    if bounds := q.get("rational_bounds"):
        endpoints = tuple(Fraction(*bounds[side]) for side in ("lower", "upper"))
    elif q["lower"] is not None and q["upper"] is not None:
        endpoints = Fraction(q["lower"]), Fraction(q["upper"])
    else:
        return False
    return endpoints == (Fraction(low), Fraction(high or low))


def diagnose(path, digest):
    model = load_candidate(path, digest)
    families = {}
    for line in FIXTURE.read_text().splitlines():
        if line.startswith("#"):
            continue
        family, relation, reading, quantity, operator, expected, text = line.split("\t")
        candidates = [item for item in _ground(text, model.parse(RawTurn(text, "cg02-exact-quantity", 1, 0, 1)))
                      if item["parts"]["quantity"]["source"] == quantity]
        frames = [f for f in hypotheses(text, qualify_unit_tails=True, extended_dimensions=True,
                                        complete_quantity_frames=model.complete_quantity_frames)
                  if f.parts["quantity"]["source"] == quantity]
        role = [item["parts"].get("operator", {}).get("source") for item in candidates]
        reading_exact = [(item["kind"], item["reading"]) for item in candidates] == [(relation, reading)]
        count_exact = not candidates if relation == "-" else len(candidates) == 1
        exact_value = None if expected == "-" else len(frames) == 1 and exact_expression(frames[0], expected)
        records = {"text": text, "expected": [relation, reading, quantity, operator, expected], "count_exact": count_exact,
                   "role_exact": not candidates if relation == "-" else reading_exact and role == [operator],
                   "exact_value": exact_value, "false_hard": relation not in HARD and any(item["kind"] in HARD for item in candidates),
                   "candidates": candidates}
        families.setdefault(family, []).append(records)
    return {"fixture_sha256": sha256(FIXTURE.read_bytes()).hexdigest(), "candidate_sha256": digest,
            "families": {family: {"cases": len(cases), "count_exact": sum(item["count_exact"] for item in cases),
                                  "role_exact": sum(item["role_exact"] for item in cases),
                                  "exact_value": sum(item["exact_value"] is True for item in cases),
                                  "exact_value_total": sum(item["exact_value"] is not None for item in cases),
                                  "false_hard": sum(item["false_hard"] for item in cases), "records": cases}
                         for family, cases in families.items()}}


def typed_seconds(state):
    def measurement(seconds):
        return {"lower": seconds, "upper": seconds, "unit": "秒", "kind": "fact", "source": f"作者合成实测 {seconds} 秒"}

    return {**state, "confirmed": True, "constraints_confirmed": True, "deadline": "今天",
            "objectives": [{"id": "evidence", "label": "依据", "unit": "分", "direction": "max"}],
            "options": [{"id": key, "label": key, "measurements": {"elapsed": measurement(seconds)}}
                        for key, seconds in (("short", 69), ("equal", 70), ("long", 71))],
            "constraints": [{"id": "elapsed", "label": "等待时长", "unit": "秒", "threshold": 70,
                             "operator": ">", "source": "已确认的下限为严格大于七十秒"}]}


async def replay(client):
    texts = (("台架检查间歇至少得有七十秒。", "七十秒", "至少得有", "lower_inclusive"),
             ("运输路线以四公里半封顶。", "四公里半", "以", "upper_inclusive"))
    parsed = []
    for text, quantity, operator, relation in texts:
        view = await client.request("start", {"question": text})
        [entry] = [item for item in view["semantic"]["turns"][-1]["alternative_parses"]
                   if item["key"] == "sequence_fusion_zh@0.15.9"]
        [item] = [candidate for candidate in entry["candidates"] if candidate["parts"]["quantity"]["source"] == quantity]
        assert item["kind"] == relation and item["parts"]["operator"]["source"] == operator
        if quantity == "七十秒":
            assert item["exact_quantity"] == {"unit": "minute", "bounds": {"lower": ["7", "6"], "upper": ["7", "6"]}}
        else:
            assert item["parts"]["postfix_operator"]["source"] == "封顶"
        assert entry["authority"] == "NONE" and view["analysis"] is None
        assert all(claim["status"] != "USER_CONFIRMED" for claim in view["claims"])
        for part in item["parts"].values():
            span = part["span"]
            assert text[span["start"]:span["end"]] == part["source"]
        parsed.append(item)
        await client.request("end", bind(view))

    first = await client.request("start", {"question": "核对三组已知测试的等待时长。"})
    first = await client.request("analyze", {**bind(first), "state": typed_seconds(first["state"]), "confirmed": True})

    def verify(view, seconds):
        [threshold] = view["state"]["constraints"]
        assert threshold["threshold"] == seconds and threshold["unit"] == "秒" and threshold["operator"] == ">"
        [evidence] = [item for item in view["analysis"]["calculation_evidence"]["methods"] if item["method"] == GATE]
        outcomes = [item["status"] for item in view["analysis"]["feasibility"]]
        assert outcomes == ["ACCEPT" if value > Decimal(seconds) else "REJECT" for value in (69, 70, 71)]
        return {"seconds": seconds, "outcomes": outcomes, "checks": evidence["checks"]}

    before = verify(first, "70")
    replacement = deepcopy(first["state"])
    replacement["constraints"][0].update(threshold=69, source="重新核对的下限为严格大于六十九秒")
    final = await client.request("analyze", {**bind(first), "state": replacement, "confirmed": True})
    after = verify(final, "69")
    assert {item["constraint_sha256"] for item in before["checks"]}.isdisjoint(
        {item["constraint_sha256"] for item in after["checks"]})
    assert [item["measurement_sha256"] for item in before["checks"]] == [item["measurement_sha256"] for item in after["checks"]]
    await client.request("end", bind(final))
    return {"model_candidates": parsed, "trusted_before": before, "trusted_after": after}


async def native(path, digest):
    receipts = {}
    for transport in (authenticated_api, offline_cli):
        async with transport(path, digest) as client:
            receipts[transport.__name__] = await replay(client)
    assert receipts["authenticated_api"] == receipts["offline_cli"]
    encoded = json.dumps(receipts, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()
    return {"sha256": sha256(encoded).hexdigest(), **receipts}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("model", type=Path)
    parser.add_argument("sha256")
    parser.add_argument("--fixed", action="store_true")
    parser.add_argument("--native", action="store_true")
    args = parser.parse_args()
    path = args.model.resolve()
    result = diagnose(path, args.sha256)
    if args.fixed:
        result["fixed"] = fixed_scores(path, args.sha256)
    if args.native:
        result["native"] = asyncio.run(native(path, args.sha256))
    print(json.dumps(result, ensure_ascii=False, sort_keys=True, indent=2))
