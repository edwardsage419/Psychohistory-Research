"""Replay scoped capacity, exact demand and source revisions through API and offline CLI."""

import argparse
import asyncio
from datetime import UTC, datetime
from fractions import Fraction
from hashlib import sha256
import json
from pathlib import Path
from unittest.mock import patch

from evaluate_v07_public import bind
from psychohistory.decision_conversation import ConversationHub
from verify_cg02_native_duration import confirm_all
import verify_v14_runtime as transports


NOW = datetime(2026, 12, 2, tzinfo=UTC)
OPTIONS = "我想在「方案甲」和「方案乙」之间选一个。"
LEAVE = OPTIONS + "本月我只有三天年假。方案甲本月要用两天年假。方案乙本月要用四天年假。"
MATERIAL = OPTIONS + "本周我只有两公斤木料。方案甲本周需要五百克木料。方案乙本周需要两公斤到三公斤木料。"
GATE = "c028_interval_feasibility@1.0.0"


def with_fixed_clock(constructor):
    def build(*args, **kwargs):
        return constructor(*args, **{**kwargs, "clock": lambda: NOW})
    return build


def verify(view, horizon, unit, threshold, quantities):
    [limit] = view["state"]["constraints"]
    assert (limit["horizon"], limit["unit"], limit["operator"], Fraction(limit["threshold"])) == (
        horizon, unit, "<=", threshold,
    )
    [receipt] = [item for item in view["analysis"]["calculation_evidence"]["methods"] if item["method"] == GATE]
    outcomes = []
    for option, supplied, check in zip(view["state"]["options"], quantities, receipt["checks"], strict=True):
        measured = option["measurements"].get(limit["id"])
        assert option["id"] == check["option_id"] and limit["id"] == check["constraint_id"]
        if supplied is None:
            assert measured is None
            expected = "UNKNOWN"
        else:
            lower, upper = supplied
            assert (Fraction(measured["lower"]), Fraction(measured["upper"])) == (lower, upper)
            assert (measured["horizon"], measured["unit"]) == (horizon, unit)
            expected = "CERTAIN_PASS" if upper <= threshold else "CERTAIN_FAIL" if lower > threshold else "POSSIBLE"
        assert check["status"] == expected
        outcomes.append(expected)
    return {"constraint": limit, "outcomes": outcomes,
            "measurements": [option["measurements"].get(limit["id"]) for option in view["state"]["options"]]}


async def replay(client):
    month = "2026-12-01/2027-01-01"
    week = "2026-11-30/2026-12-07"
    view = await confirm_all(client, await client.request("start", {"question": LEAVE}))
    initial = verify(view, month, "day", 3, [(2, 2), (4, 4)])
    [old] = [row for row in view["claims"] if row["subject"] == "方案乙"]
    raw = "方案乙本月要用两天年假。"
    draft = await client.request("turn", {**bind(view), "text": raw})
    [replacement] = [row for row in draft["claims"] if row["status"] == "PROVISIONAL"]
    assert replacement["prior_ids"] == [old["id"]] and draft["analysis"] is None
    draft = await client.request("confirm", {**bind(draft), "accept_context": True})
    pending = verify(draft, month, "day", 3, [(2, 2), None])
    view = await client.request("confirm", {**bind(draft),
        "corrections": [{"claim_id": replacement["id"], "supersedes": old["id"]}]})
    corrected = verify(view, month, "day", 3, [(2, 2), (2, 2)])
    assert next(row for row in view["claims"] if row["id"] == old["id"])["status"] == "SUPERSEDED"
    [cap] = [row for row in view["claims"] if row["kind"] == "resource_capacity"]
    hold = await client.request("turn", {**bind(view), "text": "我撤回刚才的年假额度。"})
    [edit] = hold["semantic"]["turns"][-1]["edits"]
    assert edit["prior_claim_ids"] == [cap["id"]] and hold["analysis"] is None
    hold = await client.request("confirm", {**bind(hold), "accept_context": True})
    assert hold["analysis"] is None
    view = await client.request("withdraw_evidence", {**bind(hold), "claim_ids": [cap["id"]], "confirmed": True})
    assert not view["state"]["constraints"]
    assert next(row for row in view["claims"] if row["id"] == cap["id"])["status"] == "WITHDRAWN"
    await client.request("end", bind(view))

    supply = await client.request("start", {"question": OPTIONS + "本月我只有三天年假。"})
    assert not supply["claims"] and supply["analysis"] is None
    view = await client.request("turn", {**bind(supply), "text": "方案甲本月要用两天年假。方案乙本月要用四天年假。"})
    assert [row["source_revision"] for row in view["claims"]] == [supply["revision"], view["revision"], view["revision"]]
    view = await confirm_all(client, view)
    adjacent = verify(view, month, "day", 3, [(2, 2), (4, 4)])
    await client.request("end", bind(view))

    view = await confirm_all(client, await client.request("start", {"question": MATERIAL}))
    material = verify(view, week, "gram", 2000, [(500, 500), (2000, 3000)])
    await client.request("end", bind(view))

    mismatch = LEAVE.replace("方案甲本月", "方案甲本周")
    view = await confirm_all(client, await client.request("start", {"question": mismatch}))
    mismatch_result = verify(view, month, "day", 3, [None, (4, 4)])
    await client.request("end", bind(view))
    return {"leave": initial, "pending_correction": pending, "corrected": corrected, "withdrawn": True,
            "adjacent": adjacent, "material": material, "mismatched_period": mismatch_result}


async def native(model, digest):
    with patch.object(ConversationHub, "__init__", with_fixed_clock(ConversationHub.__init__)):
        async with transports.authenticated_api(model, digest) as client:
            api = await replay(client)
    fixture = (
        'sys.path.insert(0, "scripts")\n'
        'from verify_cg02_resource_pools import ConversationHub, with_fixed_clock\n'
        'ConversationHub.__init__ = with_fixed_clock(ConversationHub.__init__)\n'
    )
    bootstrap = transports.OFFLINE_BOOTSTRAP.replace("runpy.run_module", fixture + "runpy.run_module", 1)
    with patch.object(transports, "OFFLINE_BOOTSTRAP", bootstrap):
        async with transports.offline_cli(model, digest) as client:
            offline = await replay(client)
    assert api == offline
    result = {"authenticated_api": api, "offline_cli": offline}
    encoded = json.dumps(result, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()
    return {**result, "sha256": sha256(encoded).hexdigest()}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("model", type=Path)
    parser.add_argument("sha256")
    args = parser.parse_args()
    print(json.dumps(asyncio.run(native(args.model.resolve(), args.sha256)), ensure_ascii=False, sort_keys=True, indent=2))
