"""Replay an exact named-quantity interval review through authenticated API and offline CLI."""

import argparse
import asyncio
from fractions import Fraction
from hashlib import sha256
import json
from pathlib import Path

from evaluate_v07_public import bind
from verify_cr12_budget_edit_transport import assert_rejected
from verify_v14_runtime import authenticated_api, offline_cli


CASES = (
    ("mass", "黄仓的包裹重量必须低于30。", "黄仓的包裹重量的计量单位为公斤。",
     "gram", "29999.999999", "30000", "POSSIBLE", Fraction(30000)),
    ("time", "蓝厅的单次时长必须低于7。", "蓝厅的单次时长的计量单位为秒。",
     "minute", "0.116666666666", "0.116666666667", "POSSIBLE", Fraction(7, 60)),
    ("length", "园区的运输距离至少120。", "园区的运输距离单位为公里。",
     "meter", "120000", "120100", "CERTAIN_PASS", Fraction(120000)),
    ("money", "灯架维修费用每月最高二百。", "灯架维修费用的币种是港元。",
     "HKD", "200.01", "201", "CERTAIN_FAIL", Fraction(200)),
)
SHORT_SCALAR_CASES = (
    ("mass", "方案二的包裹重量最多二。", "方案二的包裹重量的计量单位为公斤。",
     "gram", "1999", "2000", "CERTAIN_PASS", Fraction(2000)),
    ("time", "蓝厅的单次时长必须低于七。", "蓝厅的单次时长的计量单位为秒。",
     "minute", "0.116666666666", "0.116666666667", "POSSIBLE", Fraction(7, 60)),
    ("length", "园边的运输距离至少九。", "园边的运输距离的计量单位为米。",
     "meter", "8", "8.5", "CERTAIN_FAIL", Fraction(9)),
    ("money", "灯架维修费用每月最高一。", "灯架维修费用的币种是港元。",
     "HKD", "1", "1", "CERTAIN_PASS", Fraction(1)),
)
CHECK = "evaluate_named_unit_bound"


def verify_sources(source, original, declaration):
    for role, text in (("original", original), ("declaration", declaration)):
        turn = source[role]
        digest = sha256(text.encode()).hexdigest()
        assert turn["raw_sha256"] == digest
        for anchor in (value for value in turn.values() if isinstance(value, dict)):
            start, end = (anchor["span"][key] for key in ("start", "end"))
            assert text[start:end] == anchor["source"]
            assert anchor["id"] == sha256(f"{digest}:{start}:{end}".encode()).hexdigest()[:24]


def select_bound(source):
    return {f"{role}_{key}": item for role in ("original", "declaration") for key, item in (
        ("anchor_id", source[role]["anchor"]["id"]), ("revision", source[role]["revision"]),
    )}


async def replay(client, cases):
    receipts = {}
    for name, original, declaration, unit, low, high, expected, threshold in cases:
        view = await client.request("start", {"question": original})
        view = await client.request("turn", {**bind(view), "text": declaration})
        source = view["semantic"]["turns"][-1].get("named_unit_review")
        assert source, name
        verify_sources(source, original, declaration)
        observation = {"target": source["original"]["target"]["source"], "kind": "fact", "source": "声明的实测记录",
                       "unit": unit, "lower": low, "upper": high, "horizon": source["period"]}
        request = {"observation": observation, **select_bound(source)}
        await assert_rejected(client, CHECK, view, http_status=403, **request)
        request["confirmed"] = True
        result = await client.request(CHECK, {**bind(view), **request})
        assert result["status"] == expected and result["source"] == source
        assert result["authority"] == "NONE" and result["admission"] == "NOT_ADMITTED"
        assert result["method_id"] == "c028_interval_feasibility"
        calculation = result["calculation"]
        # All supplied observations in these cases use the calculation's basis.
        for key, number in (("threshold", threshold), ("lower", Fraction(low)), ("upper", Fraction(high))):
            assert Fraction(*map(int, calculation[key])) == number
        assert calculation["comparison"] == source["comparison"] and calculation["unit"] == unit
        controls = {"kind": "estimate", "target": "另一个属性", "horizon": "week",
                    "unit": "USD" if name == "money" else "item"}
        for key, wrong in controls.items():
            rejection = await client.request(CHECK, {**bind(view), **request, "observation": {**observation, key: wrong}})
            assert rejection["status"] == "UNKNOWN" and rejection["calculation"] is None
        latest = await client.request("turn", {**bind(view), "text": "暂时搁置该项。"})
        await assert_rejected(client, CHECK, latest, http_status=422, **request)
        assert latest["analysis"] is None and not latest["state"]["confirmed"]
        await client.request("end", bind(latest))
        receipts[name] = {key: value for key, value in result.items()
                          if key not in ("session_id", "session_instance", "dependency_sha256")}
    return receipts


