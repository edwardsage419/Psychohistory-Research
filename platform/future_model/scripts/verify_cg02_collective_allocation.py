"""Replay current collective allocation scope and conditional arithmetic in both transports."""

import argparse
import asyncio
from fractions import Fraction
from hashlib import sha256
import json
from pathlib import Path

from evaluate_v07_public import CORPORA, bind, load_corpus
from verify_cg02_native_duration import confirm_all
from verify_v14_runtime import authenticated_api, offline_cli


FIXTURE = Path(__file__).resolve().parents[1] / "data/cg02_collective_allocation.tsv"


def inspect(view, text, expected):
    assert view["analysis"] is None and not view["claims"] and not view["state"]["constraints"]
    [turn] = view["semantic"]["turns"]
    readings = turn.get("collective_allocations", [])
    if expected is None:
        assert not readings
        return None
    [value] = readings
    assert (value["count"], value["total"], value["limit"], value["unit"], value["result"]) == expected
    assert value["authority"] == "NONE" and value["operator"] == "<="
    assert value["count"] * Fraction(value["per_recipient"]) == Fraction(value["total"])
    assert (Fraction(value["total"]) <= Fraction(value["limit"])) == (value["result"] == "WITHIN_DECLARED_LIMIT")
    for anchor in (*value["sources"].values(), *((value["followup"],) if "followup" in value else ())):
        span = anchor["span"]
        assert text[span["start"]:span["end"]] == anchor["source"]
    assert " × " in view["summary"]["conclusion"] and view["summary"]["focus"] is None
    return {"reading": value, "summary": view["summary"]["conclusion"]}


async def replay(client):
    receipts = []
    for source in FIXTURE.read_text().splitlines():
        if not source or source.startswith("#"):
            continue
        family, count, total, limit, unit, outcome, text = source.split("\t")
        view = await client.request("start", {"question": text})
        expected = None if count == "-" else (int(count), total, limit, unit, outcome)
        receipts.append({"family": family, "receipt": inspect(view, text, expected)})
        await client.request("end", bind(view))

    [case] = [row for corpus in CORPORA for row in load_corpus(*corpus) if row["id"] == "L05"]
    raw = case["turns"][0]["text"]
    view = await client.request("start", {"question": raw})
    public = inspect(view, raw, (2, "10", "10", "day", "WITHIN_DECLARED_LIMIT"))
    assert public["reading"]["followup"]["source"] == "再挪两天行不行"
    assert "2 × 5 天 = 10 天" in public["summary"]
    view = await client.request("confirm", {**bind(view), "accept_context": True,
        "option_ids": [row["id"] for row in view["options"]]})
    assert view["analysis"] is None and not view["claims"] and not view["state"]["constraints"]
    await client.request("end", bind(view))
    previous = ("我想在「方案甲」和「方案乙」之间选一个。"
                "方案甲费用200元。方案乙费用300元。预算不能超过250元。")
    view = await confirm_all(client, await client.request("start", {"question": previous}))
    constraints = view["state"]["constraints"]
    view = await client.request("turn", {**bind(view), "text": "另外算一下。" + raw})
    assert view["analysis"] is None and "2 × 5 天 = 10 天" in view["summary"]["conclusion"]
    view = await client.request("confirm", {**bind(view), "accept_context": True})
    assert view["state"]["constraints"] == constraints
    verdicts = [row["status"] for row in view["analysis"]["feasibility"]]
    assert verdicts == ["ACCEPT", "REJECT"]
    await client.request("end", bind(view))
    return {"author_cases": receipts, "fixture_sha256": sha256(FIXTURE.read_bytes()).hexdigest(),
            "public_L05": public, "context_confirmation_preserves_the_hold": True, "earlier_budget": verdicts}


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
