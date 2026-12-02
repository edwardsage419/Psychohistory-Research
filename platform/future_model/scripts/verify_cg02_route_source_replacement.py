"""Replay an exact unconfirmed route replacement through API and offline CLI."""

import argparse
import asyncio
from fractions import Fraction
from hashlib import sha256
import json
from pathlib import Path

from diagnose_cr04_unnamed_route_revision import EDIT, STATION, public_probe
from evaluate_v07_public import bind
from verify_cr04_route_scope_confirmation import say, screening, selected
from verify_cr12_budget_edit_transport import assert_rejected
from verify_v14_runtime import authenticated_api, offline_cli


OPERATION = "confirm_route_scope_revision"
GATE = "c028_interval_feasibility@1.0.0"


async def replace(client, view, text):
    before = await say(client, view, text)
    assert before["analysis"] is None
    previous, pending = [item for item in before["claims"] if item["field"].startswith("route_walk_max:")]
    assert previous["status"] == pending["status"] == "REVIEW_REQUIRED" and pending["prior_ids"] == [previous["id"]]
    await assert_rejected(client, "confirm", before, http_status=422, claim_ids=[previous["id"]])
    await assert_rejected(client, "confirm", before, http_status=422, corrections=[
        {"claim_id": pending["id"], "supersedes": previous["id"], "replace_provisional": True},
    ])
    [proposal] = before["semantic"]["pending_route_confirmations"]
    selector = {key: proposal["prior_source"][key] for key in ("candidate_id", "source_revision")}
    args = {**selected(before), "prior_source": selector}
    await assert_rejected(client, OPERATION, before, http_status=403, **args)
    await assert_rejected(client, OPERATION, before, http_status=422, confirmed=True,
                          **{**args, "prior_source": {**selector, "candidate_id": "0" * 24}})
    result = await client.request(OPERATION, {**bind(before), **args, "confirmed": True})
    old, new = [item for item in result["claims"] if item["field"].startswith("route_walk_max:")]
    assert (old["id"], new["id"]) == (previous["id"], pending["id"])
    assert old["confirmed_at"] is None and old["status"] == "OBSOLETE"
    assert new["status"] == "USER_CONFIRMED" and new["supersedes"] is None and new["replaces_proposal"] == old["id"]
    assert (old["source"], old["value"]) == (proposal["prior_source"]["source"], "15")
    assert (new["source"], new["value"]) == (proposal["source"], "12")
    await assert_rejected(client, OPERATION, result, http_status=422, confirmed=True, **args)
    entries = [{key: item[key] for key in ("field", "subject", "source", "value", "unit", "status")}
               for item in (old, new)]
    return result, entries


async def replay(client, *, save_epoch=None):
    probe = public_probe()
    view = await client.request("start", {"question": probe.before})
    view, raw = await replace(client, view, probe.change)
    assert view["analysis"] is None
    await client.request("end", bind(view))

    question = ("我该选「方案甲」，还是「方案乙」？方案甲每周到岗1天，方案乙每周到岗4天。"
                "我每周最多到岗4天。" + STATION)
    view = await client.request("start", {"question": question})
    view = await client.request("confirm", {**bind(view), "accept_context": True,
        "claim_ids": [item["id"] for item in view["claims"]], "option_ids": [item["id"] for item in view["options"]]})
    view, measured = await replace(client, view, EDIT)
    view = await client.request("confirm", {**bind(view), "accept_context": True})
    points = {"方案甲": 11, "方案乙": 13}
    for option in view["options"]:
        assert view["analysis"] is None
        minutes = points[option["label"]]
        view = await client.request("record_destination_observation", {**bind(view), "option_id": option["id"],
            "confirmed": True, "observation": {"destination": "车站", "all_options": True, "interval": {
                "lower": minutes, "upper": minutes, "unit": "minute", "kind": "fact",
                "source": option["label"] + "到车站的实测记录",
            }}})

    [bound] = [item for item in view["state"]["constraints"] if item["id"].startswith("talk-route-")]
    threshold = Fraction(bound["threshold"])
    assert bound["operator"] == "<=" and threshold == 12
    [receipt] = [item for item in view["analysis"]["calculation_evidence"]["methods"] if item["method"] == GATE]
    checks = [row for row in receipt["checks"] if row["constraint_id"] == bound["id"]]
    expected = {name: "ACCEPT" if value <= threshold else "REJECT" for name, value in points.items()}
    assert screening(view) == expected and len(checks) == len(points)
    labels = {row["id"]: row["label"] for row in view["options"]}
    assert {labels[row["option_id"]]: row["status"] for row in checks} == {
        name: "CERTAIN_PASS" if value <= threshold else "CERTAIN_FAIL" for name, value in points.items()
    }
    saved = {}
    if save_epoch is not None:
        record = await client.request("save", {**bind(view), "epoch": save_epoch, "save_confirmed": True})
        saved["decision_id"] = record["decision_id"]
    await client.request("end", bind(view))
    return {"raw_sources": raw, "measured_sources": measured, "threshold": str(threshold),
            "checks": checks, "verdicts": expected, **saved}


async def native(model, digest):
    results = {}
    for transport in (authenticated_api, offline_cli):
        async with transport(model, digest) as client:
            results[transport.__name__] = await replay(client)
    assert results["authenticated_api"] == results["offline_cli"]
    encoded = json.dumps(results, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()
    return {"sha256": sha256(encoded).hexdigest(), **results}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("model", type=Path)
    parser.add_argument("sha256")
    args = parser.parse_args()
    print(json.dumps(asyncio.run(native(args.model.resolve(), args.sha256)), ensure_ascii=False, sort_keys=True, indent=2))
