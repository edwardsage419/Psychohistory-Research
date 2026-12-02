"""Exercise source-bound currency confirmation on authenticated API, offline CLI and Chromium."""

import argparse
import asyncio
import json
from pathlib import Path
import shutil
from tempfile import TemporaryDirectory

from evaluate_v07_public import bind
from verify_v14_runtime import authenticated_api, offline_cli


QUESTION = (
    "我该选「方案甲」，还是「方案乙」？房租加停车每月必须低于四千。"
    "方案甲：每月房租3600元，停车费每月400元。方案乙：每月房租3600元，停车费每月300元。"
    "方案甲每周到岗1天。方案乙每周到岗2天。"
)
CURRENCY = "房租加停车合计上限的币种是人民币。"
EDIT = "改成房租加停车每月少于3800元。"
OPERATION = "confirm_joint_currency"


def confirm_context(view):
    return {**bind(view), "claim_ids": [item["id"] for item in view["claims"]],
            "option_ids": [item["id"] for item in view["options"]], "accept_context": True}


def confirm_currency(view):
    preview = view["semantic"]["turns"][-1]["joint_currency_review"]
    return {**bind(view), "candidate_id": preview["currency_anchor"]["id"],
            "source_revision": preview["source_revision"], "prior_obligation_id": preview["prior"]["id"],
            "prior_source_revision": preview["prior"]["revision"], "confirmed": True}


def verified_gate(view, threshold, status):
    assert not view["semantic"]["blocking_obligations"]
    key = "talk-rent_parking_max"
    [constraint] = [item for item in view["state"]["constraints"] if item["id"] == key]
    actual = {"operator": constraint["operator"], "threshold": constraint["threshold"],
              "unit": constraint["unit"], "horizon": constraint["horizon"],
              "measurements": [item["measurements"][key]["lower"] for item in view["state"]["options"]],
              "verdicts": [item["status"] for item in view["analysis"]["feasibility"]]}
    assert actual == {"operator": "<", "threshold": threshold, "unit": "元/月", "horizon": "每月",
                      "measurements": ["4000", "3900"], "verdicts": status}
    return actual


async def replay(client):
    original = await client.request("start", {"question": QUESTION})
    context = await client.request("confirm", confirm_context(original))
    preview = await client.request("turn", {**bind(context), "text": CURRENCY})
    assert preview["analysis"] is None and preview["claims"] == context["claims"]
    confirmed = await client.request(OPERATION, confirm_currency(preview))
    initial_gate = verified_gate(confirmed, "4000", ["REJECT", "ACCEPT"])
    old = confirmed["claims"][-1]
    origins = old["metadata"]["numeric_qualification"]
    assert origins["original"]["anchor"]["source"] == "房租加停车每月必须低于四千"
    assert origins["qualification"]["anchor"]["source"] == "人民币"
    draft = await client.request("turn", {**bind(confirmed), "text": EDIT})
    assert draft["analysis"] is None
    new = draft["claims"][-1]
    revised = await client.request("confirm", {**bind(draft), "accept_context": True,
                                   "corrections": [{"claim_id": new["id"], "supersedes": old["id"]}]})
    revised_gate = verified_gate(revised, "3800", ["REJECT", "REJECT"])
    assert revised["claims"][-2]["status"] == "SUPERSEDED" and revised["claims"][-1]["supersedes"] == old["id"]
    withdrawn = await client.request("withdraw_evidence", {**bind(revised), "claim_ids": [new["id"]], "confirmed": True})
    assert not withdrawn["semantic"]["blocking_obligations"]
    assert all(item["id"] != "talk-rent_parking_max" for item in withdrawn["state"]["constraints"])
    assert withdrawn["claims"][-1]["status"] == "WITHDRAWN"
    await client.request("end", bind(withdrawn))
    return {"origins": origins, "initial_gate": initial_gate, "revised_gate": revised_gate, "withdrawal": "WITHDRAWN"}


async def transports(model, digest):
    results = {}
    for entry in (authenticated_api, offline_cli):
        async with entry(model, digest) as client:
            results[entry.__name__] = await replay(client)
    assert results["authenticated_api"] == results["offline_cli"]
    return results


def browser(model, digest, executable):
    from playwright.sync_api import expect, sync_playwright

    from browser_v06 import browser_session, connect
    from browser_v08 import button, post_ui
    from verify_cr05_currency_followup import public_original

    with TemporaryDirectory(prefix="ph-cg02-currency-browser-") as directory, sync_playwright() as playwright:
        chromium = playwright.chromium.launch(executable_path=executable, headless=True,
                                              args=["--no-sandbox", "--disable-dev-shm-usage"])
        try:
            options = ("--candidate-model", str(model), "--candidate-sha256", digest)
            with browser_session(chromium, Path(directory) / "workspace", serve_options=options) as (page, url, token, _):
                connect(page, url, token, version=None)
                prefix = "/api/v9/decisions"
                page.get_by_role("textbox", name="你的决策问题", exact=True).fill(public_original())
                original, _ = post_ui(page, prefix, "start", button(page, "开始对话").click)
                reply = page.get_by_role("textbox", name="补充或修正", exact=True)
                reply.fill(CURRENCY)
                preview, _ = post_ui(page, prefix, "turn", button(page, "发送").click)
                assert original["claims"] == preview["claims"]
                region = page.get_by_role("region", name="合计上限的币种补充")
                expect(region).to_contain_text("「人民币」对应原上限「房租加停车每月最多四千」")
                checked, _ = post_ui(page, prefix, OPERATION,
                                     region.get_by_role("button", name="确认合计上限以人民币计").click)
                expect(region).to_have_count(0)
                assert not checked["semantic"]["blocking_obligations"]
                [claim] = [item for item in checked["claims"] if item["field"] == "rent_parking_max"]
                assert (claim["operator"], claim["value"], claim["unit"], claim["status"]) == (
                    "<=", "4000", "yuan/month", "USER_CONFIRMED",
                )
                assert checked["analysis"] is None
        finally:
            chromium.close()
    return {"both_sources_visible": True, "inclusive_bound_confirmed": True, "no_unprompted_full_analysis": True}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("model", type=Path)
    parser.add_argument("sha256")
    parser.add_argument("--browser", action="store_true")
    parser.add_argument("--chromium", default=shutil.which("chromium"))
    args = parser.parse_args()
    model = args.model.resolve()
    result = asyncio.run(transports(model, args.sha256))
    if args.browser:
        result["chromium"] = browser(model, args.sha256, args.chromium)
    print(json.dumps(result, ensure_ascii=False, sort_keys=True, indent=2))


if __name__ == "__main__":
    main()
