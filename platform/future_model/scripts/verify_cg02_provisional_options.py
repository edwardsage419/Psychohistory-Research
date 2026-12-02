"""Replay explicitly replacing a provisional option and its dependent calculation."""

import argparse
import asyncio
import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from evaluate_v07_public import CORPORA, bind, load_corpus
from verify_cr04_option_replacement import MEASUREMENTS, NEW, OLD, OP, screening
from verify_v14_runtime import authenticated_api, offline_cli


async def replay(client, original, change):
    initial = await client.request("start", {"question": original})
    preview = await client.request("turn", {**bind(initial), "text": change})
    review = preview["semantic"]["turns"][-1]["option_replacement_review"]
    assert review["prior_status"] == "PROVISIONAL" and preview["options"] == initial["options"]
    assert review["prior_origin"]["source_revision"] == initial["revision"]
    assert review["prior_origin"]["raw_sha256"] == hashlib.sha256(original.encode()).hexdigest()
    assert review["old"]["source"] == OLD and review["new"]["source"] == NEW
    ack = await client.request("turn", {**bind(preview), "text": "对。"})
    assert ack["options"] == initial["options"] and ack["analysis"] is None
    await client.request("end", bind(ack))

    initial = await client.request("start", {"question": original})
    measured = await client.request("turn", {**bind(initial), "text": MEASUREMENTS})
    pending = await client.request("turn", {**bind(measured), "text": change})
    review = pending["semantic"]["turns"][-1]["option_replacement_review"]
    after = await client.request(OP, {**bind(pending), "confirmed": True,
                                "candidate_id": review["candidate_id"], "prior_option_id": review["prior_id"],
                                "source_revision": review["source_revision"]})
    labels = {item["label"]: item["status"] for item in after["options"]}
    assert labels == {"留在维修部": "PROVISIONAL", NEW: "PROVISIONAL"}
    [old_claim] = [item for item in after["claims"] if item["subject"] == OLD]
    assert old_claim["value"] == "4" and old_claim["status"] == "OBSOLETE"
    assert after["analysis"] is None and not after["selected_option_id"]
    assert after["semantic"]["turns"][-1]["reference_pair"] is None
    confirmed = await client.request("confirm", {**bind(after), "accept_context": True,
        "option_ids": [option["id"] for option in after["options"]],
        "claim_ids": [claim["id"] for claim in after["claims"] if claim["status"] == "PROVISIONAL"]})
    before_measurement = screening(confirmed)
    assert before_measurement == {"留在维修部": "ACCEPT", NEW: "UNRESOLVED"}
    new_measure = await client.request("turn", {**bind(confirmed), "text": f"{NEW}每周到岗三天。"})
    resolved = await client.request("confirm", {**bind(new_measure), "accept_context": True,
        "claim_ids": [claim["id"] for claim in new_measure["claims"] if claim["status"] == "PROVISIONAL"]})
    after_measurement = screening(resolved)
    assert after_measurement == {"留在维修部": "ACCEPT", NEW: "REJECT"}
    await client.request("end", bind(resolved))
    return {"prior_origin": review["prior_origin"], "bare_ack_preserved": True, "replacement_options": labels,
            "retired_measurement": old_claim["status"], "confirmed_without_measurement": before_measurement,
            "confirmed_with_new_measurement": after_measurement}


def verify_browser(model, digest, executable, original, change):
    from playwright.sync_api import expect, sync_playwright

    from browser_v06 import browser_session, connect
    from browser_v08 import button, post_ui, session

    prefix = "/api/v9/decisions"
    options = ("--candidate-model", str(model), "--candidate-sha256", digest)
    with TemporaryDirectory(prefix="ph-cg02-provisional-options-") as directory, sync_playwright() as playwright:
        browser = playwright.chromium.launch(executable_path=executable, headless=True,
                                              args=["--no-sandbox", "--disable-dev-shm-usage"])
        try:
            with browser_session(browser, Path(directory) / "workspace", serve_options=options) as (page, url, token, _):
                connect(page, url, token, version=None)
                page.get_by_role("textbox", name="你的决策问题", exact=True).fill(original)
                post_ui(page, prefix, "start", button(page, "开始对话").click)
                reply = page.get_by_role("textbox", name="补充或修正", exact=True)
                reply.fill(change)
                pending = post_ui(page, prefix, "turn", button(page, "发送").click)[0]
                review = pending["semantic"]["turns"][-1]["option_replacement_review"]
                region = page.get_by_role("region", name="核对方案替换")
                control = button(region, f"将待核对的「{OLD}」替换为「{NEW}」")
                view, request = post_ui(page, prefix, OP, control.click)
                assert request == {**session(pending), "candidate_id": review["candidate_id"],
                                   "source_revision": review["source_revision"], "prior_option_id": review["prior_id"],
                                   "confirmed": True}
                assert view["analysis"] is None and all(item["status"] == "PROVISIONAL" for item in view["options"])
                expect(region).to_have_count(0)
                expect(reply).to_be_focused()
                response = page.request.post(f"{url}{prefix}/{OP}", data=request,
                                             headers={"Authorization": f"Bearer {token}"})
                assert response.status == 422
                return {"provisional_count": len(view["options"]), "stale_status": response.status, "reply_focus": True}
        finally:
            browser.close()


async def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("model", type=Path)
    parser.add_argument("sha256")
    parser.add_argument("--chromium")
    args = parser.parse_args()
    [case] = [row for source in CORPORA for row in load_corpus(*source) if row["id"] == "S01"]
    original, change = (row["text"] for row in case["turns"])
    results = {}
    for transport in (authenticated_api, offline_cli):
        async with transport(args.model.resolve(), args.sha256) as client:
            results[transport.__name__] = await replay(client, original, change)
    assert results["authenticated_api"] == results["offline_cli"]
    canonical = json.dumps(results, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    receipt = {"sha256": hashlib.sha256(canonical.encode()).hexdigest(), **results}
    if args.chromium:
        receipt["browser"] = await asyncio.to_thread(
            verify_browser, args.model.resolve(), args.sha256, args.chromium, original, change,
        )
    print(json.dumps(receipt, ensure_ascii=False, sort_keys=True, indent=2))


if __name__ == "__main__":
    asyncio.run(main())
