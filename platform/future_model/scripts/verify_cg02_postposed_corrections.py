"""Replay leading-operand evidence corrections through authenticated API and offline CLI."""

import argparse
import asyncio
from hashlib import sha256
import json
from pathlib import Path

from evaluate_v07_public import bind
from verify_cg02_native_duration import WAIT, confirm_all, verify
from verify_v14_runtime import authenticated_api, offline_cli


async def correction(client, view, prior, source, value):
    view = await client.request("turn", {**bind(view), "text": source})
    [proposal] = [row for row in view["claims"] if row["kind"] == "revision" and row["status"] == "PROVISIONAL"]
    assert view["analysis"] is None and proposal["prior_ids"] == [prior["id"]]
    assert (proposal["field"], proposal["subject"], proposal["source"], proposal["value"], proposal["unit"]) == (
        prior["field"], prior["subject"], source.split("。")[0], value, "second",
    )
    assert proposal.get("operator") == prior.get("operator")
    view = await client.request("confirm", {**bind(view), "accept_context": True,
        "corrections": [{"claim_id": proposal["id"], "supersedes": prior["id"]}]})
    claims = {row["id"]: row for row in view["claims"]}
    assert claims[prior["id"]]["status"] == "SUPERSEDED"
    assert claims[proposal["id"]]["status"] == "USER_CONFIRMED"
    assert claims[proposal["id"]]["supersedes"] == prior["id"]
    return view, {key: proposal[key] for key in ("field", "subject", "source", "value", "unit")}


async def replay(client):
    points = [(69, 69), (70, 70), (71, 71)]
    view = await confirm_all(client, await client.request("start", {"question": WAIT.replace("七十秒。", "一分钟。")}))
    baseline = verify(view, [(">", 60)], points)
    [bound] = [row for row in view["claims"] if row["field"] == "duration_wait_min"]
    view, bound_source = await correction(client, view, bound, "一分十秒才是修正后的等待时长下限。", "70")
    updated_bound = verify(view, [(">", 70)], points)
    for original, revised in zip(baseline["checks"], updated_bound["checks"], strict=True):
        assert original["measurement_sha256"] == revised["measurement_sha256"]
        assert original["constraint_sha256"] != revised["constraint_sha256"]

    [measure] = [row for row in view["claims"] if row["field"] == "duration_wait" and row["subject"] == "方案丙"]
    view, option_source = await correction(client, view, measure, "七十秒是方案丙的更正后的等待时长。其他条件不变。", "70")
    updated_option = verify(view, [(">", 70)], [(69, 69), (70, 70), (70, 70)])
    [revised_option] = [row["id"] for row in view["options"] if row["label"] == measure["subject"]]
    for original, revised in zip(updated_bound["checks"], updated_option["checks"], strict=True):
        assert original["constraint_sha256"] == revised["constraint_sha256"]
        assert (original["measurement_sha256"] != revised["measurement_sha256"]) == (original["option_id"] == revised_option)

    await client.request("end", bind(view))
    return {"baseline": baseline, "bound": updated_bound, "option": updated_option,
            "sources": [bound_source, option_source]}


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
