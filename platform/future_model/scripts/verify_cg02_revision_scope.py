"""Verify explicit scope separation and retained revision calculation on native transports."""

import argparse
import asyncio
import json
from pathlib import Path

from evaluate_v07_public import bind
from verify_cg02_currency_confirmation import confirm_context
from verify_v14_runtime import authenticated_api, offline_cli


ORIGINAL = "每周工时最多四十小时。方案甲：每周工时四十小时。方案乙：每周工时三十小时。"
CHANGES = (
    ("如果项目获批，每周工时上限改为三十五小时。", False),
    ("下月每周工时上限改为三十五小时。", False),
    ("工时上限改为三十五小时。", True),
)


def results(view):
    return [item["status"] for item in view["analysis"]["feasibility"]]


async def replay(client):
    receipts = []
    for change, same_scope in CHANGES:
        initial = await client.request("start", {"question": ORIGINAL})
        confirmed = await client.request("confirm", confirm_context(initial))
        assert results(confirmed) == ["ACCEPT", "ACCEPT"]
        [old] = [item for item in confirmed["claims"] if item["field"] == "hours_max"]
        draft = await client.request("turn", {**bind(confirmed), "text": change})
        [edit] = draft["semantic"]["turns"][-1]["edits"]
        assert draft["analysis"] is None
        receipt = {"text": change, "initial_verdicts": results(confirmed), "proposal_status": edit["status"]}
        bound = [item for item in draft["claims"] if item.get("metadata") and (
            item["metadata"].get("revision_binding") or {}
        ).get("prior_claim_id") == old["id"]]
        if same_scope:
            [new] = bound
            assert new["status"] == "PROVISIONAL" and new["value"] == "35"
            current = await client.request("confirm", {**bind(draft), "accept_context": True,
                                        "corrections": [{"claim_id": new["id"], "supersedes": old["id"]}]})
            assert results(current) == ["REJECT", "ACCEPT"]
            receipt["recomputed_verdicts"] = results(current)
        else:
            assert edit["status"] == "UNRESOLVED_TARGET" and edit["review_reason"] == "SCOPE_MISMATCH"
            assert not edit.get("prior_ids") and not bound
            current = await client.request("turn", {**bind(draft), "text": "对。"})
            assert current["analysis"] is None
            assert not any(item["supersedes"] == old["id"] for item in current["claims"])
            receipt["retained_original"] = True
        receipts.append(receipt)
        await client.request("end", bind(current))
    return receipts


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
