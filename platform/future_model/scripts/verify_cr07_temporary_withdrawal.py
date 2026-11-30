"""Verify temporary-analysis withdrawal through authenticated API and socket-denied CLI."""

import argparse
import asyncio
import json
from pathlib import Path

from evaluate_v07_public import bind
from verify_cr12_budget_edit_transport import assert_rejected
from verify_v14_runtime import authenticated_api, offline_cli


QUESTION = "我该选「方案甲」，还是「方案乙」？方案甲每周到岗1天，方案乙每周到岗4天。我每周最多到岗2天。"
WITHDRAW = "我撤回临时分析的许可，之前的对话不要再用于计算。"


async def replay(client):
    initial = await client.request("start", {"question": QUESTION})
    before = await client.request("confirm", {**bind(initial), "accept_context": True,
        "claim_ids": [claim["id"] for claim in initial["claims"] if claim["status"] == "PROVISIONAL"],
        "option_ids": [item["id"] for item in initial["options"]]})
    assert before["analysis"] is not None
    newer = await client.request("analyze", bind(before))
    stopped = await client.request("turn", {**bind(before), "text": WITHDRAW})
    assert stopped["temporary_analysis_withdrawn"] is True
    assert stopped["revision"] == newer["revision"] + 1
    assert stopped["analysis"] is None and stopped["partial_analysis"] is None
    assert not stopped["options"] and not stopped["claims"] and QUESTION not in json.dumps(stopped, ensure_ascii=False)
    assert stopped["dialogue"][0] == {"role": "user", "text": WITHDRAW}
    assert stopped["result"]["layers"]["calculation"]["status"] == "NOT_RUN"
    assert not any(value["authorized"] for value in stopped["purpose_consent"].values())
    assert await client.request("turn", {**bind(before), "text": WITHDRAW}) == stopped
    await assert_rejected(client, "analyze", before, http_status=422)
    await assert_rejected(client, "confirm", stopped, http_status=422, accept_context=True)
    await assert_rejected(client, "turn", stopped, http_status=422, text="对。")
    await assert_rejected(client, "save", stopped, http_status=422, epoch="0" * 32, save_confirmed=True)
    assert await client.request("end", bind(stopped)) == {"status": "ENDED"}

    fresh = await client.request("start", {"question": "我该怎么计划明天的复习？"})
    assert fresh["session_instance"] != stopped["session_instance"]
    assert "temporary_analysis_withdrawn" not in fresh and QUESTION not in json.dumps(fresh, ensure_ascii=False)
    await client.request("end", bind(fresh))
    return {"before": "ANALYZED", "after": "WITHDRAWN", "old_operations_refused": 4, "withdrawal_retry_stable": True,
            "old_claims_returned": 0, "new_session_available": True, "previous_revision_withdrawal": True}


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
    print(json.dumps(result, sort_keys=True, indent=2))


if __name__ == "__main__":
    asyncio.run(main())
