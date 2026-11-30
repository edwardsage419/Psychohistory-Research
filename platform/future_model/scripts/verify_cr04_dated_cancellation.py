"""Verify a dated condition through authenticated API and offline CLI without acting on it."""

import argparse
import asyncio
import json
from pathlib import Path

from evaluate_v07_public import bind
from verify_cr04_conditional_cancellation import public_turns
from verify_cr12_budget_edit_transport import assert_rejected
from verify_v14_runtime import authenticated_api, offline_cli


OP = "evaluate_conditional_cancellation"
OCCURRENCE = "2099-12-04"
INDEPENDENT = "2099-12-11"
SATURDAY = "2099-12-05"
EXPIRED = "1999-12-03"
SOURCE = "本人核对的排班"


def selection(view):
    review = view["semantic"]["turns"][-1]["conditional_cancellation_review"]
    return {"source_revision": review["source_revision"], "prior_source_revision": review["prior"]["revision"],
            "action_id": review["prior"]["anchor"]["id"], "guard_id": review["predicate"]["anchor"]["id"],
            "target_id": review["consequence"]["anchor"]["id"]}


def observation(required, date=OCCURRENCE):
    return {"date": date, "required": required, "source": SOURCE}


async def replay(client, original, change):
    initial = await client.request("start", {"question": original})
    review = await client.request("turn", {**bind(initial), "text": change})
    chosen = selection(review)
    cases = {
        "unknown": (OCCURRENCE, [], ("UNKNOWN", "VERIFY_CURRENT_OVERTIME")),
        "applicable": (OCCURRENCE, [observation(True)], ("APPLIES", "DATED_OVERTIME")),
        "inapplicable": (OCCURRENCE, [observation(False)], ("DOES_NOT_APPLY", "DATED_OVERTIME")),
        "conflict": (OCCURRENCE, [observation(True), observation(False)], ("UNKNOWN", "CONFLICTING_OVERTIME")),
        "another_friday": (OCCURRENCE, [observation(True, INDEPENDENT)], ("UNKNOWN", "VERIFY_CURRENT_OVERTIME")),
        "wrong_weekday": (SATURDAY, [observation(True, SATURDAY)], ("UNKNOWN", "VERIFY_WEEKDAY")),
        "expired": (EXPIRED, [observation(True, EXPIRED)], ("UNKNOWN", "OCCURRENCE_EXPIRED")),
    }
    statuses = {}
    for name, (date, evidence, expected) in cases.items():
        result = await client.request(OP, {**bind(review), **chosen, "occurrence_date": date,
                                           "evidence": evidence, "confirmed": True})
        observed = result["status"], result["reason"]
        assert observed == expected and result["authority"] == "NONE"
        assert result["calendar_basis"] == "UTC" and result["session_instance"] == review["session_instance"]
        assert result["revision"] == review["revision"] and result["occurrence_date"] == date
        statuses[name] = observed
    await assert_rejected(client, OP, review, http_status=403, **chosen, occurrence_date=OCCURRENCE)
    await assert_rejected(client, OP, review, http_status=422, **{**chosen, "prior_source_revision": review["revision"]},
                          occurrence_date=OCCURRENCE, confirmed=True)
    after = await client.request("turn", {**bind(review), "text": "对。"})
    await assert_rejected(client, OP, review, http_status=422, **chosen, occurrence_date=OCCURRENCE, confirmed=True)
    await assert_rejected(client, OP, after, http_status=422, **chosen, occurrence_date=OCCURRENCE, confirmed=True)
    assert initial["claims"] == after["claims"] and initial["options"] == after["options"] and after["analysis"] is None
    await client.request("end", bind(after))
    return {"dated_conditions": statuses, "wrong_or_stale_requests_rejected": 4,
            "authority": "NONE", "ledger_and_actions_retained": True}


async def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("model", type=Path)
    parser.add_argument("sha256")
    args = parser.parse_args()
    original, change = public_turns()
    results = {}
    for transport in (authenticated_api, offline_cli):
        async with transport(args.model.resolve(), args.sha256) as client:
            results[transport.__name__] = await replay(client, original, change)
    assert results["authenticated_api"] == results["offline_cli"]
    print(json.dumps(results, ensure_ascii=False, sort_keys=True, indent=2))


if __name__ == "__main__":
    asyncio.run(main())
