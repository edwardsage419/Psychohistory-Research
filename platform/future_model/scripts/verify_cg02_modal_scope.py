"""Compare grounded question modals and actual duties in the native host."""

import argparse
import asyncio
import hashlib
import json
from pathlib import Path

from evaluate_v07_public import bind
from verify_v14_runtime import authenticated_api, offline_cli


CASES = {
    "action_questions": (
        "能不能把一小时的那批的静置时间改成九小时？",
        "可以不可以把校准安排改成晚上？",
        "需要不需要把朝露样本的固化用时改为七十分钟？",
        "能不能撤回这一批的手工标记？",
        "能不能记录两块板的厚度？",
        "能不能只比较两个候选价格？",
        "能不能改成下周三出发？",
        "能否只查看眼下的备选方案？",
    ),
    "explicit_duties": (
        "本次预算不能超过六百元。",
        "我要求不能保存此记录。",
        "这个批次的固化用时必须至少九十分钟。",
        "这个月的房租不可以超过三千元。",
    ),
    "embedded_duties": (
        "能不能把每周工时必须低于三十六小时写入计划？",
        "能不能把禁止保存此记录写进规则？",
        "能不能先比较，另外等待必须少于十五分钟。",
        "如果现场必须有审核，能不能改成周五？",
    ),
    "known_limits": (
        "经理能不能延迟提交？",
        "能不能把预算上限改为六百元？",
    ),
}


async def evaluate_questions(client, baseline):
    results = {}
    for family, group in CASES.items():
        rows = []
        for text in group:
            view = await client.request("start", {"question": text})
            turn = view["semantic"]["turns"][-1]
            obligations = [item["source"] for item in turn["obligations"] if item["hard"]]
            modals = [item["inquiry_modal"] for item in turn["frames"] if item.get("inquiry_modal")]
            for marker in modals:
                start, end = marker["span"]["start"], marker["span"]["end"]
                assert text[start:end] == marker["source"]
            if family == "action_questions":
                assert view["analysis"] is None
                if not baseline:
                    assert not obligations and len(modals) == 1 and not view["claims"]
            else:
                assert obligations
            rows.append({"text": text, "hard_sources": obligations, "question_modals": modals})
            await client.request("end", bind(view))
        results[family] = rows
    return results


async def verify_correction(client):
    view = await client.request("start", {"question": "我想核对两个滤芯。"})
    originals = []
    for subject, quantity in (("霜原滤芯", "五百克"), ("落雨滤芯", "七百克")):
        view = await client.request("turn", {**bind(view), "text": f"记录{subject}的截留质量为{quantity}。"})
        [claim] = [item for item in view["claims"] if item["subject"] == subject]
        originals.append(claim["id"])
        view = await client.request("confirm", {**bind(view), "claim_ids": [claim["id"]]})
    change = "把零点五千克的那滤芯的截留质量改为六百克"
    question = await client.request("turn", {**bind(view), "text": f"能不能{change}？"})
    assert question["claims"] == view["claims"] and not question["semantic"]["blocking_obligations"]
    proposal = await client.request("turn", {**bind(question), "text": change + "。"})
    [revision] = [item for item in proposal["claims"] if item["kind"] == "revision"]
    assert proposal["summary"]["focus"] == "confirm_correction:" + revision["id"]
    confirmed = await client.request("turn", {**bind(proposal), "text": "对。"})
    [accepted] = [item for item in confirmed["claims"] if item["id"] == revision["id"]]
    assert accepted["supersedes"] == originals[0]
    assert (accepted["subject"], accepted["value"], accepted["unit"]) == ("霜原滤芯", "600", "gram")
    assert any(item["id"] == originals[1] and item["status"] == "USER_CONFIRMED" for item in confirmed["claims"])
    await client.request("end", bind(confirmed))
    return {"question_preserved": True, "correction_confirmed": True, "peer_preserved": True}


async def verify_acknowledgment_boundary(client):
    view = await client.request("start", {"question": "记录南杉批的静置时间为六十分钟。"})
    [prior] = view["claims"]
    assert prior["status"] == "PROVISIONAL"
    view = await client.request("turn", {**bind(view), "text": "能不能只比较眼前这些备选方案？"})
    inquiry_revision = view["semantic"]["turns"][-1]["raw_turn"]["revision"]
    for answer in ("对。", "嗯。", "对？", "对 。", "没错。"):
        view = await client.request("turn", {**bind(view), "text": answer})
        assert view["semantic"]["turns"][-1]["inquiry_context_revision"] == inquiry_revision
        assert not (view["summary"]["focus"] or "").startswith("confirm_") and view["claims"] == [prior]
    await client.request("end", bind(view))

    for text in ("能不能把预算改成六百元？", "能否审核每周占用两小时。"):
        view = await client.request("start", {"question": text})
        assert view["claims"] == [] and view["analysis"] is None
        view = await client.request("turn", {**bind(view), "text": "对。"})
        assert view["claims"] == [] and view["analysis"] is None
        await client.request("end", bind(view))
    return {"unrelated_replies_preserved": 5, "questions_without_fact_drafts": 2}


async def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("model", type=Path)
    parser.add_argument("sha256")
    parser.add_argument("--baseline", action="store_true",
                        help="Use an archived host on PYTHONPATH and report its authenticated question results")
    args = parser.parse_args()
    results = {}
    transports = (authenticated_api,) if args.baseline else (authenticated_api, offline_cli)
    for transport in transports:
        async with transport(args.model.resolve(), args.sha256) as client:
            items = {"questions": await evaluate_questions(client, args.baseline)}
            if not args.baseline:
                items["correction"] = await verify_correction(client)
                items["authority"] = await verify_acknowledgment_boundary(client)
            results[transport.__name__] = items
    if not args.baseline:
        assert results["authenticated_api"] == results["offline_cli"]
    canonical = json.dumps(results, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    print(json.dumps({"sha256": hashlib.sha256(canonical.encode()).hexdigest(), **results},
                     ensure_ascii=False, sort_keys=True, indent=2))


if __name__ == "__main__":
    asyncio.run(main())
