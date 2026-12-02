"""Measure event-clock frames separately from elapsed durations and unitless numbers."""

import argparse
import asyncio
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path

from diagnose_cg02_attribution import fixed_scores
from evaluate_v07_public import bind
from psychohistory.decision_parser_registry import RawTurn, _ground
from psychohistory.decision_structured_language import load_candidate
from verify_v14_runtime import authenticated_api, offline_cli


FIXTURE = Path(__file__).resolve().parents[1] / "data/cg02_civil_clock_frames.tsv"


def evaluate(model, fixture=FIXTURE):
    results = Counter()
    rows = []
    for line in fixture.read_text().splitlines():
        if line.startswith("#"):
            continue
        family, kind, reading, anchor, subject, metric, operator, guard, text = line.split("\t")
        predictions = _ground(text, model.parse(RawTurn(text, "civil-clock", 1, 0, 1)))
        clocks = [item for item in predictions if "civil_time" in item]
        expected = (kind, reading, anchor, subject, metric, operator, guard)

        def signature(candidate):
            parts = candidate["parts"]
            scopes = {item["kind"]: item["source"] for item in candidate["scopes"]}
            values = [parts.get(key, {}).get("source", "-") for key in ("quantity", "subject", "metric", "operator")]
            return (candidate["kind"], candidate["reading"], *values, scopes.get("guard", "-"))

        actual = [signature(item) for item in clocks]
        exact = actual == ([] if kind == "-" else [expected])
        results.update(total=1, exact=exact, positive=kind != "-", positive_exact=exact and kind != "-",
                       spurious_clock=bool(actual) and kind == "-")
        rows.append({"family": family, "text": text, "expected": expected, "actual": actual,
                     "exact": exact, "civil_times": [item["civil_time"] for item in clocks]})
    return {"fixture_sha256": sha256(fixture.read_bytes()).hexdigest(), "totals": results, "cases": rows}


def clocks_in(view, text):
    [receipt] = [item for item in view["semantic"]["turns"][-1]["alternative_parses"]
                 if item["key"] == "sequence_fusion_zh@0.15.10"]
    assert receipt["authority"] == "NONE" and receipt["status"] == "NEEDS_CONFIRMATION"
    clocks = [item for item in receipt["candidates"] if "civil_time" in item]
    for clock in clocks:
        assert clock["civil_time"]["calendar_resolution"] == "UNKNOWN"
        assert "exact_quantity" not in clock
        for anchor in (*clock["scopes"], *clock["parts"].values()):
            start, end = map(anchor["span"].get, ("start", "end"))
            assert text[start:end] == anchor["source"]
    return clocks


async def replay(client):
    cases = []
    for text, reading, times in (
        ("北门展厅的闭场时间真的到十点吗？", "question", ["10:00", "22:00"]),
        ("明天早上开馆时刻为七点半。等待时长为七十秒。", "direct", ["07:30"]),
        ("馆员称。备用入口的开放时间为晚上十二点半。", "reported", ["00:30"]),
    ):
        view = await client.request("start", {"question": text})
        [clock] = clocks_in(view, text)
        assert clock["reading"] == reading and clock["civil_time"]["local_times"] == times
        assert view["analysis"] is None and not view["state"]["constraints"]
        assert all(item["status"] != "USER_CONFIRMED" for item in view["claims"])
        cases.append(clock)
        await client.request("end", bind(view))

    question = ("我想在「方案甲」和「方案乙」之间选一个。方案甲费用为二百元。方案乙费用为三百元。"
                "预算不能超过二百五十元。")
    original = await client.request("start", {"question": question})
    note = "展台的开放时间为下午三点半。"
    view = await client.request("turn", {**bind(original), "text": note})
    [clock] = clocks_in(view, note)
    assert clock["civil_time"]["local_times"] == ["15:30"]
    assert {item["id"] for item in original["claims"]} == {item["id"] for item in view["claims"]}
    view = await client.request("confirm", {**bind(view), "accept_context": True,
        "claim_ids": [item["id"] for item in view["claims"]], "option_ids": [item["id"] for item in view["options"]]})
    verdicts = [item["status"] for item in view["analysis"]["feasibility"]]
    assert verdicts == ["ACCEPT", "REJECT"]
    assert [(item["id"], item["threshold"]) for item in view["state"]["constraints"]] == [("talk-cost_max", "250")]
    await client.request("end", bind(view))
    return {"clock_cases": cases, "parallel_budget": verdicts}


async def native(model, digest):
    receipts = {}
    for transport in (authenticated_api, offline_cli):
        async with transport(model, digest) as client:
            receipts[transport.__name__] = await replay(client)
    assert receipts["authenticated_api"] == receipts["offline_cli"]
    encoded = json.dumps(receipts, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()
    return {"sha256": sha256(encoded).hexdigest(), **receipts}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("model", type=Path)
    parser.add_argument("sha256")
    parser.add_argument("--fixed", action="store_true")
    parser.add_argument("--native", action="store_true")
    args = parser.parse_args()
    path = args.model.resolve()
    result = evaluate(load_candidate(path, args.sha256))
    if args.fixed:
        result["fixed"] = fixed_scores(path, args.sha256)
    if args.native:
        result["native"] = asyncio.run(native(path, args.sha256))
    print(json.dumps(result, ensure_ascii=False, indent=2))
