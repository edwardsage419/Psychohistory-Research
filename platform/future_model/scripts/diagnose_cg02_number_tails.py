"""Measure exact dimensional quantity anchors across ordinary author expressions."""

import argparse
import asyncio
from collections import Counter
from decimal import Decimal
from hashlib import sha256
import json
from pathlib import Path

from psychohistory.decision_language import interpret
from psychohistory.decision_parser_registry import RawTurn, _ground
from psychohistory.decision_structured_language import load_candidate


FIXTURE = Path(__file__).resolve().parents[1] / "data" / "cg02_quantity_end_composition.tsv"


def diagnose(model, fixture):
    details = []
    totals = {}
    for line in fixture.read_text().splitlines():
        if line.startswith("#"):
            continue
        family, source, low, high, unit, text = line.split("\t", 5)
        digest = sha256(text.encode()).hexdigest()
        parsed = interpret(text, compose=True, raw_sha256=digest)
        semantic = parsed["semantic"]
        readings = [frame["quantity_expression"] for frame in semantic["frames"] if frame.get("quantity_expression")]
        known = [(item["anchor"]["source"], item["lower"], item["upper"], item["unit"]) for item in readings]
        for item in readings:
            anchor = item["anchor"]
            start, end = (anchor["span"][key] for key in ("start", "end"))
            assert text[start:end] == anchor["source"] and item["authority"] == "NONE"
        unqualified = [item["source"] for item in semantic["candidates"]
                       if item["kind"] == "quantity" and item.get("reading") == "UNQUALIFIED_UNIT_TAIL"]
        host_match = (known == [(source, low, high, unit)] if unit != "-"
                      else not known and unqualified == [source] and not parsed["claims"])
        proposals = _ground(text, model.parse(RawTurn(text, "cg02-quantity-ends", 1, 1, 0)))
        model_readings = [(proposal["parts"]["quantity"]["source"], proposal["reading"], proposal["kind"])
                          for proposal in proposals]
        model_match = any(item[0] == source and (unit != "-" or item[1:] == ("unknown", "none"))
                          for item in model_readings)
        totals.setdefault(family, Counter()).update({"cases": 1, "host_exact": host_match,
                                                    "model_exact_scope": model_match})
        details.append({"family": family, "text": text, "expected": [source, low, high, unit],
                        "host": known, "unknown_tail": unqualified, "model": model_readings})
    return {"fixture_sha256": sha256(fixture.read_bytes()).hexdigest(), "counts": totals, "details": details}


CASES = (
    ("运输距离", "transport_distance_max", ("1.1米", "1.3米"), ("1.1", "1.3"),
     "一米二", "一米四", ("1.2", "1.4"), "meter"),
    ("包裹重量", "parcel_mass_max", ("1400克", "1650克"), ("1400", "1650"),
     "一公斤六", "一公斤七", ("1600", "1700"), "gram"),
)


def verify_screening(view, field, unit, observed, bound):
    key = f"talk-{field}"
    [constraint] = [item for item in view["state"]["constraints"] if item["id"] == key]
    display_unit = {"meter": "米", "gram": "克"}[unit]
    assert constraint["unit"] == display_unit and constraint["threshold"] == bound and constraint["operator"] == "<="
    values = [item["measurements"][key]["lower"] for item in view["state"]["options"]]
    assert values == list(observed)
    verdicts = [item["status"] for item in view["analysis"]["feasibility"]]
    assert verdicts == ["ACCEPT" if Decimal(value) <= Decimal(bound) else "REJECT" for value in observed]
    return {"bound": bound, "unit": unit, "observed": values, "verdicts": verdicts}


async def native_replay(path, digest):
    from evaluate_v07_public import bind
    from verify_v14_runtime import authenticated_api, offline_cli

    receipts = {}
    for transport in (authenticated_api, offline_cli):
        results = {}
        async with transport(path, digest) as client:
            for metric, field, input_values, values, initial, revised, limits, unit in CASES:
                text = ("我想在「方案甲」和「方案乙」之间选一个。"
                        f"方案甲：{metric}{input_values[0]}。方案乙：{metric}{input_values[1]}。{metric}不能超过{initial}。")
                view = await client.request("start", {"question": text})
                [original] = [item for item in view["claims"] if item["field"] == field]
                assert original["unit"] == unit and original["status"] == "PROVISIONAL" and view["analysis"] is None
                [entry] = [item for item in view["semantic"]["turns"][-1]["alternative_parses"]
                           if item["key"] == "sequence_fusion_zh@0.15.5"]
                [reading] = [item for item in entry["candidates"] if item["parts"]["quantity"]["source"] == initial]
                assert entry["authority"] == "NONE" and reading["kind"] == "upper_inclusive"
                view = await client.request("confirm", {**bind(view), "accept_context": True,
                    "claim_ids": [item["id"] for item in view["claims"]], "option_ids": [item["id"] for item in view["options"]]})
                before = verify_screening(view, field, unit, values, limits[0])
                malformed = "1.0米2" if unit == "meter" else "1.0公斤6"
                view = await client.request("turn", {**bind(view), "text": f"{metric}上限改为{malformed}。"})
                assert view["analysis"] is None and not any(item["kind"] == "revision" for item in view["claims"])
                [invalid_edit] = view["semantic"]["turns"][-1]["edits"]
                assert invalid_edit["unresolved_value_prior"]["claim_id"] == original["id"]
                punctuation = "." if unit == "meter" else "。"
                view = await client.request("turn", {**bind(view), "text": f"{metric}上限改为{revised}{punctuation}"})
                assert view["analysis"] is None
                [update] = [item for item in view["claims"] if item["kind"] == "revision" and item["status"] == "PROVISIONAL"]
                assert update["prior_ids"] == [original["id"]] and revised in update["source"]
                view = await client.request("confirm", {**bind(view), "accept_context": True,
                    "corrections": [{"claim_id": update["id"], "supersedes": original["id"]}]})
                after = verify_screening(view, field, unit, values, limits[1])
                view = await client.request("withdraw_evidence", {**bind(view), "claim_ids": [update["id"]],
                                                                  "confirmed": True})
                assert all(item["id"] != f"talk-{field}" for item in view["state"]["constraints"])
                confirmed_states = {item["id"]: item["status"] for item in view["claims"]}
                assert confirmed_states[original["id"]] == "SUPERSEDED" and confirmed_states[update["id"]] == "WITHDRAWN"
                results[field] = {"initial": before, "unqualified_edit": "HELD_FOR_VALUE", "revised": after,
                                  "after_withdrawal": "NO_ACTIVE_BOUND"}
                await client.request("end", bind(view))
        receipts[transport.__name__] = results
    assert receipts["authenticated_api"] == receipts["offline_cli"]
    serialized = json.dumps(receipts, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return {"sha256": sha256(serialized.encode()).hexdigest(), **receipts}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("model", type=Path)
    parser.add_argument("sha256")
    parser.add_argument("--native", action="store_true")
    parser.add_argument("--fixture", type=Path, default=FIXTURE)
    args = parser.parse_args()
    result = diagnose(load_candidate(args.model.resolve(), args.sha256), args.fixture)
    if args.native:
        result["native"] = asyncio.run(native_replay(args.model.resolve(), args.sha256))
    print(json.dumps(result, ensure_ascii=False, sort_keys=True, indent=2))
