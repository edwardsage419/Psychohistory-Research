"""Replay service-date rollover through the authenticated API and offline CLI."""

import argparse
import asyncio
from datetime import UTC, datetime
from hashlib import sha256
import json
from pathlib import Path
from unittest.mock import patch

from evaluate_v07_public import bind
from psychohistory.decision_conversation import ConversationHub
from verify_v14_runtime import authenticated_api, offline_cli
import verify_v14_runtime


CURRENT = ("我想在「方案甲」和「方案乙」之间选一个。"
           "方案甲费用200元。方案乙费用300元。我的预算不能超过250元。")
MIXED = "上个月选择了骑车上班，实际有三天迟到。方案甲本月预算是300元。方案乙本月预算是340元。"
CORRECTION = "记录更正一下，实际是两天迟到。"
RULE = "如果方案甲2026年11月预算超过250元，那么方案乙2026年11月预算不得超过350元。"
BEFORE = datetime(2026, 11, 30, 23, 59, 59, 999999, tzinfo=UTC)
AFTER = datetime(2026, 12, 1, tzinfo=UTC)
TARDINESS = "open_quantity:迟到天数"


def controlled_ingest(ingest):
    def dispatch(hub, row, raw_text, *args, **kwargs):
        times = iter((BEFORE,)) if raw_text == MIXED else iter(())
        hub._clock = lambda: next(times, AFTER)
        return ingest(hub, row, raw_text, *args, **kwargs)

    return dispatch


def confirm_tardiness_payload(view, row):
    return {**bind(view), "candidate_id": row["observation"]["id"], "source_revision": row["source_revision"],
            "confirmed": True}


def source_summary(claim):
    return {key: claim[key] for key in ("field", "subject", "value", "source", "status")} | {
        "calendar_reference": claim["metadata"]["calendar_reference"],
    }


async def replay(client, *, save_epoch=None):
    view = await client.request("start", {"question": CURRENT})
    view = await client.request("turn", {**bind(view), "text": MIXED})
    turn = view["semantic"]["turns"][-1]
    [observation] = turn["historical_tardiness_observations"]
    references = [item for item in view["claims"] if item["field"] == "historical_budget"]
    assert observation["month"] == "2026-10" and len(references) == 2
    assert turn["calendar_reference"]["day"] == "2026-11-30"
    assert all(item["metadata"]["calendar_reference"] == turn["calendar_reference"] for item in references)
    assert [item["metadata"]["history"]["keys"][0]["period"] for item in references] == ["2026-11"] * 2
    view = await client.request("confirm_tardiness_observation", confirm_tardiness_payload(view, observation))
    [prior] = [item for item in view["claims"] if item["field"] == TARDINESS]
    view = await client.request("turn", {**bind(view), "text": CORRECTION})
    revision = view["semantic"]["turns"][-1]["historical_tardiness_revision"]
    view = await client.request("confirm_tardiness_observation", {
        **confirm_tardiness_payload(view, revision["current"]), "prior_claim_id": prior["id"],
    })
    original, changed = [item for item in view["claims"] if item["field"] == TARDINESS]
    assert (original["status"], changed["status"], changed["supersedes"]) == ("SUPERSEDED", "USER_CONFIRMED", original["id"])
    assert original["metadata"]["calendar_reference"]["day"] == "2026-11-30"
    assert changed["metadata"]["calendar_reference"]["day"] == "2026-12-01"
    assert original["metadata"]["tardiness"]["month"] == changed["metadata"]["tardiness"]["month"] == "2026-10"
    view = await client.request("turn", {**bind(view), "text": RULE})
    assert view["analysis"] is None
    view = await client.request("confirm", {**bind(view), "accept_context": True,
        "claim_ids": [c["id"] for c in view["claims"] if c["status"] == "PROVISIONAL"],
        "option_ids": [item["id"] for item in view["options"]]})
    [result] = view["historical_rules"]
    assert (result["status"], result["applicability"], result["authority"]) == ("PASS", "HISTORICAL_ONLY", "NONE")
    assert [key["period"] for key in result["keys"]] == ["2026-11"] * 2
    assert result["dependency_ids"] == [item["id"] for item in references]
    gate = [item["status"] for item in view["analysis"]["feasibility"]]
    assert gate == ["ACCEPT", "REJECT"]
    saved = {}
    if save_epoch is not None:
        snapshot = await client.request("save", {**bind(view), "epoch": save_epoch, "save_confirmed": True})
        saved["decision_id"] = snapshot["decision_id"]
    await client.request("end", bind(view))
    return {"original_and_revision": [source_summary(item) for item in (original, changed)],
            "historical_budget": [source_summary(item) for item in references],
            "historical_calculation": {key: result[key] for key in ("status", "applicability", "thresholds", "authority")},
            "current_gate": gate, **saved}


async def native(model, digest):
    with patch.object(ConversationHub, "_ingest", controlled_ingest(ConversationHub._ingest)):
        async with authenticated_api(model, digest) as client:
            api_result = await replay(client)
    before_run = (
        'sys.path.insert(0, "scripts")\n'
        'from verify_cg02_calendar_provenance import ConversationHub, controlled_ingest\n'
        'ConversationHub._ingest = controlled_ingest(ConversationHub._ingest)\n'
    )
    offline = verify_v14_runtime.OFFLINE_BOOTSTRAP.replace('runpy.run_module', before_run + 'runpy.run_module', 1)
    with patch.object(verify_v14_runtime, "OFFLINE_BOOTSTRAP", offline):
        async with offline_cli(model, digest) as client:
            cli_result = await replay(client)
    assert api_result == cli_result
    results = {"authenticated_api": api_result, "offline_cli": cli_result}
    encoded = json.dumps(results, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()
    return {"sha256": sha256(encoded).hexdigest(), **results}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("model", type=Path)
    parser.add_argument("sha256")
    args = parser.parse_args()
    print(json.dumps(asyncio.run(native(args.model.resolve(), args.sha256)), ensure_ascii=False, sort_keys=True, indent=2))
