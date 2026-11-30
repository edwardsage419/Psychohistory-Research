"""Verify explicit option replacement in the local Chromium workbench."""

import argparse
import json
from pathlib import Path
import shutil
from tempfile import TemporaryDirectory

from playwright.sync_api import expect, sync_playwright

from browser_v06 import browser_session, connect
from browser_v08 import button, post_ui, session
from diagnose_cr04_option_replacement import MEASUREMENTS, NEW, OLD
from evaluate_v07_public import CORPORA, load_corpus
from verify_cr04_option_replacement import OP, screening


API = "/api/v9/decisions"


def verify(page, url, token):
    connect(page, url, token, version=None)
    [episode] = [row for source in CORPORA for row in load_corpus(*source) if row["id"] == "S01"]
    first, change = [row["text"] for row in episode["turns"]]
    page.get_by_role("textbox", name="你的决策问题", exact=True).fill(first)
    post_ui(page, API, "start", button(page, "开始对话").click)
    reply = page.get_by_role("textbox", name="补充或修正", exact=True)
    region = page.get_by_role("region", name="核对方案替换")

    def say(text):
        reply.fill(text)
        return post_ui(page, API, "turn", button(page, "发送").click)[0]

    def confirm_context():
        form = page.get_by_role("form", name="核对与确认")
        form.get_by_role("checkbox", name="我已说明本次目的和硬约束").check()
        form.get_by_role("checkbox", name="我已核对本组理解").check()
        return post_ui(page, API, "confirm", button(form, "确认本组理解").click)[0]

    say(MEASUREMENTS)
    old = confirm_context()
    assert screening(old) == {"留在维修部": "ACCEPT", OLD: "REJECT"}
    pending = say(change)
    review = pending["semantic"]["turns"][-1]["option_replacement_review"]
    confirm = button(region, f"确认将「{OLD}」替换为「{NEW}」")
    revised, request = post_ui(page, API, OP, lambda: confirm.press("Enter"))
    assert request == {**session(pending), "candidate_id": review["new"]["id"], "source_revision": review["source_revision"],
                       "prior_option_id": review["prior_id"], "confirmed": True}
    assert revised["analysis"] is None and [item["label"] for item in revised["options"]] == ["留在维修部", NEW]
    expect(region).to_have_count(0)
    expect(reply).to_be_focused()
    old_request = page.request.post(f"{url}{API}/{OP}", data=request, headers={"Authorization": f"Bearer {token}"})
    assert old_request.status == 422
    checked = confirm_context()
    assert screening(checked) == {"留在维修部": "ACCEPT", NEW: "UNRESOLVED"}
    options = page.get_by_role("region", name="方案与硬约束")
    expect(options.get_by_role("heading", name=OLD, exact=True)).to_have_count(0)
    expect(options.get_by_role("heading", name=NEW, exact=True)).to_be_visible()
    after_hearsay = say("同事建议留在维修部这项先撤掉，改成另找实习。")
    assert [item["label"] for item in after_hearsay["options"]] == ["留在维修部", NEW]
    expect(region).to_have_count(0)
    return {"before": screening(old), "after": screening(checked), "expired_request_status": old_request.status,
            "focus_in_reply": True, "attribution_withheld": True}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("model", type=Path)
    parser.add_argument("sha256")
    parser.add_argument("--chromium", default=shutil.which("chromium"))
    args = parser.parse_args()
    options = ("--candidate-model", str(args.model.resolve()), "--candidate-sha256", args.sha256)
    with TemporaryDirectory(prefix="ph-cr04-option-browser-") as directory, sync_playwright() as playwright:
        browser = playwright.chromium.launch(executable_path=args.chromium, headless=True,
                                               args=["--no-sandbox", "--disable-dev-shm-usage"])
        try:
            with browser_session(browser, Path(directory) / "workspace", serve_options=options) as (page, url, token, _):
                result = verify(page, url, token)
        finally:
            browser.close()
    print(json.dumps(result, ensure_ascii=False, sort_keys=True, indent=2))


if __name__ == "__main__":
    main()
