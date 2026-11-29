"""Replay budget confirmation on the authenticated API and the socket-denied CLI."""
import argparse
import asyncio
import json
from pathlib import Path

from evaluate_v07_public import bind
from verify_v14_runtime import authenticated_api, offline_cli


BASE = "我该选「方案甲」，还是「方案乙」？方案甲费用为四百元。方案乙费用为一千七百元。"
ALTERNATIVE = "预算500元以内，或者提供接送"
RESET = "但我要求预算600元以内"
SCOPED_ALTERNATIVE = f"{ALTERNATIVE}，{RESET}"
CASES = (
    ("reported_guard", f"小林转述如果场地远，必须核实退款，{SCOPED_ALTERNATIVE}。", None, "小林转述如果场地远", "小林"),
    ("unless_guard", f"除非场地近，必须核实退款，{SCOPED_ALTERNATIVE}。", None, "除非场地近", None),
    ("independent_reset", f"必须取得纸质发票，{ALTERNATIVE}，{RESET}。", "600", None, None),
    ("standalone_budget", "预算500元以内。", "500", None, None),
)


async def replay(transport, model, digest):
    receipts = {}
    async with transport(model, digest) as client:
        for name, text, expected_bound, guard, speaker in CASES:
            initial = await client.request("start", {"question": BASE})
            initial_ids = {item["id"] for item in initial["claims"]}
            turn = await client.request("turn", {**bind(initial), "text": text})
            confirmed = await client.request("confirm", {
                **bind(turn), "accept_context": True, "option_ids": [item["id"] for item in turn["options"]],
                "claim_ids": [item["id"] for item in turn["claims"] if item["status"] == "PROVISIONAL"],
            })
            bounds = [[item["field"], item["value"]] for item in confirmed["claims"]
                      if item["id"] not in initial_ids and item["status"] == "USER_CONFIRMED"]
            assert bounds == ([["cost_max", expected_bound]] if expected_bound else []), name
            semantic = turn["semantic"]["turns"][-1]
            if guard:
                [link] = [item for item in semantic["relations"] if item["kind"] == "condition" and
                          item["target"]["source"] == SCOPED_ALTERNATIVE]
                polarity = "when_false" if name == "unless_guard" else "when_true"
                assert link["guard"]["source"] == guard and link["polarity"] == polarity and link["authority"] == "NONE"
                for anchor in (link["guard"], link["target"]):
                    assert text[anchor["span"]["start"]:anchor["span"]["end"]] == anchor["source"]
                [obligation] = [item for item in semantic["obligations"] if item["source"] == SCOPED_ALTERNATIVE]
                assert obligation["condition"] == guard and obligation["reference"] == speaker
            if name == "independent_reset":
                assert any(item["source"] == "必须取得纸质发票" for item in semantic["obligations"])
            analysis = confirmed["analysis"]
            screening = [row["status"] for row in analysis["feasibility"]] if analysis else []
            assert screening == (["ACCEPT", "REJECT"] if name == "standalone_budget" else []), name
            receipts[name] = {"confirmed": bounds, "screening": screening, "guard": guard, "speaker": speaker}
            await client.request("end", bind(confirmed))
    return receipts


async def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("model", type=Path)
    parser.add_argument("sha256")
    args = parser.parse_args()
    outcomes = {transport.__name__: await replay(transport, args.model.resolve(), args.sha256)
                for transport in (authenticated_api, offline_cli)}
    assert outcomes["authenticated_api"] == outcomes["offline_cli"]
    print(json.dumps(outcomes, ensure_ascii=False, sort_keys=True, indent=2))


if __name__ == "__main__":
    asyncio.run(main())