async def replay_comparison(client):
    prior = ("蓝厅的单次时长最多七。", "蓝厅的单次时长的计量单位为分钟。")
    current = ("蓝厅的单次时长最多三百。", "蓝厅的单次时长的计量单位为秒。")
    view = await client.request("start", {"question": prior[0]})
    view = await client.request("turn", {**bind(view), "text": prior[1]})
    earlier = view["semantic"]["turns"][-1]["named_unit_review"]
    for text in current:
        view = await client.request("turn", {**bind(view), "text": text})
    latest = view["semantic"]["turns"][-1]["named_unit_review"]
    verify_sources(earlier, *prior)
    verify_sources(latest, *current)
    operation = "compare_named_unit_bounds"
    observation = {"target": "蓝厅的单次时长", "kind": "fact", "source": "场次计时记录",
                   "unit": "second", "lower": 361, "upper": 361, "horizon": "event"}
    request = {"prior": select_bound(earlier), "current": select_bound(latest), "observation": observation}
    await assert_rejected(client, operation, view, http_status=403, **request)
    request["confirmed"] = True
    result = await client.request(operation, {**bind(view), **request})
    assert result["status"] == "RECOMPUTED" and result["authority"] == "NONE" and result["outcome_changed"] is True
    assert result["prior"]["status"] == "CERTAIN_PASS" and result["current"]["status"] == "CERTAIN_FAIL"
    for role, threshold, proof in (("prior", Fraction(7), earlier), ("current", Fraction(300, 60), latest)):
        calculation = result[role]["calculation"]
        assert result[role]["source"] == proof
        assert Fraction(*map(int, calculation["threshold"])) == threshold
        assert Fraction(*map(int, calculation["lower"])) == Fraction(361, 60)
    wrong = await client.request(operation, {**bind(view), **request, "observation": {**observation, "horizon": "week"}})
    assert wrong["status"] == "UNKNOWN" and wrong["outcome_changed"] is None
    await assert_rejected(client, operation, view, http_status=422, **{**request, "prior": select_bound(latest)})
    changed = await client.request("turn", {**bind(view), "text": "暂时搁置该项。"})
    assert changed["analysis"] is None and not changed["state"]["confirmed"]
    await assert_rejected(client, operation, changed, http_status=422, **request)
    await client.request("end", bind(changed))
    return {key: value for key, value in result.items() if key not in ("session_id", "session_instance", "dependency_sha256")}


async def native(model, digest, *, cases=CASES, compare=False):
    receipts = {}
    for transport in (authenticated_api, offline_cli):
        async with transport(model, digest) as client:
            receipts[transport.__name__] = await replay(client, cases)
            if compare:
                receipts[transport.__name__]["comparison"] = await replay_comparison(client)
    assert receipts["authenticated_api"] == receipts["offline_cli"]
    canonical = json.dumps(receipts, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()
    return {**receipts, "sha256": sha256(canonical).hexdigest()}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("model", type=Path)
    parser.add_argument("sha256")
    parser.add_argument("--short-scalars", action="store_true")
    parser.add_argument("--compare", action="store_true")
    args = parser.parse_args()
    result = asyncio.run(native(args.model.resolve(), args.sha256,
                                cases=SHORT_SCALAR_CASES if args.short_scalars else CASES, compare=args.compare))
    print(json.dumps(result, ensure_ascii=False, sort_keys=True, indent=2))
