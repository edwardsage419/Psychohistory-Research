"""Check read-only tardiness provenance in the real API and socket-denied CLI."""

import argparse
import asyncio
from datetime import UTC, datetime
from hashlib import sha256
import json
from pathlib import Path

from diagnose_cr04_tardiness_history import CASES, CHANGE, PRIOR, latest, observe, public_s08, snapshot
from evaluate_v07_public import bind
from verify_cr12_budget_edit_transport import assert_rejected
from verify_cr12_refund_transport import check_anchor
from verify_v14_runtime import authenticated_api, offline_cli


async def say(client, view, text):
    return await client.request("turn", {**bind(view), "text": text})


async def confirm(client, view, ids):
    return await client.request("confirm", {**bind(view), "claim_ids": ids})


def check_observation(observation, text):
    assert observation["authority"] == "NONE"
    for key in ("observation", "amount", "period", "selected_mode"):
        if observation[key]:
            check_anchor(observation[key], text)


async def replay(client, case, today):
    before = await client.request("start", {"question": case.prior})
    if case.intervening:
        before = await say(client, before, case.intervening)
    previous = case.intervening or case.prior
    for item in latest(before).get("historical_tardiness_observations", ()):
        check_observation(item, previous)
    after = await say(client, before, case.report)
    receipt = observe(case, before, after, today)
    if revision := receipt["revision"]:
        check_anchor(revision["notice"], case.report)
        check_observation(revision["current"], case.report)
        if prior := revision["prior"]:
            check_observation(prior, previous)
        ident = sha256(revision["current"]["observation"]["id"].encode()).hexdigest()[:32]
        await assert_rejected(client, "confirm", after, http_status=422, claim_ids=[ident])
    ack = await say(client, after, "对。")
    receipt["after_short_ack"] = snapshot(ack)
    assert all(item[0] == "cost_max" for item in receipt["after_short_ack"]), case.name
    if revision:
        await assert_rejected(client, "confirm", after, http_status=422, claim_ids=[ident])
    assert not latest(ack).get("historical_tardiness_revision")
    await client.request("end", bind(ack))
    return receipt


async def budget_and_question(client):
    before = await client.request("start", {"question": PRIOR + "预算最多八百元。"})
    [budget] = before["claims"]
    change = await say(client, before, "记录更正一下，实际是两天迟到吗？")
    assert latest(change)["historical_tardiness_revision"]["outcome"] == "SOURCE_REVIEW"
    assert change["summary"]["focus"] is None
    ack = await say(client, change, "对。")
    assert snapshot(ack) == [["cost_max", "", "800", "PROVISIONAL"]]
    checked = await confirm(client, ack, [budget["id"]])
    assert snapshot(checked) == [["cost_max", "", "800", "USER_CONFIRMED"]]
    await client.request("end", bind(checked))
    return {"after_short_ack": snapshot(ack), "after_explicit_confirmation": snapshot(checked)}


async def preserve_confirmed_budget(client):
    before = await client.request("start", {"question": PRIOR + "预算最多八百元。"})
    [budget] = before["claims"]
    checked = await confirm(client, before, [budget["id"]])
    after = await say(client, checked, CHANGE)
    assert latest(after)["historical_tardiness_revision"]["outcome"] == "PRIOR_SCOPE_REVIEW"
    assert snapshot(after) == snapshot(checked)
    await client.request("end", bind(after))
    return snapshot(after)


async def preserve_explicit_observations(client):
    before = await client.request("start", {"question": PRIOR})
    new = await say(client, before, "2024年二月坐公交上班，实际有三天迟到。")
    assert not latest(new).get("historical_tardiness_revision")
    [observation] = latest(new)["historical_tardiness_observations"]
    assert (observation["month"], observation["mode"], observation["value"]) == ("2024-02", "BUS", "3")
    corrected = await say(client, new, "纠正2024年二月乘公交上班的记录，有两天迟到。")
    receipt = latest(corrected)["historical_tardiness_revision"]
    assert receipt["outcome"] == "EXACT_SCOPE_REVISION" and receipt["prior"] == observation
    assert len(corrected["semantic"]["turns"][0]["historical_tardiness_observations"]) == 1
    assert not corrected["claims"]
    await client.request("end", bind(corrected))
    return receipt


async def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("model", type=Path)
    parser.add_argument("sha256")
    args = parser.parse_args()
    public_s08(Path(__file__).resolve().parents[1] / "reports/v07/PUBLIC_DEVELOPMENT.json")
    today = datetime.now(UTC).date()
    results = {}
    for transport in (authenticated_api, offline_cli):
        async with transport(args.model.resolve(), args.sha256) as client:
            results[transport.__name__] = {
                "cases": [await replay(client, case, today) for case in CASES],
                "budget_and_question": await budget_and_question(client),
                "preserve_confirmed_budget": await preserve_confirmed_budget(client),
                "preserve_explicit_observations": await preserve_explicit_observations(client),
            }
    assert datetime.now(UTC).date() == today
    assert results["authenticated_api"] == results["offline_cli"]
    print(json.dumps({"calendar_date": today.isoformat(), **results}, ensure_ascii=False, indent=2, sort_keys=True))


if __name__ == "__main__":
    asyncio.run(main())
