"""Verify the local Chromium flow after explicit temporary-analysis withdrawal."""

import argparse
import json
from pathlib import Path
import shutil
from tempfile import TemporaryDirectory

from playwright.sync_api import expect, sync_playwright

from browser_v06 import browser_session, connect
from browser_v08 import button, post_ui, session
from verify_cr07_temporary_withdrawal import QUESTION, WITHDRAW


API = "/api/v9/decisions"


def verify(page, url, token):
    connect(page, url, token, version=None)
    new_question = page.get_by_role("textbox", name="你的决策问题", exact=True)
    new_question.fill(QUESTION)
    post_ui(page, API, "start", button(page, "开始对话").click)
    form = page.get_by_role("form", name="核对与确认")
    form.get_by_role("checkbox", name="我已说明本次目的和硬约束").check()
    form.get_by_role("checkbox", name="我已核对本组理解").check()
    before, _ = post_ui(page, API, "confirm", button(form, "确认本组理解").click)
    assert before["analysis"] is not None
    headers = {"Authorization": f"Bearer {token}"}
    external = page.request.post(f"{url}{API}/analyze", data=session(before), headers=headers)
    assert external.ok and external.json()["revision"] == before["revision"] + 1

    page.get_by_role("textbox", name="补充或修正", exact=True).fill(WITHDRAW)
    stopped, _ = post_ui(page, API, "turn", button(page, "发送").click)
    assert stopped["temporary_analysis_withdrawn"] and not stopped["claims"]
    assert stopped["revision"] == before["revision"] + 2
    status = page.get_by_role("region", name="临时分析已停止")
    expect(status).to_be_visible()
    expect(page.get_by_text(QUESTION, exact=True)).to_have_count(0)
    expect(page.get_by_role("textbox", name="补充或修正", exact=True)).to_have_count(0)
    restart = button(status, "开始新决策")
    expect(restart).to_be_focused()
    old = page.request.post(f"{url}{API}/analyze", data=session(before), headers=headers)
    assert old.status == 422
    restart.press("Enter")
    expect(new_question).to_be_focused()
    expect(new_question).to_have_value("")
    new_question.fill("我怎样安排明天的复习？")
    fresh, _ = post_ui(page, API, "start", button(page, "开始对话").click)
    assert fresh["session_instance"] != stopped["session_instance"] and not fresh.get("temporary_analysis_withdrawn")
    return {"old_request_status": old.status, "fresh_session": True, "empty_entry": True, "keyboard_focus": True,
            "previous_revision_withdrawal": True}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("model", type=Path)
    parser.add_argument("sha256")
    parser.add_argument("--chromium", default=shutil.which("chromium"))
    args = parser.parse_args()
    options = ("--candidate-model", str(args.model.resolve()), "--candidate-sha256", args.sha256)
    with TemporaryDirectory(prefix="ph-cr07-withdrawal-browser-") as directory, sync_playwright() as playwright:
        browser = playwright.chromium.launch(executable_path=args.chromium, headless=True,
                                               args=["--no-sandbox", "--disable-dev-shm-usage"])
        try:
            with browser_session(browser, Path(directory) / "workspace", serve_options=options) as (page, url, token, _):
                result = verify(page, url, token)
        finally:
            browser.close()
    print(json.dumps(result, sort_keys=True, indent=2))


if __name__ == "__main__":
    main()
