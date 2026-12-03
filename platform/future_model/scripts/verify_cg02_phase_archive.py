"""Replay signed phase evidence and a revised strict cutoff through both release entries."""

import argparse
import asyncio
from hashlib import sha256
import json
from pathlib import Path

from evaluate_v07_public import bind
from verify_cg02_confirmed_phase_scope import BASE
from verify_cg02_native_duration import confirm_all
from verify_cg02_route_replacement_archive import archive_native


FIELD = "duration_walk_max"
QUESTION = BASE + "方案甲步行时长十分钟。方案乙步行时长十四分钟。步行时长必须少于十四分钟。"
QUALIFIER = "步行上限仅用于正式验收，预演阶段不套用这个底线。"
REPLACEMENT = "步行上限改为十二分钟。"


async def replay(client, *, save_epoch):
    state = await confirm_all(client, await client.request("start", {"question": QUESTION}))
    [prior] = [row for row in state["claims"] if row["field"] == FIELD]
    pending = await client.request("turn", {**bind(state), "text": QUALIFIER})
    [candidate] = pending["semantic"]["turns"][-1]["scope_narrowing_candidates"]
    scoped = await client.request("confirm_scope_narrowing", {
        **bind(pending), "candidate_id": candidate["id"], "prior_claim_id": prior["id"], "confirmed": True,
    })
    [scope] = [row for row in scoped["claims"] if row["kind"] == "scope_narrowing"]
    changed = await client.request("turn", {**bind(scoped), "text": REPLACEMENT})
    [revision] = [row for row in changed["claims"] if row["kind"] == "revision"]
    verified = await client.request("confirm", {**bind(changed), "accept_context": True,
        "corrections": [{"claim_id": revision["id"], "supersedes": prior["id"]}]})
    assert verified["analysis"] is None
    rebound = await client.request("rebind_scope_narrowing", {**bind(verified), "scope_claim_id": scope["id"],
                                      "replacement_claim_id": revision["id"], "confirmed": True})
    [scope] = [row for row in rebound["claims"] if row["kind"] == "scope_narrowing" and row["status"] == "USER_CONFIRMED"]
    for phase, expected in (("预演阶段", ["ACCEPT", "ACCEPT"]), ("正式验收", ["ACCEPT", "REJECT"])):
        rebound = await client.request("confirm_scope_phase", {**bind(rebound), "scope_claim_id": scope["id"],
                                                               "phase": phase, "confirmed": True})
        assert [row["status"] for row in rebound["analysis"]["feasibility"]] == expected
        saved = await client.request("save", {**bind(rebound), "epoch": save_epoch, "save_confirmed": True})
        assert saved["phase_provenance"]["bounds"][0]["bound_claim_id"] == revision["id"]
    withdrawn = await client.request("withdraw_evidence", {**bind(rebound), "claim_ids": [scope["id"]], "confirmed": True})
    assert [row["status"] for row in withdrawn["analysis"]["feasibility"]] == ["ACCEPT", "REJECT"]
    saved = await client.request("save", {**bind(withdrawn), "epoch": save_epoch, "save_confirmed": True})
    assert "phase_provenance" not in saved
    return saved


def inspect(snapshots):
    assert len(snapshots) == 3
    result = []
    for snapshot, applied in zip(snapshots, (False, True, None), strict=True):
        assert snapshot["analysis_status"] == "RECOMPUTE_REQUIRED" and snapshot["analysis"] is None
        walk = [row for row in snapshot["state"]["constraints"] if row["id"] == f"talk-{FIELD}"]
        assert [(row["operator"], row["threshold"]) for row in walk] == ([] if applied is False else [("<", "12")])
        if applied is None:
            assert "phase_audit" not in snapshot and "phase_provenance" not in snapshot
            result.append({"global": walk, "analysis_status": snapshot["analysis_status"]})
            continue
        provenance = snapshot["phase_provenance"]
        [phase] = provenance["bounds"]
        assert provenance["selection_source"] == phase["qualifier"]
        selection = snapshot["phase_audit"]["scope_phase"]
        first, revised = phase["thresholds"]
        assert phase["scope_claim_id"] == selection["scope_claim_id"]
        assert phase["qualifier_basis_claim_id"] == first["claim_id"] and phase["bound_claim_id"] == revised["claim_id"]
        assert first["claim_id"] == revised["supersedes"] and first["value"] == "14" and revised["value"] == "12"
        assert first["operator"] == revised["operator"] == "<" and phase["applied"] is applied
        assert phase["qualifier"]["anchor"]["source"] == QUALIFIER and phase["authority"] == "NONE"
        for proof, raw in ((phase["qualifier"], QUALIFIER), (first["source"], QUESTION),
                           (revised["source"], REPLACEMENT)):
            digest = sha256(raw.encode()).hexdigest()
            anchor = proof["anchor"]
            start, end = (anchor["span"][key] for key in ("start", "end"))
            assert proof["raw_sha256"] == digest and raw[start:end] == anchor["source"]
            assert anchor["id"] == sha256(f"{digest}:{start}:{end}".encode()).hexdigest()[:24]
        result.append({"phase": selection["phase"], "applied": applied, "qualifier": phase["qualifier"],
                       "thresholds": [{key: row[key] for key in ("source", "value", "operator")} for row in (first, revised)],
                       "authority": phase["authority"], "analysis_status": snapshot["analysis_status"]})
    return result


async def native(model, digest):
    return await archive_native(model, digest, run_replay=replay, version="1.12.0", coverage="phase_provenance", inspect=inspect)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("model", type=Path)
    parser.add_argument("sha256")
    args = parser.parse_args()
    print(json.dumps(asyncio.run(native(args.model.resolve(), args.sha256)), ensure_ascii=False, sort_keys=True, indent=2))
