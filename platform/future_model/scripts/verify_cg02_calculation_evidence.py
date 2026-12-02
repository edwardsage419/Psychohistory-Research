"""Recompute a qualified hard-constraint calculation and its method source receipts."""

import argparse
import asyncio
from decimal import Decimal
from hashlib import sha256
import json
from pathlib import Path

from evaluate_v07_public import bind
from psychohistory.contracts import canonical
from verify_cg02_currency_confirmation import CURRENCY, EDIT, QUESTION, confirm_context, confirm_currency
from verify_v14_runtime import authenticated_api, offline_cli


GATE = "c028_interval_feasibility@1.0.0"
CONSTRAINT = "talk-rent_parking_max"
MISSING = "我该选「方案甲」，还是「方案乙」？步行最多十五分钟。方案甲：步行十二分钟。"


def digest(value):
    return sha256(canonical(value).encode()).hexdigest()


def verify_gate(view, constraint_id):
    analysis, state = view["analysis"], view["state"]
    proof = analysis["calculation_evidence"]
    assert proof["input_sha256"] == analysis["input_hash"] == digest(state)
    executed = [item for item in analysis["methods"] if item["status"] == "EXECUTED"]
    assert [record["method"] for record in proof["methods"]] == [
        f"{item['model_id']}@{item['version']}" for item in executed
    ]
    [gate] = [item for item in proof["methods"] if item["method"] == GATE]
    [result] = [item["result"] for item in executed if f"{item['model_id']}@{item['version']}" == GATE]
    assert gate["result_sha256"] == digest(result) and gate["authority"] == "NONE"
    assert gate["source_status"] == "MATCHED_REFERENCE_ONLY"
    assert all(item["current_verification"] == "VERIFIED" for item in gate["sources"])

    [bound] = [item for item in state["constraints"] if item["id"] == constraint_id]
    options = {item["id"]: item for item in state["options"]}
    known = []
    for check in gate["checks"]:
        assert check["constraint_id"] == constraint_id and check["constraint_sha256"] == digest(bound)
        option = options[check["option_id"]]
        observation = option["measurements"].get(constraint_id)
        if observation is None:
            assert check["measurement_sha256"] is None and check["status"] == "UNKNOWN"
            known.append({"option": option["label"], "amount": None, "verdict": check["status"]})
            continue
        value = Decimal(observation["lower"])
        threshold = Decimal(bound["threshold"])
        assert value == Decimal(observation["upper"])
        is_feasible = value < threshold if bound["operator"] == "<" else value <= threshold
        assert check["status"] == ("CERTAIN_PASS" if is_feasible else "CERTAIN_FAIL")
        assert check["measurement_sha256"] == digest(observation)
        known.append({"option": option["label"], "amount": str(value), "verdict": check["status"]})
    return {"method": GATE, "sources": gate["sources"], "constraint_sha256": digest(bound), "check": known}


async def replay(client):
    original = await client.request("start", {"question": QUESTION})
    context = await client.request("confirm", confirm_context(original))
    preview = await client.request("turn", {**bind(context), "text": CURRENCY})
    assert preview["analysis"] is None
    confirmed = await client.request("confirm_joint_currency", confirm_currency(preview))
    first = verify_gate(confirmed, CONSTRAINT)
    assert [row["amount"] for row in first["check"]] == ["4000", "3900"]
    old = confirmed["claims"][-1]
    draft = await client.request("turn", {**bind(confirmed), "text": EDIT})
    assert draft["analysis"] is None
    revised = await client.request("confirm", {**bind(draft), "accept_context": True,
        "corrections": [{"claim_id": draft["claims"][-1]["id"], "supersedes": old["id"]}]})
    second = verify_gate(revised, CONSTRAINT)
    assert [row["verdict"] for row in first["check"]] == ["CERTAIN_FAIL", "CERTAIN_PASS"]
    assert [row["verdict"] for row in second["check"]] == ["CERTAIN_FAIL", "CERTAIN_FAIL"]
    assert first["constraint_sha256"] != second["constraint_sha256"]
    await client.request("end", bind(revised))

    initial = await client.request("start", {"question": MISSING})
    incomplete = await client.request("confirm", confirm_context(initial))
    unknown = verify_gate(incomplete, "talk-duration_walk_max")
    assert unknown["check"][1]["verdict"] == "UNKNOWN"
    await client.request("end", bind(incomplete))
    return {"confirmed": first, "revised": second, "missing_measurement": unknown}


async def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("model", type=Path)
    parser.add_argument("sha256")
    args = parser.parse_args()
    result = {}
    for transport in (authenticated_api, offline_cli):
        async with transport(args.model.resolve(), args.sha256) as client:
            result[transport.__name__] = await replay(client)
    assert result["authenticated_api"] == result["offline_cli"]
    print(json.dumps(result, ensure_ascii=False, sort_keys=True, indent=2))


if __name__ == "__main__":
    asyncio.run(main())
