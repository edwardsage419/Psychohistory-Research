"""Verify the local Chromium path for a source-bound qualitative goal."""

import argparse
import json
from pathlib import Path
import shutil
from tempfile import TemporaryDirectory

from playwright.sync_api import expect, sync_playwright

from browser_v06 import browser_session, connect
from browser_v08 import button, post_ui, session
from evaluate_v07_public import CORPORA, load_corpus
from verify_cr04_obligation_softening import OP, QUESTION, selection
from verify_cr04_option_replacement import screening


API = "/api/v9/decisions"


def verify(page, url, token):
    connect(page, url, token, version=None)
    [episode] = [row for source in CORPORA for row in load_corpus(*source) if row["id"] == "S10"]
    change = episode["turns"][-1]["text"]
    page.get_by_role("textbox", name="你的决策问题", exact=True).fill(QUESTION)
    post_ui(page, API, "start", button(page, "开始对话").click)
    reply = page.get_by_role("textbox", name="补充或修正", exact=True)

    def confirm_context():
        form = page.get_by_role("form", name="核对与确认")
        form.get_by_role("checkbox", name="我已说明本次目的和硬约束").check()
        form.get_by_role("checkbox", name="我已核对本组理解").check()
        return post_ui(page, API, "confirm", button(form, "确认本组理解").click)[0]

    before = confirm_context()
    assert before["analysis"] is None and before["semantic"]["blocking_obligations"]
    reply.fill(change)
    pending, _ = post_ui(page, API, "turn", button(page, "发送").click)
    region = page.get_by_role("region", name="核对条件变更")
    confirm = button(region, "确认将「每周至少保留半天」作为目标")
    applied, request = post_ui(page, API, OP, lambda: confirm.press("Enter"))
    assert request == {**session(pending), **selection(pending), "confirmed": True}
    assert applied["analysis"] is None and not applied["semantic"]["blocking_obligations"]
    expect(region).to_have_count(0)
    expect(reply).to_be_focused()
    expired = page.request.post(f"{url}{API}/{OP}", data=request, headers={"Authorization": f"Bearer {token}"})
    assert expired.status == 422
    checked = confirm_context()
    assert screening(checked) == {"方案甲": "ACCEPT", "方案乙": "REJECT"}
    reply.fill("每周至少保留半天。")
    restated, _ = post_ui(page, API, "turn", button(page, "发送").click)
    assert restated["analysis"] is None and restated["semantic"]["blocking_obligations"]
    expect(region).to_have_count(0)
    return {"budget_comparison": screening(checked), "restated_hard_bound_retained": True,
            "expired_request_status": expired.status, "focus_in_reply": True}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("model", type=Path)
    parser.add_argument("sha256")
    parser.add_argument("--chromium", default=shutil.which("chromium"))
    args = parser.parse_args()
    options = ("--candidate-model", str(args.model.resolve()), "--candidate-sha256", args.sha256)
    with TemporaryDirectory(prefix="ph-cr04-softening-browser-") as directory, sync_playwright() as playwright:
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
