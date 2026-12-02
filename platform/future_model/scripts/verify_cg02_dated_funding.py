"""Verify exact named funding timing and an optional cash ledger receipt across both entries."""

import argparse
import asyncio
from datetime import date
import json
from pathlib import Path

from evaluate_v07_public import bind
from verify_cg02_dated_eligibility import native, source_roles
from verify_cr12_budget_edit_transport import assert_rejected


RULE = "「九榆学费」的首期款要靠「蓝桥助学」这笔补助。没到账就付不起。"
DEADLINE = "《九榆学费》的首期款的付款截止日期为二〇二六年十二月十日（含当天）。"
RECEIPT = "我在2026-12-10收到了「蓝桥助学」。"
OPERATION = "evaluate_funding_consequence"
SCOPE = ("如果我错过「蓝桥助学」的截止日期，就会失去申请资格。"
         "「蓝桥助学」的截止日期为2026年12月10日（含当天）。"
         "我在2026-12-11提交了「蓝桥助学」。")


def select(preview):
    return {key: preview[key] for key in ("candidate_id", "source_revision")}


async def replay(client):
    receipts = {}
    for name, due, actual, inclusive in (
        ("included_day", DEADLINE, RECEIPT, True),
        ("excluded_day", DEADLINE.replace("含当天", "不含当天"), RECEIPT, False),
        ("late_receipt", DEADLINE, RECEIPT.replace("12-10", "12-11"), True),
    ):
        views = [await client.request("start", {"question": RULE})]
        for raw in (due, actual):
            views.append(await client.request("turn", {**bind(views[-1]), "text": raw}))
        latest = views[-1]
        preview = latest["semantic"]["funding_timing"]
        assert latest["analysis"] is None and not latest["claims"] and latest["resources"] is None
        selection = select(preview)
        await assert_rejected(client, OPERATION, latest, http_status=403, **selection)
        result = await client.request(OPERATION, {**bind(latest), **selection, "confirmed": True})
        sources = source_roles({role: result["sources"][role] for role in ("rule", "deadline", "receipt")},
                               [(raw, view["revision"]) for raw, view in zip((RULE, due, actual), views, strict=True)])
        deadline_day, receipt_day = (date.fromisoformat(sources[role]["day"]) for role in ("deadline", "receipt"))
        on_time = receipt_day <= deadline_day if inclusive else receipt_day < deadline_day
        expected = "DOES_NOT_APPLY" if on_time else "APPLIES"
        assert preview["preliminary"]["status"] == result["status"] == expected
        assert result["authority"] == "NONE" and not {"balance", "amount", "solvency"}.intersection(result)
        receipts[name] = {"status": expected, "operator": result["operator"], "sources": sources}
        await client.request("end", bind(latest))

    ledger_view = await client.request("start", {"question": SCOPE + RULE + DEADLINE + RECEIPT})
    eligibility, funding = (ledger_view["semantic"][key] for key in ("deadline_eligibility", "funding_timing"))
    assert eligibility["preliminary"]["status"] == "APPLIES" and funding["preliminary"]["status"] == "DOES_NOT_APPLY"
    await assert_rejected(client, OPERATION, ledger_view, http_status=422, **select(eligibility), confirmed=True)

    credited = {"id": "actual", "kind": "actual_income", "date": "2026-12-10", "amount": "100",
                "source": RECEIPT}
    estimated = {**credited, "id": "estimate", "kind": "estimated_income"}
    cash = {"currency": "CNY", "opening_balance": "0", "opening_date": "2026-12-01", "covered_through": "2026-12-12",
            "events": [credited, estimated]}
    state = {"as_of": "2026-12-12", "cash": cash}
    ledger_view = await client.request("update_resources", {**bind(ledger_view), "resources": state, "confirmed": True})

    async def verify_link(view, event):
        return await client.request(OPERATION, {
            **bind(view), **select(view["semantic"]["funding_timing"]), "cash_event_id": event, "confirmed": True,
        })

    denied = await verify_link(ledger_view, "estimate")
    checked = await verify_link(ledger_view, "actual")
    assert (denied["status"], denied["reason"]) == ("UNKNOWN", "ACTUAL_RECEIPT_REQUIRED")
    assert checked["status"] == "DOES_NOT_APPLY" and checked["ledger_receipt"]["currency"] == "CNY"
    duplicate = {**credited, "id": "repeat"}
    duplicate_state = {**state, "cash": {**cash, "events": [credited, estimated, duplicate]}}
    ledger_view = await client.request("update_resources", {
        **bind(ledger_view), "resources": duplicate_state, "confirmed": True,
    })
    conflict = await verify_link(ledger_view, "actual")
    assert (conflict["status"], conflict["reason"]) == ("UNKNOWN", "AMBIGUOUS_RECEIPT_SOURCE")
    await client.request("end", bind(ledger_view))
    receipts["cash_ledger"] = {"actual": checked["ledger_receipt"], "estimate": denied["reason"],
                               "conflicting_sources": conflict["reason"], "separate_eligibility": "APPLIES"}
    return receipts


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("model", type=Path)
    parser.add_argument("sha256")
    args = parser.parse_args()
    result = asyncio.run(native(args.model.resolve(), args.sha256, replay=replay))
    print(json.dumps(result, ensure_ascii=False, sort_keys=True, indent=2))
