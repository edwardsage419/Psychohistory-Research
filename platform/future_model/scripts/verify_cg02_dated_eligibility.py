"""Recompute source-traced eligibility deadlines over authenticated API and offline CLI."""

import argparse
import asyncio
from datetime import UTC, date, datetime
from hashlib import sha256
import json
from pathlib import Path
from unittest.mock import patch

from evaluate_v07_public import bind
from psychohistory.decision_conversation import ConversationHub
from verify_cr12_budget_edit_transport import assert_rejected
import verify_v14_runtime as transports


NOW = datetime(2026, 12, 12, tzinfo=UTC)
CASES = (
    ("included_day", "如果我错过「蓝桥申请」的截止日期，就会失去申请资格。",
     "「蓝桥申请」的截止日期为2026年12月10日（含当天）。", "我在2026年12月10日提交了「蓝桥申请」。", "<="),
    ("excluded_day", "如果我超过「桦谷投标」的截止日期，就会被取消投标资格。",
     "「桦谷投标」的截止日期是2026-12-10(不包含当天)。", "我于2026-12-10已提交「桦谷投标」。", "<"),
    ("late_submission", "如果我错过「蓝桥申请」的截止日期，就会失去申请资格。",
     "「蓝桥申请」的截止日期为二〇二六年十二月十日（含当天）。", "我在2026年12月11日提交了「蓝桥申请」。", "<="),
)


def fixed_clock(constructor):
    def build(*args, **kwargs):
        return constructor(*args, **{**kwargs, "clock": lambda: NOW})
    return build


def source_roles(receipt, raws):
    result = {}
    for (role, item), (raw, revision) in zip(receipt.items(), raws, strict=True):
        digest = sha256(raw.encode()).hexdigest()
        assert (item["raw_sha256"], item["revision"]) == (digest, revision)
        for anchor in item.values():
            if not isinstance(anchor, dict) or "span" not in anchor:
                continue
            start, end = (anchor["span"][key] for key in ("start", "end"))
            assert anchor["source"] == raw[start:end]
            assert anchor["id"] == sha256(f"{digest}:{start}:{end}".encode()).hexdigest()[:24]
        result[role] = item
    return result


async def replay(client):
    results = {}
    operation = "evaluate_eligibility_consequence"
    for name, rule, cutoff, submission, operator in CASES:
        first = await client.request("start", {"question": rule})
        second = await client.request("turn", {**bind(first), "text": cutoff})
        third = await client.request("turn", {**bind(second), "text": submission})
        preview = third["semantic"]["deadline_eligibility"]
        assert third["analysis"] is None and not third["claims"] and not third["state"]["constraints"]
        selector = {key: preview[key] for key in ("candidate_id", "source_revision")}
        await assert_rejected(client, operation, third, http_status=403, **selector)
        await assert_rejected(client, operation, third, http_status=422, **(selector | {"candidate_id": "0" * 24}),
                              confirmed=True)
        computed = await client.request(operation, {**bind(third), **selector, "confirmed": True})
        anchors = source_roles({role: computed["sources"][role] for role in ("rule", "deadline", "submission")},
                               [(raw, view["revision"]) for raw, view in zip((rule, cutoff, submission),
                                                                           (first, second, third), strict=True)])
        due, occurred = (date.fromisoformat(anchors[key]["day"]) for key in ("deadline", "submission"))
        on_time = occurred <= due if operator == "<=" else occurred < due
        expected = "DOES_NOT_APPLY" if on_time else "APPLIES"
        assert (computed["operator"], computed["status"], preview["preliminary"]["status"]) == (operator, expected, expected)
        assert computed["basis"] == "USER_CONFIRMED_INPUTS" and computed["authority"] == "NONE"
        assert preview["preliminary"]["basis"] == "RAW_SOURCE_CONDITIONAL"
        newer = await client.request("turn", {**bind(third), "text": "请另看一个问题。"})
        assert not newer["semantic"].get("deadline_eligibility")
        await assert_rejected(client, operation, newer, http_status=422, **selector, confirmed=True)
        await client.request("end", bind(newer))
        results[name] = {"operator": operator, "status": expected, "sources": anchors}
    return results


async def native(model, digest, *, replay=replay):
    with patch.object(ConversationHub, "__init__", fixed_clock(ConversationHub.__init__)):
        async with transports.authenticated_api(model, digest) as client:
            api = await replay(client)
    setup = (
        'sys.path.insert(0, "scripts")\n'
        'from verify_cg02_dated_eligibility import ConversationHub, fixed_clock\n'
        'ConversationHub.__init__ = fixed_clock(ConversationHub.__init__)\n'
    )
    bootstrap = transports.OFFLINE_BOOTSTRAP.replace("runpy.run_module", setup + "runpy.run_module", 1)
    with patch.object(transports, "OFFLINE_BOOTSTRAP", bootstrap):
        async with transports.offline_cli(model, digest) as client:
            cli = await replay(client)
    assert api == cli
    result = {"authenticated_api": api, "offline_cli": cli}
    encoded = json.dumps(result, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()
    return {**result, "sha256": sha256(encoded).hexdigest()}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("model", type=Path)
    parser.add_argument("sha256")
    args = parser.parse_args()
    print(json.dumps(asyncio.run(native(args.model.resolve(), args.sha256)), ensure_ascii=False, sort_keys=True, indent=2))
