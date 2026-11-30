"""Verify the local Chromium explanation when the cancellation condition is unknown."""

import argparse
import json
from pathlib import Path
import shutil
from tempfile import TemporaryDirectory

from playwright.sync_api import expect, sync_playwright

from browser_v06 import browser_session, connect
from browser_v08 import button, post_ui
from verify_cr04_conditional_cancellation import public_turns


API = "/api/v9/decisions"


def verify(page, url, token):
    connect(page, url, token, version=None)
    original, change = public_turns()
    page.get_by_role("textbox", name="你的决策问题", exact=True).fill(original)
    started, _ = post_ui(page, API, "start", button(page, "开始对话").click)
    reply = page.get_by_role("textbox", name="补充或修正", exact=True)
    reply.fill(change)
    reviewed, _ = post_ui(page, API, "turn", button(page, "发送").click)
    region = page.get_by_role("region", name="有条件的安排变更")
    expect(region).to_be_visible()
    expect(region).to_contain_text("如果周五需要加班")
    expect(region).to_contain_text("周五答疑就取消")
    expect(region).to_contain_text("原先考虑「周五参加答疑」")
    expect(region).to_contain_text("请核对具体日期及当日是否需要加班")
    expect(region.get_by_role("button")).to_have_count(0)
    assert reviewed["analysis"] is None and reviewed["claims"] == started["claims"] and reviewed["options"] == started["options"]
    reply.fill("对。")
    later, _ = post_ui(page, API, "turn", button(page, "发送").click)
    expect(region).to_have_count(0)
    assert later["analysis"] is None and later["claims"] == started["claims"] and later["options"] == started["options"]
    return {"source_and_condition_visible": True, "requires_dated_overtime_evidence": True,
            "read_only_and_no_effect_after_acknowledgment": True}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("model", type=Path)
    parser.add_argument("sha256")
    parser.add_argument("--chromium", default=shutil.which("chromium"))
    args = parser.parse_args()
    options = ("--candidate-model", str(args.model.resolve()), "--candidate-sha256", args.sha256)
    with TemporaryDirectory(prefix="ph-cr04-conditional-cancel-browser-") as directory, sync_playwright() as playwright:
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
