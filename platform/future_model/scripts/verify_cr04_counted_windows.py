"""Verify descriptive windows from fixed L02 and L15 through the two native hosts."""

import argparse
import asyncio
import json
from pathlib import Path

from evaluate_v07_public import CORPORA, bind, load_corpus
from verify_cr12_budget_edit_transport import assert_rejected
from verify_v14_runtime import authenticated_api, offline_cli


KEY = "counted_window_candidates"
HOURS_COMPARISON = "我想在「A」和「B」之间选一个。A每周工作8小时。B每周工作12小时。"


def episodes():
    return {row["id"]: [item["text"] for item in row["turns"]]
            for source in CORPORA for row in load_corpus(*source) if row["id"] in {"L02", "L15"}}


async def replay(client, cases, *, followup=False, confirmed_withdrawal=False):
    study = await client.request("start", {"question": cases["L15"][0]})
    [finite] = study["semantic"]["turns"][-1][KEY]
    assert (finite["period"], finite["unit"], finite["value"], finite["reading"]) == ("4weeks", "hour", "10", "UNANCHORED_WINDOW")
    assert finite["calendar_anchor"] is None and finite["authority"] == "NONE" and study["analysis"] is None
    explicit = await client.request("turn", {**bind(study), "text": "未来四周最多十小时。"})
    assert KEY not in explicit["semantic"]["turns"][-1]
    assert any(item.get("period_scope", {}).get("kind") == "RELATIVE_WINDOW"
               for item in explicit["semantic"]["turns"][-1]["candidates"])
    await client.request("end", bind(explicit))

    original = await client.request("start", {"question": cases["L02"][0]})
    revised = await client.request("turn", {**bind(original), "text": cases["L02"][1]})
    [rejected] = revised["semantic"]["turns"][-1][KEY]
    assert (rejected["subject"], rejected["period"], rejected["reading"]) == ("A", "year", "REJECTED_BOUND")
    assert rejected["authority"] == "NONE" and revised["analysis"] is None
    assert revised["claims"] == original["claims"]
    await client.request("end", bind(revised))

    comparison = {}
    for label, source in (("finite", "四周内最多十小时。"), ("rejected", "四周内最多十小时也不行。"),
                          ("weekly", "每周最多十小时。")):
        started = await client.request("start", {"question": HOURS_COMPARISON})
        row = await client.request("turn", {**bind(started), "text": source})
        result = await client.request("confirm", {**bind(row), "accept_context": True,
            "claim_ids": [item["id"] for item in row["claims"]], "option_ids": [item["id"] for item in row["options"]]})
        if label == "weekly":
            comparison[label] = {item["label"]: item["status"] for item in result["analysis"]["feasibility"]}
            assert comparison[label] == {"A": "ACCEPT", "B": "REJECT"}
        else:
            assert result["analysis"] is None
            assert not any(item["field"] in {"hours_min", "hours_max"} for item in result["claims"])
            [obligation] = result["semantic"]["blocking_obligations"]
            assert obligation["source"] == source.rstrip("。")
            comparison[label] = obligation["reason"]
        await client.request("end", bind(result))
    outcome = {"unanchored_window": finite, "rejected_bound": rejected, "explicit_native_scope_retained": True,
               "weekly_math_controls": comparison}
    if followup:
        outcome["weekly_followup"] = await verify_followup(client)
    if confirmed_withdrawal:
        outcome["confirmed_weekly_withdrawal"] = await verify_confirmed_withdrawal(client)
    return outcome


async def verify_followup(client):
    outcomes = {}
    for name, change in (("EXAMPLE", "这只是个例子。"), ("REJECTED", "这也不行。")):
        started = await client.request("start", {"question": HOURS_COMPARISON})
        old = await client.request("turn", {**bind(started), "text": "每周最多十小时。"})
        [claim] = [item for item in old["claims"] if item["field"] == "hours_max"]
        after = await client.request("turn", {**bind(old), "text": change})
        result = after["semantic"]["turns"][-1]["weekly_limit_disposition"]
        assert result["kind"] == name and result["prior"]["claim_id"] == claim["id"] and result["authority"] == "NONE"
        assert not after["semantic"]["blocking_obligations"] and after["analysis"] is None
        await assert_rejected(client, "confirm", after, http_status=422, claim_ids=[claim["id"]])
        checked = await client.request("confirm", {**bind(after), "accept_context": True,
            "claim_ids": [item["id"] for item in after["claims"] if item["status"] == "PROVISIONAL"],
            "option_ids": [item["id"] for item in after["options"]]})
        outcomes[name] = {item["label"]: item["status"] for item in checked["analysis"]["feasibility"]}
        assert outcomes[name] == {"A": "ACCEPT", "B": "ACCEPT"}
        restated = await client.request("turn", {**bind(checked), "text": "每周最多十小时。"})
        assert restated["semantic"]["blocking_obligations"]
        [renewed] = [item for item in restated["claims"] if item["field"] == "hours_max" and item["status"] == "PROVISIONAL"]
        assert renewed["id"] != claim["id"]
        await client.request("end", bind(restated))
    return {"feasibility_after_context_confirmation": outcomes, "rejected_claim_cannot_be_reconfirmed": True,
            "restatement_has_own_claim": True}


