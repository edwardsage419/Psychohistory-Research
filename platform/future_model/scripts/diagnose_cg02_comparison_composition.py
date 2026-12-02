"""Compare source-grounded order composition and the existing exact calculation entry points."""

import argparse
import asyncio
from decimal import Decimal
from hashlib import sha256
import json
from pathlib import Path

from diagnose_cg02_attribution import fixed_scores
from evaluate_v07_public import bind
from psychohistory.decision_parser_registry import RawTurn, _ground
from psychohistory.decision_structured_language import HARD, load_candidate
from verify_v14_runtime import authenticated_api, offline_cli


FIXTURE = Path(__file__).resolve().parents[1] / "data" / "cg02_comparison_composition.tsv"


def diagnose(path, digest):
    model = load_candidate(path, digest)
    families = {}
    for line in FIXTURE.read_text().splitlines():
        if line.startswith("#"):
            continue
        group, kind, reading, quantity, text = line.split("\t")
        candidates = _ground(text, model.parse(RawTurn(text, "cg02-comparison-author", 1, 1, 0)))
        records = [item for item in candidates if item["parts"]["quantity"]["source"] == quantity]
        exact = [(kind, reading)] == [(item["kind"], item["reading"]) for item in records]
        false_hard = kind not in HARD and any(item["kind"] in HARD for item in records)
        families.setdefault(group, []).append({"text": text, "exact": exact, "false_hard": false_hard,
                                               "expected": [quantity, kind, reading], "candidates": records})
    return {"candidate_sha256": digest, "fixture_sha256": sha256(FIXTURE.read_bytes()).hexdigest(),
            "families": {group: {"cases": len(cases), "exact": sum(item["exact"] for item in cases),
                                 "false_hard": sum(item["false_hard"] for item in cases), "records": cases}
                         for group, cases in families.items()}}


async def replay(client):
    cases = (
        ("最多得超过", "雨棚材料费最多得超过三百元。", "none", "unknown"),
        ("低过", "岸线市场的网具价格低过十八元我不买。", "lower_inclusive", "direct"),
        ("至少得超过", "展厅的维修费用至少得超过三百元。", "lower_strict", "direct"),
    )
    receipts = []
    for operator, text, kind, reading in cases:
        view = await client.request("start", {"question": text})
        [entry] = [item for item in view["semantic"]["turns"][-1]["alternative_parses"]
                   if item["key"] == "sequence_fusion_zh@0.15.8"]
        [candidate] = entry["candidates"]
        assert entry["authority"] == "NONE" and view["analysis"] is None
        assert not any(claim.get("confirmed_at") for claim in view["claims"])
        assert (candidate["kind"], candidate["reading"], candidate["parts"]["operator"]["source"]) == (kind, reading, operator)
        assert all(text[part["span"]["start"]:part["span"]["end"]] == part["source"]
                   for part in candidate["parts"].values())
        receipts.append({"kind": kind, "reading": reading, "operator": operator})
        await client.request("end", bind(view))

    text = ("我想在「方案甲」和「方案乙」之间选一个。方案甲：运输距离10米。"
            "方案乙：运输距离11米。运输距离必须大于10米。")
    view = await client.request("start", {"question": text})
    [prior] = [claim for claim in view["claims"] if claim["field"] == "transport_distance_min"]
    assert prior["status"] == "PROVISIONAL" and view["analysis"] is None
    view = await client.request("confirm", {**bind(view), "accept_context": True,
        "claim_ids": [claim["id"] for claim in view["claims"]], "option_ids": [option["id"] for option in view["options"]]})

    def screening(view, threshold):
        [bound] = view["state"]["constraints"]
        assert bound["operator"] == ">" and bound["threshold"] == threshold
        verdicts = [item["status"] for item in view["analysis"]["feasibility"]]
        assert verdicts == ["ACCEPT" if Decimal(amount) > Decimal(threshold) else "REJECT" for amount in ("10", "11")]
        return {"op": ">", "threshold": threshold, "verdicts": verdicts}

    before = screening(view, "10")
    view = await client.request("turn", {**bind(view), "text": "运输距离下限改为9米。"})
    [current] = [claim for claim in view["claims"] if claim["kind"] == "revision"]
    assert current["prior_ids"] == [prior["id"]] and view["analysis"] is None
    view = await client.request("confirm", {**bind(view), "accept_context": True,
        "corrections": [{"claim_id": current["id"], "supersedes": prior["id"]}]})
    assert next(claim for claim in view["claims"] if claim["id"] == prior["id"])["status"] == "SUPERSEDED"
    after = screening(view, "9")
    await client.request("end", bind(view))
    return {"descriptive": receipts, "strict_before": before, "strict_after": after}


async def native(path, digest):
    results = {}
    for transport in (authenticated_api, offline_cli):
        async with transport(path, digest) as client:
            results[transport.__name__] = await replay(client)
    assert results["authenticated_api"] == results["offline_cli"]
    body = json.dumps(results, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return {"sha256": sha256(body.encode()).hexdigest(), **results}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("model", type=Path)
    parser.add_argument("sha256")
    parser.add_argument("--fixed", action="store_true")
    parser.add_argument("--native", action="store_true")
    args = parser.parse_args()
    path = args.model.resolve()
    output = diagnose(path, args.sha256)
    if args.fixed:
        output["fixed"] = fixed_scores(path, args.sha256)
    if args.native:
        output["native"] = asyncio.run(native(path, args.sha256))
    print(json.dumps(output, ensure_ascii=False, indent=2, sort_keys=True))
