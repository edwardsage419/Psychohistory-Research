"""Check exact conditional consequences and withheld authority in both release entry points."""

import argparse
import asyncio
from hashlib import sha256
import json
from pathlib import Path

from evaluate_v07_public import bind
from verify_cg02_native_duration import confirm_all
from verify_v14_runtime import authenticated_api, offline_cli


DEADLINE = ("我大概五天能写完。以前这种活拖了十来天也有。下周五必须交，提前做完没奖。",
            "还剩七个实际工作日，延期会失去报名资格。")
FUNDING = ("同事说这家公司奖金一般两万，HR邮件只写底薪。预算要靠这笔奖金，不发就撑不住。",
           "合同没有保证，发放时间也不清楚。")
BUDGET = ("我想在「方案甲」和「方案乙」之间选一个。方案甲费用200元。方案乙费用300元。预算不能超过250元。")


def verified_reading(view, texts, category):
    [expected] = [(reading, text, turn["raw_turn"]) for turn, text in zip(view["semantic"]["turns"], texts, strict=True)
                  for reading in turn.get("hard_consequences", ()) if reading["type"] == category]
    reading, text, raw = expected
    digest = sha256(text.encode()).hexdigest()
    assert raw["raw_sha256"] == digest and reading["authority"] == "NONE"
    for role, anchor in reading.items():
        if role in {"type", "authority"}:
            continue
        start, end = (anchor["span"][key] for key in ("start", "end"))
        assert text[start:end] == anchor["source"] and start < end
        assert anchor["id"] == sha256(f"{digest}:{start}:{end}".encode()).hexdigest()[:24]
    [held] = [item for item in view["semantic"]["blocking_obligations"] if item["field"] == category]
    assert held["hard"] and held["status"] == "UNKNOWN" and held["condition"] == reading["trigger"]["source"]
    assert view["analysis"] is None and not view["state"]["constraints"]
    assert not any(item["confirmed_at"] for item in view["claims"])
    return reading


async def raw_pair(client, texts, category):
    first = await client.request("start", {"question": texts[0]})
    next_view = await client.request("turn", {**bind(first), "text": texts[1]})
    acknowledged = await client.request("confirm", {**bind(next_view), "accept_context": True})
    reading = verified_reading(acknowledged, texts, category)
    await client.request("end", bind(acknowledged))
    return reading


async def replay(client):
    eligibility = await raw_pair(client, DEADLINE, "eligibility_loss")
    funding = await raw_pair(client, FUNDING, "funding_shortfall")
    known = await confirm_all(client, await client.request("start", {"question": BUDGET}))
    rehearsal = await client.request("turn", {
        **bind(known), "text": "听说延期会失去报名资格。这只是演示。",
    })
    checked = await client.request("confirm", {**bind(rehearsal), "accept_context": True})
    assert not checked["semantic"]["turns"][-1].get("hard_consequences")
    verdicts = [row["status"] for row in checked["analysis"]["feasibility"]]
    assert verdicts == ["ACCEPT", "REJECT"]
    [cap] = checked["state"]["constraints"]
    assert cap["threshold"] == "250"
    hard_source = "如果我晚交，就会被取消投标资格"
    hard = await client.request("turn", {**bind(checked), "text": hard_source + "。"})
    [candidate] = hard["semantic"]["turns"][-1]["hard_consequences"]
    assert candidate["type"] == "eligibility_loss" and candidate["authority"] == "NONE"
    held = await client.request("confirm", {**bind(hard), "accept_context": True})
    assert held["analysis"] is None
    assert [limit["threshold"] for limit in held["state"]["constraints"]] == ["250"]

    correction = f"上一条「{hard_source}」只是同事的例子，不是我的义务。"
    clarified = await client.request("turn", {**bind(held), "text": correction})
    resolved = await client.request("confirm", {**bind(clarified), "accept_context": True})
    receipt = resolved["semantic"]["turns"][-1]["consequence_attribution"]
    assert receipt["previous"]["anchor"] == candidate["source"] and receipt["previous"]["revision"] == hard["revision"]
    assert receipt["authority"] == "NONE" and receipt["attribution"]["source"] == correction
    assert not resolved["semantic"]["blocking_obligations"]
    assert [row["status"] for row in resolved["analysis"]["feasibility"]] == verdicts
    await client.request("end", bind(resolved))
    return {"eligibility": eligibility, "funding": funding, "reported_verdicts": verdicts, "real_conjunction_held": True,
            "attribution": receipt}


async def native(model, digest):
    results = {}
    for transport in (authenticated_api, offline_cli):
        async with transport(model, digest) as client:
            results[transport.__name__] = await replay(client)
    assert results["authenticated_api"] == results["offline_cli"]
    encoded = json.dumps(results, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()
    return {"sha256": sha256(encoded).hexdigest(), **results}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("model", type=Path)
    parser.add_argument("sha256")
    args = parser.parse_args()
    print(json.dumps(asyncio.run(native(args.model.resolve(), args.sha256)), ensure_ascii=False, sort_keys=True, indent=2))
