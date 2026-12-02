"""Replay quantity predicates in preregistered source and expression families."""

import argparse
import asyncio
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path

from diagnose_cg02_attribution import fixed_scores
from evaluate_v07_public import bind
from psychohistory.decision_parser_registry import RawTurn, _ground
from psychohistory.decision_structured_language import load_candidate
from verify_v14_runtime import authenticated_api, offline_cli


FIXTURE = Path(__file__).resolve().parents[1] / "data/cg02_relational_predicates.tsv"


def evaluate(model):
    totals = Counter()
    cases = []
    for line in FIXTURE.read_text().splitlines():
        if line.startswith("#"):
            continue
        family, anchor, label, reading, text = line.split("\t")
        items = _ground(text, model.parse(RawTurn(text, "relational-predicates", 1, 0, 1)))
        target = [(item["kind"], item["reading"]) for item in items if item["parts"]["quantity"]["source"] == anchor]
        exact = ((label, reading) in target if label != "-" else
                 all(kind not in {"preference", "revision"} for kind, _ in target))
        totals.update(cases=1, exact=exact, positive=label in {"preference", "revision"},
                      positive_exact=exact and label in {"preference", "revision"})
        cases.append({"family": family, "text": text, "anchor": anchor, "expected": (label, reading),
                      "actual": target, "exact": exact})
    return {"totals": totals, "fixture_sha256": sha256(FIXTURE.read_bytes()).hexdigest(), "cases": cases}


def predicate_receipt(view, text, kind):
    [receipt] = [item for item in view["semantic"]["turns"][-1]["alternative_parses"]
                 if item["key"] == "sequence_fusion_zh@0.15.11"]
    assert receipt["authority"] == "NONE" and receipt["status"] == "NEEDS_CONFIRMATION"
    [candidate] = [entry for entry in receipt["candidates"] if entry["kind"] == kind]
    for part in (*candidate["parts"].values(), *candidate["scopes"]):
        span = part["span"]
        assert text[span["start"]:span["end"]] == part["source"]
    return candidate


async def replay(client):
    variants = []
    for text, kind, reading in (
        ("运输距离若能保持三米半更称心。", "preference", "direct"),
        ("如果场地开放，等待时长若能有十四分钟就更称心。", "preference", "conditional"),
        ("一百五十秒才是光谱仪的重新校正后的冷却时长。", "revision", "direct"),
    ):
        view = await client.request("start", {"question": text})
        candidate = predicate_receipt(view, text, kind)
        assert candidate["reading"] == reading
        assert view["analysis"] is None and not view["state"]["constraints"]
        assert all(item["status"] != "USER_CONFIRMED" for item in view["claims"])
        variants.append(candidate)
        await client.request("end", bind(view))

    text = ("我想在「方案甲」和「方案乙」之间选一个。"
            "方案甲费用200元。方案乙费用300元。预算不能超过250元。")
    view = await client.request("start", {"question": text})
    note = "等候时长若能有十四分钟就更合适。"
    view = await client.request("turn", {**bind(view), "text": note})
    predicate_receipt(view, note, "preference")
    view = await client.request("confirm", {**bind(view), "accept_context": True,
        "claim_ids": [item["id"] for item in view["claims"]], "option_ids": [item["id"] for item in view["options"]]})
    verdicts = [item["status"] for item in view["analysis"]["feasibility"]]
    assert verdicts == ["ACCEPT", "REJECT"]
    assert [(item["id"], item["threshold"]) for item in view["state"]["constraints"]] == [("talk-cost_max", "250")]
    await client.request("end", bind(view))
    return {"predicates": variants, "current_budget_verdicts": verdicts}


async def native(model, digest):
    receipts = {}
    for transport in (authenticated_api, offline_cli):
        async with transport(model, digest) as client:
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
    model = args.model.resolve()
    result = evaluate(load_candidate(model, args.sha256))
    if args.fixed:
        result["fixed"] = fixed_scores(model, args.sha256)
    if args.native:
        result["native"] = asyncio.run(native(model, args.sha256))
    print(json.dumps(result, ensure_ascii=False, indent=2))
