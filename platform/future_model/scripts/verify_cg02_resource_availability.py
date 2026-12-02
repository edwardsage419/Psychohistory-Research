"""Replay author resource availability diagnostics in the native API and offline CLI."""

import argparse
import asyncio
from hashlib import sha256
import json
from pathlib import Path

from evaluate_v07_public import bind
from verify_cg02_native_duration import confirm_all
from verify_v14_runtime import authenticated_api, offline_cli


FIXTURE = Path(__file__).resolve().parents[1] / "data/cg02_resource_availability.tsv"
BUDGET = ("我想在「方案甲」和「方案乙」之间选一个。"
          "方案甲费用200元。方案乙费用300元。预算不能超过250元。")


def availability(view):
    return [item["availability"] for item in view["semantic"]["turns"][-1]["frames"] if item.get("availability")]


async def replay(client):
    cases = []
    for row in FIXTURE.read_text().splitlines():
        if not row or row.startswith("#"):
            continue
        family, resource, amount, unit, cycle, raw = row.split("\t")
        view = await client.request("start", {"question": raw})
        facts = availability(view)
        assert view["analysis"] is None and not view["claims"]
        if resource == "-":
            assert not facts
        else:
            [fact] = facts
            measure = fact["amount"]
            assert (fact["resource"]["source"], measure["lower"], measure["upper"], measure["unit"]) == (
                resource, amount, amount, unit,
            )
            assert (fact["authority"], fact["operator"], fact["period"]["cycle"]) == ("NONE", "<=", cycle)
            for anchor in (fact["owner"], fact["resource"], fact["predicate"], measure["anchor"], fact["period"]["anchor"]):
                span = anchor["span"]
                assert raw[span["start"]:span["end"]] == anchor["source"]
        cases.append({"family": family, "raw": raw, "readings": facts})
        await client.request("end", bind(view))

    view = await confirm_all(client, await client.request("start", {"question": BUDGET}))
    initial = [(item["label"], item["status"]) for item in view["analysis"]["feasibility"]]
    prior_constraints = view["state"]["constraints"]
    view = await client.request("turn", {**bind(view), "text": "本周我只剩两天年假。"})
    assert len(availability(view)) == 1 and view["analysis"] is None
    view = await client.request("confirm", {**bind(view), "accept_context": True})
    assert [(item["label"], item["status"]) for item in view["analysis"]["feasibility"]] == initial
    assert view["state"]["constraints"] == prior_constraints
    assert initial == [("方案甲", "ACCEPT"), ("方案乙", "REJECT")]
    await client.request("end", bind(view))
    return {"author_cases": cases, "fixture_sha256": sha256(FIXTURE.read_bytes()).hexdigest(), "unrelated_gate": initial}


async def native(model, digest):
    results = {}
    for transport in (authenticated_api, offline_cli):
        async with transport(model, digest) as client:
            results[transport.__name__] = await replay(client)
    assert results["authenticated_api"] == results["offline_cli"]
    encoded = json.dumps(results, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()
    return {**results, "sha256": sha256(encoded).hexdigest()}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("model", type=Path)
    parser.add_argument("sha256")
    args = parser.parse_args()
    print(json.dumps(asyncio.run(native(args.model.resolve(), args.sha256)), ensure_ascii=False, sort_keys=True, indent=2))
