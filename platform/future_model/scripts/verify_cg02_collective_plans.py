"""Recompute source-traced collective plans over authenticated API and offline CLI."""

import argparse
import asyncio
from fractions import Fraction
from hashlib import sha256
import json
from pathlib import Path
from unittest.mock import patch

from evaluate_v07_public import bind
from verify_cg02_native_duration import confirm_all
from verify_cg02_resource_pools import OPTIONS, ConversationHub, verify, with_fixed_clock
import verify_v14_runtime as transports


LEAVE = ("两家老人要照顾。本月我只有十天假。" + OPTIONS
         + "方案甲本月每家预留四天假。方案乙本月每家预留六天假。")
MATERIAL = ("两处展厅要布置。本周我只有两公斤木料。" + OPTIONS
            + "方案甲本周每处分配六百克木料。方案乙本周每处分配1.1公斤木料。")
MONTH = "2026-12-01/2027-01-01"
WEEK = "2026-11-30/2026-12-07"


def distribution_proofs(view, raw, expected):
    proofs = []
    for item in view["claims"]:
        if item["kind"] != "resource_demand" or item["status"] != "USER_CONFIRMED":
            continue
        details = item["metadata"]["distribution"]
        count, per_recipient = expected[item["subject"]]
        assert (details["count"], Fraction(details["per_recipient"])) == (count, per_recipient)
        assert Fraction(item["value"]) == count * per_recipient
        assert details["group"]["revision"] == item["source_revision"]
        assert details["group"]["raw_sha256"] == sha256(raw.encode()).hexdigest()
        for anchor in (details["count_anchor"], details["quantity"], details["group"]["anchor"]):
            span = anchor["span"]
            assert anchor["source"] == raw[span["start"]:span["end"]]
        proofs.append({"subject": item["subject"], "value": item["value"], **details})
    assert {item["subject"] for item in proofs} == expected.keys()
    return proofs


async def replay(client):
    view = await confirm_all(client, await client.request("start", {"question": LEAVE}))
    initial = verify(view, MONTH, "day", 10, [(8, 8), (12, 12)])
    initial["distribution"] = distribution_proofs(view, LEAVE, {"方案甲": (2, 4), "方案乙": (2, 6)})
    prior = {item["subject"]: item for item in view["claims"] if item["kind"] == "resource_demand"}
    update = await client.request("turn", {**bind(view), "text": "方案甲本月每家预留六天假。"})
    view = await client.request("confirm", {**bind(update), "accept_context": True})
    one_pending = verify(view, MONTH, "day", 10, [None, (12, 12)])

    update = await client.request("turn", {**bind(view), "text": "三家老人要照顾。"})
    view = await client.request("confirm", {**bind(update), "accept_context": True})
    both_pending = verify(view, MONTH, "day", 10, [None, None])
    raw = LEAVE.replace("两家老人", "三家老人", 1)
    update = await client.request("turn", {**bind(view), "text": raw})
    changed = [item for item in update["claims"] if item["kind"] == "resource_demand" and item["status"] == "PROVISIONAL"]
    assert len(changed) == 2 and update["analysis"] is None
    corrections = [{"claim_id": item["id"], "supersedes": prior[item["subject"]]["id"]} for item in changed]
    view = await client.request("confirm", {**bind(update), "accept_context": True, "corrections": corrections,
        "claim_ids": [item["id"] for item in update["claims"]
                      if item["kind"] == "resource_capacity" and item["status"] == "PROVISIONAL"]})
    corrected = verify(view, MONTH, "day", 10, [(12, 12), (18, 18)])
    corrected["distribution"] = distribution_proofs(view, raw, {"方案甲": (3, 4), "方案乙": (3, 6)})
    ends = {item["id"]: item for item in view["claims"]}
    assert all(ends[row["supersedes"]]["status"] == "SUPERSEDED"
               and ends[row["claim_id"]]["supersedes"] == row["supersedes"] for row in corrections)
    await client.request("end", bind(view))

    view = await confirm_all(client, await client.request("start", {"question": MATERIAL}))
    material = verify(view, WEEK, "gram", 2000, [(1200, 1200), (2200, 2200)])
    material["distribution"] = distribution_proofs(view, MATERIAL, {"方案甲": (2, 600), "方案乙": (2, 1100)})
    await client.request("end", bind(view))

    mismatch = LEAVE.replace("方案甲本月", "方案甲本周")
    view = await confirm_all(client, await client.request("start", {"question": mismatch}))
    mismatched_period = verify(view, MONTH, "day", 10, [None, (12, 12)])
    await client.request("end", bind(view))
    return {"leave": initial, "changed_option_pending": one_pending, "changed_group_pending": both_pending,
            "corrected": corrected, "material": material, "mismatched_period": mismatched_period}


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
