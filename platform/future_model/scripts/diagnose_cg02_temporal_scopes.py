"""Score temporal and modal role composition on separate author expression families."""

import argparse
import asyncio
from hashlib import sha256
import json
from pathlib import Path

from diagnose_cg02_attribution import fixed_scores
from psychohistory.decision_parser_registry import RawTurn, _ground
from psychohistory.decision_structured_language import load_candidate
from train_v15_sequence import annotated, composed_metrics


FIXTURE = Path(__file__).resolve().parents[1] / "data" / "cg02_temporal_scope_diagnostic.tsv"


def diagnose(path, digest):
    model = load_candidate(path, digest)

    def predict(text):
        results = model.parse(RawTurn(text, "cg02-temporal-author", 1, 1, 0))
        _ground(text, results)
        return results

    rows = annotated(FIXTURE)
    return {"fixture_sha256": sha256(FIXTURE.read_bytes()).hexdigest(), "candidate_sha256": digest,
            "figures": composed_metrics(rows, predict), "cases": [
                {"family": family, "line": line, "text": text, "candidates": predict(text)}
                for family, line, text, _, _ in rows]}


async def native_replay(path, digest):
    from evaluate_v07_public import bind
    from verify_v14_runtime import authenticated_api, offline_cli

    scope_cases = (
        ("场务指出，到周日赤杉队的场租也许会超过五百元。", "五百元",
         {"time": "到周日", "uncertainty": "也许"}, {"subject": "赤杉队", "operator": "会超过"}),
        ("暂且假定只要通了水，入秋后石泉田的滴灌费是四十元。", "四十元",
         {"hypothesis": "暂且假定", "guard": "只要通了水", "time": "入秋后"}, {}),
        ("往后两周青荷站的早班补贴估计要六十元。", "六十元", {"time": "往后两周", "uncertainty": "估计"}, {}),
    )
    reports = {}
    for transport in (authenticated_api, offline_cli):
        async with transport(path, digest) as client:
            receipts = []
            for text, quantity, wanted_scopes, wanted_parts in scope_cases:
                view = await client.request("start", {"question": text})
                [entry] = [item for item in view["semantic"]["turns"][-1]["alternative_parses"]
                           if item["key"] == "sequence_fusion_zh@0.15.7"]
                [item] = [item for item in entry["candidates"] if item["parts"]["quantity"]["source"] == quantity]
                assert entry["authority"] == "NONE" and item["kind"] == "none" and view["analysis"] is None
                assert all(claim["status"] != "USER_CONFIRMED" for claim in view["claims"])
                scopes = {scope["kind"]: scope["source"] for scope in item["scopes"]}
                assert all(scopes[role] == source for role, source in wanted_scopes.items())
                assert all(item["parts"][role]["source"] == source for role, source in wanted_parts.items())
                for anchor in (*item["scopes"], *item["parts"].values()):
                    span = anchor["span"]
                    assert text[span["start"]:span["end"]] == anchor["source"]
                receipts.append({"quantity": quantity, "scopes": scopes, "reading": item["reading"], "authority": "NONE"})
                await client.request("end", bind(view))
            view = await client.request("start", {"question": (
                "我想在「方案甲」和「方案乙」之间选一个。方案甲费用250元。方案乙费用350元。"
                "场务提醒，周五费用可能会超过一百元。我的预算不能超过三百元。"
            )})
            assert view["analysis"] is None
            view = await client.request("confirm", {**bind(view), "accept_context": True,
                "claim_ids": [claim["id"] for claim in view["claims"]],
                "option_ids": [option["id"] for option in view["options"]]})
            [bound] = view["state"]["constraints"]
            assert bound["threshold"] == "300"
            statuses = [item["status"] for item in view["analysis"]["feasibility"]]
            assert statuses == ["ACCEPT", "REJECT"]
            await client.request("end", bind(view))
            reports[transport.__name__] = {"scopes": receipts, "screening": {"threshold": "300", "statuses": statuses}}
    assert reports["authenticated_api"] == reports["offline_cli"]
    body = json.dumps(reports, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return {"sha256": sha256(body.encode()).hexdigest(), **reports}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("model", type=Path)
    parser.add_argument("sha256")
    parser.add_argument("--fixed", action="store_true")
    parser.add_argument("--native", action="store_true")
    args = parser.parse_args()
    model_path = args.model.resolve()
    result = diagnose(model_path, args.sha256)
    if args.fixed:
        result["fixed"] = fixed_scores(model_path, args.sha256)
    if args.native:
        result["native"] = asyncio.run(native_replay(model_path, args.sha256))
    print(json.dumps(result, ensure_ascii=False, sort_keys=True, indent=2))
