"""Compare historical tardiness confirmation in the real API and offline CLI."""

import argparse
import asyncio
from hashlib import sha256
import json
from pathlib import Path

from diagnose_cr04_tardiness_history import CHANGE, latest
from evaluate_v07_public import bind
from verify_cr12_budget_edit_transport import assert_rejected
from verify_cr12_tardiness_history_transport import say
from verify_v14_runtime import authenticated_api, offline_cli


OP = "confirm_tardiness_observation"
FIELD = "open_quantity:迟到天数"
SUBJECT = "2024-02骑车上班"
PRIOR = "2024年二月选择了骑车上班，实际有三天迟到。坐公交会怎样我不知道。"


def selected(observation):
    return {"candidate_id": observation["observation"]["id"], "source_revision": observation["source_revision"]}


async def approve(client, view, observation, **fields):
    return await client.request(OP, {**bind(view), **selected(observation), "confirmed": True, **fields})


def claims(view):
    return [entry for entry in view["claims"] if entry["field"] == FIELD]


async def manual_reference(client):
    initial = await client.request("start", {"question": f"记录「{SUBJECT}」的「迟到天数」为三天。"})
    [draft] = claims(initial)
    view = await client.request("confirm", {**bind(initial), "claim_ids": [draft["id"]]})
    view = await say(client, view, f"把「{SUBJECT}」的「迟到天数」改为两天。")
    prior, proposed = claims(view)
    view = await client.request("confirm", {**bind(view), "corrections": [{
        "claim_id": proposed["id"], "supersedes": prior["id"],
    }]})
    original, replacement = claims(view)
    assert replacement["supersedes"] == original["id"]
    assert original["status"] == "SUPERSEDED" and replacement["status"] == "USER_CONFIRMED"
    await client.request("end", bind(view))
    return [[c[key] for key in ("subject", "value", "status")] for c in (original, replacement)]


async def source_confirmation(client):
    original_view = await client.request("start", {"question": PRIOR})
    assert not claims(original_view)
    [observation] = latest(original_view)["historical_tardiness_observations"]
    review_view = await say(client, original_view, CHANGE)
    review = latest(review_view)["historical_tardiness_revision"]
    assert review["outcome"] == "PRIOR_SCOPE_REVIEW" and review["prior"] == observation
    assert not claims(review_view)
    await assert_rejected(client, OP, review_view, http_status=403, **selected(observation))
    await assert_rejected(client, OP, review_view, http_status=422, confirmed=True, **selected(review["current"]))
    view = await approve(client, review_view, observation)
    [first] = claims(view)
    assert first["value"] == "3" and first["status"] == "USER_CONFIRMED"
    await assert_rejected(client, OP, review_view, http_status=422, confirmed=True,
                          prior_claim_id=first["id"], **selected(review["current"]))
    view = await approve(client, view, review["current"], prior_claim_id=first["id"])
    original, replacement = claims(view)
    assert replacement["supersedes"] == original["id"]
    assert [[c[key] for key in ("subject", "value", "status")] for c in claims(view)] == [
        [SUBJECT, "3", "SUPERSEDED"], [SUBJECT, "2", "USER_CONFIRMED"],
    ]
    texts = (PRIOR, CHANGE, "记录更正一下，实际有四天迟到。")
    more = await say(client, view, texts[-1])
    continuation = latest(more)["historical_tardiness_revision"]
    assert continuation["prior"]["observation"] == review["current"]["observation"]
    await assert_rejected(client, OP, more, http_status=422, confirmed=True,
                          prior_claim_id=original["id"], **selected(continuation["current"]))
    advanced = await approve(client, more, continuation["current"], prior_claim_id=replacement["id"])
    [original, replacement, latest_claim] = claims(advanced)
    assert latest_claim["supersedes"] == replacement["id"]
    for entry, raw in zip(claims(advanced), texts, strict=True):
        binding = entry["metadata"]["tardiness"]
        assert binding["source_sha256"] == sha256(raw.encode()).hexdigest()
        assert (binding["basis_candidate_id"], binding["basis_source_revision"], binding["month"], binding["mode"]) == (
            observation["observation"]["id"], observation["source_revision"], "2024-02", "BICYCLE",
        )
    withdrawn = await client.request("withdraw_evidence", {**bind(advanced), "claim_ids": [latest_claim["id"]], "confirmed": True})
    await assert_rejected(client, OP, withdrawn, http_status=422, confirmed=True,
                          prior_claim_id=replacement["id"], **selected(continuation["current"]))
    after = await say(client, withdrawn, CHANGE)
    assert latest(after)["historical_tardiness_revision"]["outcome"] == "NO_EXACT_PRIOR"
    assert [c["status"] for c in claims(after)] == ["SUPERSEDED", "SUPERSEDED", "WITHDRAWN"]
    await client.request("end", bind(after))
    return [{key: c[key] for key in ("subject", "unit", "value", "status", "source", "source_revision", "metadata")}
            | {"supersedes_previous": index > 0} for index, c in enumerate(claims(after))]


async def preliminary_replacement(client):
    initial = await client.request("start", {"question": PRIOR})
    draft = await say(client, initial, CHANGE)
    review = latest(draft)["historical_tardiness_revision"]
    prior = selected(review["prior"])
    await assert_rejected(client, OP, draft, http_status=422, confirmed=True, **selected(review["current"]),
                          prior_source={**prior, "source_revision": prior["source_revision"] + 1})
    before = await say(client, draft, "对。")
    assert not claims(before)
    draft = await say(client, before, PRIOR)
    draft = await say(client, draft, CHANGE)
    review = latest(draft)["historical_tardiness_revision"]
    prior = selected(review["prior"])
    checked = await approve(client, draft, review["current"], prior_source=prior)
    original, current = claims(checked)
    assert original["confirmed_at"] is None and current["supersedes"] is None
    assert current["replaces_proposal"] == original["id"] and current["prior_ids"] == [original["id"]]
    assert [item["status"] for item in (original, current)] == ["OBSOLETE", "USER_CONFIRMED"]
    assert [item["metadata"]["tardiness"]["source_sha256"] for item in (original, current)] == [
        sha256(text.encode()).hexdigest() for text in (PRIOR, CHANGE)]
    await client.request("end", bind(checked))
    return [{key: item[key] for key in ("status", "subject", "value", "source", "source_revision", "metadata")}
            for item in (original, current)]


async def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("model", type=Path)
    parser.add_argument("sha256")
    parser.add_argument("--preliminary-replacement", action="store_true")
    args = parser.parse_args()
    result = {}
    for transport in (authenticated_api, offline_cli):
        async with transport(args.model.resolve(), args.sha256) as client:
            result[transport.__name__] = {
                "manual_reference": await manual_reference(client),
                "source_confirmation": await source_confirmation(client),
            }
            if args.preliminary_replacement:
                result[transport.__name__]["preliminary_replacement"] = await preliminary_replacement(client)
    for receipts in result.values():
        assert [r[:2] for r in receipts["manual_reference"]] == [
            [c["subject"], c["value"]] for c in receipts["source_confirmation"][:2]
        ]
    assert result["authenticated_api"] == result["offline_cli"]
    print(json.dumps(result, ensure_ascii=False, indent=2, sort_keys=True))


if __name__ == "__main__":
    asyncio.run(main())
