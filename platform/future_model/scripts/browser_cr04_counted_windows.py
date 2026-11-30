"""View the fixed counted-window and rejected-upper-bound receipts in Chromium."""

import argparse
import json
from pathlib import Path
import shutil
from tempfile import TemporaryDirectory

from playwright.sync_api import expect, sync_playwright

from browser_v06 import browser_session, connect
from browser_v08 import button, post_ui
from verify_cr04_counted_windows import episodes


API = "/api/v9/decisions"


def verify(page, url, token, turns, *, rejected):
    connect(page, url, token, version=None)
    page.get_by_role("textbox", name="你的决策问题", exact=True).fill(turns[0])
    started, _ = post_ui(page, API, "start", button(page, "开始对话").click)
    region = page.get_by_role("region", name="语句中的时间范围")
    reply = page.get_by_role("textbox", name="补充或修正", exact=True)
    if rejected:
        expect(region).to_have_count(0)
        reply.fill(turns[1])
        reviewed, _ = post_ui(page, API, "turn", button(page, "发送").click)
        expect(region).to_contain_text("A一年最多一次也不行")
        expect(region).to_contain_text("这项上限已被否定")
        assert reviewed["claims"] == started["claims"] and reviewed["analysis"] is None
    else:
        expect(region).to_contain_text("四周最多十小时")
        expect(region).to_contain_text("起止日期待核对")
        assert started["analysis"] is None
    expect(region.get_by_role("button")).to_have_count(0)
    reply.fill("未来四周最多十小时。")
    post_ui(page, API, "turn", button(page, "发送").click)
    expect(region).to_have_count(0)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("model", type=Path)
    parser.add_argument("sha256")
    parser.add_argument("--chromium", default=shutil.which("chromium"))
    args = parser.parse_args()
    options = ("--candidate-model", str(args.model.resolve()), "--candidate-sha256", args.sha256)
    cases = episodes()
    with TemporaryDirectory(prefix="ph-cr04-counted-windows-browser-") as directory, sync_playwright() as playwright:
        browser = playwright.chromium.launch(executable_path=args.chromium, headless=True,
                                               args=["--no-sandbox", "--disable-dev-shm-usage"])
        try:
            for name, turns in cases.items():
                with browser_session(browser, Path(directory) / name, serve_options=options) as (page, url, token, _):
                    verify(page, url, token, turns, rejected=name == "L02")
        finally:
            browser.close()
    print(json.dumps({"unanchored_window_visible": True, "rejected_bound_visible": True,
                      "explicit_window_keeps_its_existing_display": True, "no_action_controls": True},
                     ensure_ascii=False, sort_keys=True, indent=2))


if __name__ == "__main__":
    main()
