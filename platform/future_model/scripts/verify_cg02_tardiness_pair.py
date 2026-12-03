"""Verify staged historical revisions, typed adoption and signed cold restore."""

import argparse
import asyncio
from hashlib import sha256
import json
from pathlib import Path

from evaluate_v07_public import bind
from verify_cg02_native_duration import confirm_all
from verify_cg02_route_replacement_archive import archive_native
from verify_cr07_tardiness_confirmation import CHANGE, OP, PRIOR, approve, claims, selected
from verify_cr12_budget_edit_transport import assert_rejected


DECISION = ("我该选「方案甲」，还是「方案乙」？方案甲每周到岗1天，"
            "方案乙每周到岗4天。我每周最多到岗2天。")


async def stage_pair(client):
    base = await confirm_all(client, await client.request("start", {"question": DECISION}))
    earlier = await client.request("turn", {**bind(base), "text": PRIOR})
    return await client.request("turn", {**bind(earlier), "text": CHANGE})


async def review_controls(client):
    staged = await stage_pair(client)
    [old, current] = claims(staged)
    review = staged["semantic"]["turns"][-1]["historical_tardiness_revision"]
    first = await approve(client, staged, review["prior"])
    assert [(row["id"], row["status"]) for row in claims(first)] == [
        (old["id"], "USER_CONFIRMED"), (current["id"], "REVIEW_REQUIRED"),
    ]
    second = await approve(client, first, review["current"], prior_claim_id=old["id"])
    [prior, replacement] = claims(second)
    assert (prior["status"], replacement["status"], replacement["supersedes"]) == ("SUPERSEDED", "USER_CONFIRMED", old["id"])
    assert replacement["id"] == current["id"] and replacement["metadata"]["source_proof"] == current["metadata"]["source_proof"]
    await client.request("end", bind(second))

    staged = await stage_pair(client)
    review = staged["semantic"]["turns"][-1]["historical_tardiness_revision"]
    expired = await client.request("record_destination_observation", {
        **bind(staged), "option_id": staged["options"][0]["id"], "confirmed": True,
        "observation": {"destination": "车站", "interval": {"lower": "11", "upper": "11", "unit": "minute",
                                                         "kind": "fact", "source": "实测步行十一分钟到车站"}},
    })
    assert [row["status"] for row in claims(expired)] == ["OBSOLETE", "OBSOLETE"]
    assert not expired["semantic"].get("pending_tardiness_confirmations")
    await assert_rejected(client, OP, expired, http_status=422, confirmed=True, **selected(review["current"]),
                          prior_source=selected(review["prior"]))
    await client.request("end", bind(expired))


async def replay(client, *, save_epoch):
    await review_controls(client)
    staged = await stage_pair(client)
    [old, current] = claims(staged)
    assert [row["status"] for row in (old, current)] == ["REVIEW_REQUIRED", "REVIEW_REQUIRED"]
    assert current["prior_ids"] == [old["id"]] and all(row["confirmed_at"] is None for row in (old, current))
    for row, raw in ((old, PRIOR), (current, CHANGE)):
        proof = row["metadata"]["source_proof"]
        anchor = proof["anchor"]
        digest = sha256(raw.encode()).hexdigest()
        start, end = (anchor["span"][key] for key in ("start", "end"))
        assert proof["raw_sha256"] == digest and raw[start:end] == row["source"] == anchor["source"]
        assert anchor["id"] == sha256(f"{digest}:{start}:{end}".encode()).hexdigest()[:24]
    await assert_rejected(client, "confirm", staged, http_status=422, claim_ids=[current["id"]])
    review = staged["semantic"]["turns"][-1]["historical_tardiness_revision"]
    prior = selected(review["prior"])
    await assert_rejected(client, OP, staged, http_status=422, confirmed=True, **selected(review["current"]),
                          prior_source={**prior, "candidate_id": "0" * 24})
    checked = await approve(client, staged, review["current"], prior_source=prior)
    [archived, adopted] = claims(checked)
    assert (archived["id"], adopted["id"], adopted["replaces_proposal"]) == (old["id"], current["id"], old["id"])
    assert (archived["status"], adopted["status"]) == ("OBSOLETE", "USER_CONFIRMED")
    final = await client.request("confirm", {**bind(checked), "accept_context": True})
    assert [row["status"] for row in final["analysis"]["feasibility"]] == ["ACCEPT", "REJECT"]
    return await client.request("save", {**bind(final), "epoch": save_epoch, "save_confirmed": True})


def inspect(snapshots):
    [snapshot] = snapshots
    assert snapshot["analysis"] is None and snapshot["analysis_status"] == "RECOMPUTE_REQUIRED"
    prior, later = snapshot["tardiness_history"]
    assert prior["status"] == "OBSOLETE" and prior["confirmed_at"] is None
    assert later["status"] == "USER_CONFIRMED" and later["replaces_proposal"] == prior["id"]
    assert (prior["value"], later["value"], later["binding"]["month"], later["binding"]["mode"]) == (
        "3", "2", "2024-02", "BICYCLE",
    )
    for row, raw in ((prior, PRIOR), (later, CHANGE)):
        assert row["binding"]["source_sha256"] == sha256(raw.encode()).hexdigest() and row["source"] in raw
    return {"history": [{key: row[key] for key in ("status", "value", "source", "unit", "binding")}
                        for row in (prior, later)], "analysis_status": snapshot["analysis_status"],
            "state_constraint_ids": [row["id"] for row in snapshot["state"]["constraints"]]}


async def native(model, digest):
    return await archive_native(model, digest, run_replay=replay, version="1.8.0", coverage="tardiness_history", inspect=inspect)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("model", type=Path)
    parser.add_argument("sha256")
    args = parser.parse_args()
    print(json.dumps(asyncio.run(native(args.model.resolve(), args.sha256)), ensure_ascii=False, sort_keys=True, indent=2))
