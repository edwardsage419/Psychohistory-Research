"""Replay described edits to confirmed open quantities in both native transports."""

import argparse
import asyncio
import hashlib
import json
from pathlib import Path

from evaluate_v07_public import bind
from verify_v14_runtime import authenticated_api, offline_cli


FAMILIES = {
    "time_conversion": {
        "property": "固化用时", "entities": ("朝露样本", "落霜样本"), "noun": "样本",
        "initial": ("一小时二十分钟", "一小时半"), "cue": "八十分钟", "correction": "七十分钟",
        "expected": ("70", "minute"), "wrong_cue": "七十分钟",
    },
    "mass_conversion": {
        "property": "截留质量", "entities": ("东渠滤芯", "南渠滤芯"), "noun": "滤芯",
        "initial": ("五百克", "七百克"), "cue": "零点五千克", "correction": "六百克",
        "expected": ("600", "gram"), "wrong_cue": "五百个",
    },
    "currency_identity": {
        "property": "密封件价", "entities": ("飞桐柜", "芦云柜"), "noun": "柜",
        "initial": ("五十美元", "四十美元"), "cue": "50美元", "correction": "六十美元",
        "expected": ("60", "USD"), "wrong_cue": "五十元",
    },
}


async def replay(client):
    results = {}
    for family, inputs in FAMILIES.items():
        field = inputs["property"]
        subject, peer = inputs["entities"]
        view = await client.request("start", {"question": "我想复核两个对象已记录的实测数据。"})
        originals = []
        for name, value in zip(inputs["entities"], inputs["initial"]):
            view = await client.request("turn", {**bind(view), "text": f"记录{name}的{field}为{value}。"})
            [candidate] = [claim for claim in view["claims"] if claim["subject"] == name]
            assert candidate["status"] == "PROVISIONAL"
            originals.append(candidate)
            view = await client.request("confirm", {**bind(view), "claim_ids": [candidate["id"]]})
        original, other = originals
        cue, noun, correction = (inputs[key] for key in ("cue", "noun", "correction"))
        direct = f"把{cue}的那{noun}的{field}改成{correction}。"
        preserved = 0
        for source in (f"如果复核通过，{direct}", f"同事说，{direct}",
                       f"把{inputs['wrong_cue']}的那{noun}的{field}改成{correction}。"):
            view = await client.request("turn", {**bind(view), "text": source})
            assert {claim["id"]: claim["status"] for claim in view["claims"]} == {
                original["id"]: "USER_CONFIRMED", other["id"]: "USER_CONFIRMED",
            }
            preserved += 1
        view = await client.request("turn", {**bind(view), "text": direct})
        [edit] = view["semantic"]["turns"][-1]["edits"]
        [draft] = [claim for claim in view["claims"] if claim["kind"] == "revision"]
        assert edit["prior_claim_ids"] == draft["prior_ids"] == [original["id"]]
        assert edit["prior_source_revision"] == original["source_revision"]
        description = edit["open_quantity_description"]
        assert description["authority"] == "NONE" and view["analysis"] is None
        assert [description[key]["source"] for key in ("entity", "property")] == [noun, field]
        assert description["earlier_amount"]["anchor"]["source"] == cue
        assert draft["status"] == "PROVISIONAL" and draft["subject"] == subject
        assert (draft["value"], draft["unit"]) == inputs["expected"]
        view = await client.request("turn", {**bind(view), "text": "对。"})
        claims = {claim["id"]: claim for claim in view["claims"]}
        assert claims[draft["id"]]["supersedes"] == original["id"]
        assert claims[original["id"]]["status"] == "SUPERSEDED"
        assert claims[other["id"]]["subject"] == peer and claims[other["id"]]["status"] == "USER_CONFIRMED"
        results[family] = {"description": description, "other_inputs_preserved": preserved,
                           "selected_entity": subject, "confirmed": list(inputs["expected"])}
        await client.request("end", bind(view))
    return results


async def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("model", type=Path)
    parser.add_argument("sha256")
    args = parser.parse_args()
    results = {}
    for transport in (authenticated_api, offline_cli):
        async with transport(args.model.resolve(), args.sha256) as client:
            results[transport.__name__] = await replay(client)
    assert results["authenticated_api"] == results["offline_cli"]
    canonical = json.dumps(results, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    print(json.dumps({"sha256": hashlib.sha256(canonical.encode()).hexdigest(), **results},
                     ensure_ascii=False, sort_keys=True, indent=2))


if __name__ == "__main__":
    asyncio.run(main())