async def verify_confirmed_withdrawal(client):
    states = {}
    for name, change in (("EXAMPLE", "这只是个例子。"), ("REJECTED", "这也不行。")):
        started = await client.request("start", {"question": HOURS_COMPARISON})
        old = await client.request("turn", {**bind(started), "text": "每周最多十小时。"})
        confirmed = await client.request("confirm", {**bind(old), "accept_context": True,
            "claim_ids": [item["id"] for item in old["claims"]], "option_ids": [item["id"] for item in old["options"]]})
        assert {item["label"]: item["status"] for item in confirmed["analysis"]["feasibility"]} == {"A": "ACCEPT", "B": "REJECT"}
        [claim] = [item for item in confirmed["claims"] if item["field"] == "hours_max"]
        after = await client.request("turn", {**bind(confirmed), "text": change})
        review = after["semantic"]["turns"][-1]["weekly_limit_withdrawal_review"]
        assert review["prior"]["claim_id"] == claim["id"] and review["kind"] == name
        assert after["analysis"] is None
        ack = await client.request("turn", {**bind(after), "text": "对。"})
        accepted = await client.request("confirm", {**bind(ack), "accept_context": True})
        assert accepted["analysis"] is None and accepted["semantic"]["blocking_obligations"][0]["reason"] == "VERIFY_REVISION"
        await assert_rejected(client, "withdraw_evidence", accepted, http_status=403, claim_ids=[claim["id"]])
        await assert_rejected(client, "withdraw_evidence", after, http_status=422, claim_ids=[claim["id"]], confirmed=True)
        cleared = await client.request("withdraw_evidence", {**bind(accepted), "claim_ids": [claim["id"]], "confirmed": True})
        states[name] = {item["label"]: item["status"] for item in cleared["analysis"]["feasibility"]}
        assert states[name] == {"A": "ACCEPT", "B": "ACCEPT"}
        assert {item["id"]: item["status"] for item in cleared["claims"]}[claim["id"]] == "WITHDRAWN"
        await client.request("end", bind(cleared))

    started = await client.request("start", {"question": HOURS_COMPARISON})
    original = await client.request("turn", {**bind(started), "text": "每周最多十小时。"})
    accepted = await client.request("confirm", {**bind(original), "accept_context": True,
        "claim_ids": [item["id"] for item in original["claims"]], "option_ids": [item["id"] for item in original["options"]]})
    [claim] = [item for item in accepted["claims"] if item["field"] == "hours_max"]
    independent = await client.request("turn", {**bind(accepted), "text": "我更在意节省费用。"})
    repeated = await client.request("turn", {**bind(independent), "text": "每周最多十小时。"})
    disputed = await client.request("turn", {**bind(repeated), "text": "这也不行。"})
    assert disputed["semantic"]["turns"][-1]["weekly_limit_withdrawal_review"]["prior"]["repeated_revisions"] == [original["revision"]]
    restated = await client.request("turn", {**bind(disputed), "text": "每周最多十小时。"})
    proposal = await client.request("turn", {**bind(restated), "text": "每周工时上限改为八小时。"})
    [corrected] = [item for item in proposal["claims"] if item["field"] == "hours_max" and item["status"] == "PROVISIONAL"]
    check = await client.request("confirm", {**bind(proposal), "accept_context": True,
        "corrections": [{"claim_id": corrected["id"], "supersedes": claim["id"]}]})
    assert {item["label"]: item["status"] for item in check["analysis"]["feasibility"]} == {"A": "ACCEPT", "B": "REJECT"}
    assert not check["semantic"]["blocking_obligations"]
    future = await client.request("turn", {**bind(check), "text": "每周最多十小时。"})
    assert future["semantic"]["blocking_obligations"] and future["analysis"] is None
    await client.request("end", bind(future))
    return {"withdrawal_effect": states, "generic_confirmation_stays_held": True,
            "missing_or_stale_authorization_rejected": True, "linked_correction_preserves_new_restatement": True}


async def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("model", type=Path)
    parser.add_argument("sha256")
    parser.add_argument("--followup", action="store_true")
    parser.add_argument("--confirmed-withdrawal", action="store_true")
    args = parser.parse_args()
    cases = episodes()
    receipts = {}
    for transport in (authenticated_api, offline_cli):
        async with transport(args.model.resolve(), args.sha256) as client:
            receipts[transport.__name__] = await replay(client, cases, followup=args.followup,
                                                       confirmed_withdrawal=args.confirmed_withdrawal)
    assert receipts["authenticated_api"] == receipts["offline_cli"]
    print(json.dumps(receipts, ensure_ascii=False, sort_keys=True, indent=2))


if __name__ == "__main__":
    asyncio.run(main())
