"""Replay author controls for decisions made under an explicit trigger."""

import argparse
import asyncio
import hashlib
from itertools import chain
import json
from pathlib import Path

from evaluate_v07_public import bind
from verify_v14_runtime import authenticated_api, offline_cli


DECISIONS = (
    ("如果展馆只能在闭馆以后交件，我就不联系运送方。", "联系", "REFUSE", "when_true"),
    ("希望保留这项选择，可一旦抵达时间无法保证我就不参加。", "参加", "REFUSE", "when_true"),
    ("除非提前拿到检验回执，否则我不接受。", "接受", "REFUSE", "when_false"),
    ("一旦设备校验失败，本人就改用备用器材。", "改用", "SUBSTITUTE", "when_true"),
    ("只有旧线停运，我才改乘公交。", "改乘", "SUBSTITUTE", "when_true"),
)
NONDECISIONS = (
    "同事说，如果费用上涨，我就不参加。",
    "如果对方取消活动，供应商就不去现场。",
    "要是车辆延误，我就不参加？",
    "假如当初知道真实价格，我就不接受。",
    "如果忘记吃午饭，我就不舒服。",
    "如果碰巧有空，我就去看展。",
    "「一旦车辆延误我就不参加」。",
    "如果变更路线，我也许不联系组织方。",
)


async def replay(client, baseline):
    results = []
    for text, *parts in chain(DECISIONS, ((text,) for text in NONDECISIONS)):
        view = await client.request("start", {"question": text})
        turn = view["semantic"]["turns"][-1]
        hard = [item["source"] for item in turn["obligations"] if item["hard"]]
        dispositions = [frame["conditional_disposition"] for frame in turn["frames"]
                        if frame.get("conditional_disposition")]
        if not baseline:
            if parts:
                [decision] = dispositions
                action, mode, polarity = parts
                assert (decision["action"]["source"], decision["mode"], decision["polarity"]) == (action, mode, polarity)
                assert decision["guard_role"] == ("NECESSARY" if text.startswith("只有") else "SUFFICIENT")
                assert decision["authority"] == "NONE" and hard
                for key in ("guard", "target", "actor", "action"):
                    if anchor := decision[key]:
                        assert text[anchor["span"]["start"]:anchor["span"]["end"]] == anchor["source"]
            else:
                assert not hard and not dispositions, text
            assert view["analysis"] is None
            assert not any(item["status"] == "USER_CONFIRMED" for item in view["claims"])
            view = await client.request("turn", {**bind(view), "text": "对。"})
            assert view["analysis"] is None
            assert not any(item["status"] == "USER_CONFIRMED" for item in view["claims"])
        results.append({"text": text, "expected_action": parts, "hard_sources": hard, "dispositions": dispositions})
        await client.request("end", bind(view))
    return results


async def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("model", type=Path)
    parser.add_argument("sha256")
    parser.add_argument("--baseline", action="store_true",
                        help="Use an archived host on PYTHONPATH for the authenticated baseline")
    args = parser.parse_args()
    results = {}
    transports = (authenticated_api,) if args.baseline else (authenticated_api, offline_cli)
    for transport in transports:
        async with transport(args.model.resolve(), args.sha256) as client:
            results[transport.__name__] = await replay(client, args.baseline)
    if not args.baseline:
        assert results["authenticated_api"] == results["offline_cli"]
    canonical = json.dumps(results, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    print(json.dumps({"sha256": hashlib.sha256(canonical.encode()).hexdigest(), **results},
                     ensure_ascii=False, sort_keys=True, indent=2))


if __name__ == "__main__":
    asyncio.run(main())
