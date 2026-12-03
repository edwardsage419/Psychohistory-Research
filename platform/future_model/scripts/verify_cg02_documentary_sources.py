"""Verify cited records, their authority, and later user adoption in both native entries."""

import argparse
import asyncio
from hashlib import sha256
import json
from pathlib import Path

from diagnose_cg02_attribution import fixed_scores
from evaluate_v07_public import bind
from verify_v14_runtime import authenticated_api, offline_cli


async def replay(client):
    result = {}
    for text, kind, reading, document, metric, quantity in (
        ("从计时记录看，北线轮渡的用时恰好九分钟。", "measurement", "direct", "计时记录", "用时", "九分钟"),
        ("查验验收回执可见，松桥液罐的容积大约为八升。", "none", "estimated", "验收回执", "容积", "八升"),
        ("参照对账台账，冷藏柜的成本不应超过八百元。", "none", "reported", "对账台账", "成本", "八百元"),
    ):
        state = await client.request("start", {"question": text})
        [turn] = state["semantic"]["turns"]
        [candidate] = [item for item in turn["alternative_parses"] if item["key"] == "sequence_fusion_zh@0.15.21"]
        [frame] = candidate["candidates"]
        assert (frame["kind"], frame["reading"], candidate["authority"]) == (kind, reading, "NONE")
        assert [frame["parts"][key]["source"] for key in ("source_document", "metric", "quantity")] == [
            document, metric, quantity,
        ]
        assert "speaker" not in frame["parts"] and not state["claims"] and state["analysis"] is None
        [relation] = [edge for edge in turn["relations"] if edge.get("scope") == "DOCUMENTARY_BASIS"]
        assert relation["actor"]["source"] == document and relation["authority"] == "NONE"
        for anchor in [*frame["parts"].values(), *frame["scopes"], relation["actor"], relation["target"]]:
            assert text[anchor["span"]["start"]:anchor["span"]["end"]] == anchor["source"]
        result[reading] = {"candidate": candidate, "relation": relation}
        await client.request("end", bind(state))

    state = await client.request("start", {"question": (
        "我想在「方案甲」和「方案乙」之间选一个。方案甲费用为二百五十元。方案乙费用为三百五十元。"
        "我的实际预算不能超过三百元。"
    )})
    state = await client.request("confirm", {**bind(state), "accept_context": True,
        "claim_ids": [item["id"] for item in state["claims"]], "option_ids": [item["id"] for item in state["options"]]})
    before = [item["status"] for item in state["analysis"]["feasibility"]]
    assert before == ["ACCEPT", "REJECT"]
    cited = await client.request("turn", {**bind(state), "text": "根据对账台账，预算上限改为一百元。"})
    assert cited["claims"] == state["claims"] and not cited["semantic"]["blocking_obligations"]
    [edit] = cited["semantic"]["turns"][-1]["edits"]
    assert edit["status"] == "UNRESOLVED_TARGET" and edit["authority"] == "NONE"
    reconciled = await client.request("confirm", {**bind(cited), "accept_context": True})
    after_citation = [item["status"] for item in reconciled["analysis"]["feasibility"]]
    assert after_citation == before

    revised = await client.request("turn", {**bind(reconciled), "text": "预算上限改为360元。"})
    [replacement] = [item for item in revised["claims"] if item["kind"] == "revision" and item["status"] == "PROVISIONAL"]
    [prior_id] = replacement["prior_ids"]
    verified = await client.request("confirm", {**bind(revised), "accept_context": True,
        "corrections": [{"claim_id": replacement["id"], "supersedes": prior_id}]})
    after_confirmation = [item["status"] for item in verified["analysis"]["feasibility"]]
    assert after_confirmation == ["ACCEPT", "ACCEPT"]
    await client.request("end", bind(verified))
    return {**result, "original": before, "cited_revision": after_citation, "confirmed_revision": after_confirmation}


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
    args = parser.parse_args()
    model = args.model.resolve()
    result = {"native": asyncio.run(native(model, args.sha256))}
    if args.fixed:
        result["fixed"] = fixed_scores(model, args.sha256)
    print(json.dumps(result, ensure_ascii=False, sort_keys=True, indent=2))
