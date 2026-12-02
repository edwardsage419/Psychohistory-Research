"""Verify mixed-unit elapsed durations and corrections in the native API and CLI."""

import argparse
import asyncio
from fractions import Fraction
from hashlib import sha256
import json
import operator
from pathlib import Path

from evaluate_v07_public import bind
from verify_v14_runtime import authenticated_api, offline_cli


GATE = "c028_interval_feasibility@1.0.0"
WAIT = ("我想在「方案甲」「方案乙」和「方案丙」之间选一个。"
        "方案甲：等待时长1.15分钟。方案乙：等待时长一分十秒。方案丙：等待时长七十一秒。"
        "等待时长必须超过七十秒。")
TRAVEL = ("我想在「青禾」和「墨竹」之间选一个。"
          "青禾：通勤时长六十八秒到一分十秒。墨竹：通勤时长1.15到1.2分钟。"
          "通勤时长必须少于七十一秒。通勤时长至少一分钟。")
COMPARISONS = {">": operator.gt, ">=": operator.ge, "<": operator.lt, "<=": operator.le}


async def confirm_all(client, view):
    assert view["analysis"] is None and all(c["status"] == "PROVISIONAL" for c in view["claims"])
    return await client.request("confirm", {**bind(view), "accept_context": True,
        "claim_ids": [c["id"] for c in view["claims"]], "option_ids": [o["id"] for o in view["options"]]})


def verify(view, bounds, intervals):
    [receipt] = [r for r in view["analysis"]["calculation_evidence"]["methods"] if r["method"] == GATE]
    published = view["state"]["constraints"]
    assert [(item["operator"], Fraction(item["threshold"])) for item in published] == bounds
    assert {item["unit"] for item in published} == {"秒"}
    verdicts = []
    expected_checks = {}
    for (low, high), option, result in zip(intervals, view["state"]["options"], view["analysis"]["feasibility"], strict=True):
        assert option["id"] == result["option_id"]
        checks = []
        for cutoff, (comparator, limit) in zip(published, bounds, strict=True):
            measure = option["measurements"][cutoff["id"]]
            assert (Fraction(measure["lower"]), Fraction(measure["upper"]), measure["unit"]) == (low, high, "秒")
            counts = sum(COMPARISONS[comparator](value, limit) for value in (low, high))
            status = ("CERTAIN_FAIL", "POSSIBLE", "CERTAIN_PASS")[counts]
            checks.append(status)
            expected_checks[(option["id"], cutoff["id"])] = status
        verdict = "REJECT" if "CERTAIN_FAIL" in checks else "UNRESOLVED" if "POSSIBLE" in checks else "ACCEPT"
        assert result["status"] == verdict
        verdicts.append(verdict)
    assert {(c["option_id"], c["constraint_id"]): c["status"] for c in receipt["checks"]} == expected_checks
    return {"verdicts": verdicts, "checks": receipt["checks"], "bounds": published}


async def replay(client):
    view = await confirm_all(client, await client.request("start", {"question": WAIT}))
    points = [(69, 69), (70, 70), (71, 71)]
    before = verify(view, [(">", 70)], points)
    [prior] = [c for c in view["claims"] if c["field"] == "duration_wait_min"]
    revisions = []
    for raw, native_value, native_unit, seconds in (
        ("等待下限改为1.15分钟。", "1.15", "minute", 69), ("等待下限改为七十一秒。", "71", "second", 71),
    ):
        view = await client.request("turn", {**bind(view), "text": raw})
        [change] = [c for c in view["claims"] if c["kind"] == "revision" and c["status"] == "PROVISIONAL"]
        assert view["analysis"] is None and change["prior_ids"] == [prior["id"]]
        assert (change["value"], change["unit"], change["source"], change["operator"]) == (
            native_value, native_unit, raw[:-1], ">",
        )
        view = await client.request("confirm", {**bind(view), "accept_context": True,
            "corrections": [{"claim_id": change["id"], "supersedes": prior["id"]}]})
        claims = {item["id"]: item for item in view["claims"]}
        assert claims[prior["id"]]["status"] == "SUPERSEDED" and claims[change["id"]]["supersedes"] == prior["id"]
        assert claims[change["id"]]["status"] == "USER_CONFIRMED"
        checked = verify(view, [(">", seconds)], points)
        assert [c["measurement_sha256"] for c in checked["checks"]] == [c["measurement_sha256"] for c in before["checks"]]
        assert {c["constraint_sha256"] for c in checked["checks"]}.isdisjoint(c["constraint_sha256"] for c in before["checks"])
        revisions.append(checked)
        prior = claims[change["id"]]
    await client.request("end", bind(view))

    view = await confirm_all(client, await client.request("start", {"question": TRAVEL}))
    travel = verify(view, [("<", 71), (">=", 60)], [(68, 70), (69, 72)])
    await client.request("end", bind(view))
    return {"wait": {"initial": before, "revisions": revisions}, "travel": travel}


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
    args = parser.parse_args()
    print(json.dumps(asyncio.run(native(args.model.resolve(), args.sha256)), ensure_ascii=False, sort_keys=True, indent=2))
