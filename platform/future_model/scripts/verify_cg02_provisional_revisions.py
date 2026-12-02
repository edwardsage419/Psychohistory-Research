"""Verify source-bound provisional replacements through native conversation entries."""

import argparse
import asyncio
from decimal import Decimal
from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from evaluate_v07_public import bind
from verify_v14_runtime import authenticated_api, offline_cli


OPTIONS = "我想在「方案甲」和「方案乙」之间选一个。"
CASES = {
    "cost_max": ("方案甲费用480元。方案乙费用440元。预算不能超过500元。", "预算上限改为450元。", "450", ["480", "440"]),
    "accuracy_min": ("方案甲：准确率95%。方案乙：准确率90%。准确率必须不低于90%。", "准确率下限改为92%。", "0.92", ["0.95", "0.9"]),
    "transport_distance_max": ("方案甲：运输距离1.1米。方案乙：运输距离1.3米。运输距离不能超过1米。",
                               "运输距离上限改为一米二。", "1.2", ["1.1", "1.3"]),
}


async def replay(client):
    cases = {}
    for field, (facts, correction, value, readings) in CASES.items():
        view = await client.request("start", {"question": OPTIONS + facts})
        [original] = [item for item in view["claims"] if item["field"] == field]
        view = await client.request("turn", {**bind(view), "text": original["source"] + "。"})
        view = await client.request("turn", {**bind(view), "text": correction})
        [review] = view["semantic"]["pending_proposal_replacements"]
        assert review["available"] and review["prior_claim_id"] == original["id"]
        claims = view["claims"]
        for text, available in (("对。", True), (original["source"] + "。", False), (correction, True)):
            view = await client.request("turn", {**bind(view), "text": text})
            assert view["claims"] == claims and view["analysis"] is None and view["summary"]["focus"] is None
            assert view["semantic"]["pending_proposal_replacements"] == [{**review, "available": available}]
        view = await client.request("confirm", {**bind(view), "accept_context": True,
            "claim_ids": [row["id"] for row in view["claims"] if row["kind"] == "measurement"],
            "option_ids": [row["id"] for row in view["options"]], "corrections": [
                {"claim_id": review["replacement_claim_id"], "supersedes": original["id"], "replace_provisional": True}]})
        retired, active = (next(row for row in view["claims"] if row["id"] == identity)
                           for identity in (original["id"], review["replacement_claim_id"]))
        assert retired["status"] == "OBSOLETE" and retired["confirmed_at"] is None
        assert active["status"] == "USER_CONFIRMED" and active["replaces_proposal"] == retired["id"] and not active["supersedes"]
        assert active["proposal_replacement_revision"] > active["source_revision"]
        [constraint] = view["state"]["constraints"]
        key, operator = constraint["id"], constraint["operator"]
        assert key == f"talk-{field}" and constraint["threshold"] == value
        assert [item["measurements"][key]["lower"] for item in view["state"]["options"]] == readings
        statuses = [row["status"] for row in view["analysis"]["feasibility"]]
        predicate = Decimal.__ge__ if operator == ">=" else Decimal.__le__
        assert operator in {">=", "<="} and statuses == [
            "ACCEPT" if predicate(Decimal(reading), Decimal(value)) else "REJECT" for reading in readings]
        view = await client.request("withdraw_evidence", {**bind(view), "claim_ids": [active["id"]], "confirmed": True})
        assert all(item["id"] != key for item in view["state"]["constraints"])
        assert next(item for item in view["claims"] if item["id"] == retired["id"])["status"] == "OBSOLETE"
        cases[field] = {"prior": retired["source"], "replacement": active["source"], "operator": operator,
                        "value": value, "observations": readings, "statuses": statuses, "after_withdrawal": "NO_ACTIVE_BOUND"}
        await client.request("end", bind(view))
    return cases


def verify_browser(model, digest, executable):
    from playwright.sync_api import expect, sync_playwright
    from browser_v06 import browser_session, connect
    from browser_v08 import button, post_ui

    prefix = "/api/v9/decisions"
    options = ("--candidate-model", str(model), "--candidate-sha256", digest)
    facts, correction, _, _ = CASES["cost_max"]
    with TemporaryDirectory(prefix="ph-cg02-provisional-revision-") as directory, sync_playwright() as playwright:
        browser = playwright.chromium.launch(executable_path=executable, headless=True,
                                              args=["--no-sandbox", "--disable-dev-shm-usage"])
        try:
            with browser_session(browser, Path(directory) / "workspace", serve_options=options) as (page, url, token, _):
                connect(page, url, token, version=None)
                page.get_by_role("textbox", name="你的决策问题", exact=True).fill(OPTIONS + facts)
                post_ui(page, prefix, "start", button(page, "开始对话").click)
                reply = page.get_by_role("textbox", name="补充或修正", exact=True)
                reply.fill(correction)
                preview, _ = post_ui(page, prefix, "turn", button(page, "发送").click)
                [review] = preview["semantic"]["pending_proposal_replacements"]
                region = page.get_by_role("region", name="核对待确认数值的更正")
                expect(region).to_contain_text("预算不能超过500元")
                expect(region).to_contain_text("预算上限改为450元")
                action = region.get_by_role("button", name="确认更正为", exact=False)
                view, request = post_ui(page, prefix, "confirm", action.click)
                assert request["corrections"] == [{"claim_id": review["replacement_claim_id"],
                    "supersedes": review["prior_claim_id"], "replace_provisional": True}]
                assert view["analysis"] is None
                form = page.get_by_role("form", name="核对与确认")
                form.get_by_role("checkbox", name="我已说明本次目的和硬约束").check()
                form.get_by_role("checkbox", name="我已核对本组理解").check()
                final, _ = post_ui(page, prefix, "confirm", button(form, "确认本组理解").click)
                assert [row["status"] for row in final["analysis"]["feasibility"]] == ["REJECT", "ACCEPT"]
                return {"exact_source_pair_visible": True, "screening": ["REJECT", "ACCEPT"]}
        finally:
            browser.close()


async def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("model", type=Path)
    parser.add_argument("sha256")
    parser.add_argument("--chromium")
    args = parser.parse_args()
    model = args.model.resolve()
    receipts = {}
    for transport in (authenticated_api, offline_cli):
        async with transport(model, args.sha256) as client:
            receipts[transport.__name__] = await replay(client)
    assert receipts["authenticated_api"] == receipts["offline_cli"]
    body = json.dumps(receipts, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    result = {"sha256": sha256(body.encode()).hexdigest(), **receipts}
    if args.chromium:
        result["browser"] = await asyncio.to_thread(verify_browser, model, args.sha256, args.chromium)
    print(json.dumps(result, ensure_ascii=False, sort_keys=True, indent=2))


if __name__ == "__main__":
    asyncio.run(main())
