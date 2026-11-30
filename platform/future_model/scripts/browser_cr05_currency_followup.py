"""Read back the real local currency clarification in Chromium."""

import argparse
import json
from pathlib import Path
import shutil
from tempfile import TemporaryDirectory

from playwright.sync_api import expect, sync_playwright

from browser_v06 import browser_session, connect
from browser_v08 import button, post_ui
from verify_cr05_currency_followup import CLARIFICATION, public_original


API = "/api/v9/decisions"


def verify(page, url, token):
    connect(page, url, token, version=None)
    page.get_by_role("textbox", name="你的决策问题", exact=True).fill(public_original())
    initial, _ = post_ui(page, API, "start", button(page, "开始对话").click)
    reply = page.get_by_role("textbox", name="补充或修正", exact=True)
    reply.fill(CLARIFICATION)
    reviewed, _ = post_ui(page, API, "turn", button(page, "发送").click)
    region = page.get_by_role("region", name="合计上限的币种补充")
    expect(region).to_contain_text("「人民币」对应原上限「房租加停车每月最多四千」")
    expect(region).to_contain_text("币种仍待核对")
    expect(region.get_by_role("button")).to_have_count(0)
    assert reviewed["claims"] == initial["claims"] and reviewed["analysis"] is None
    reply.fill("对。")
    acknowledged, _ = post_ui(page, API, "turn", button(page, "发送").click)
    expect(region).to_have_count(0)
    assert acknowledged["claims"] == initial["claims"] and acknowledged["analysis"] is None


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("model", type=Path)
    parser.add_argument("sha256")
    parser.add_argument("--chromium", default=shutil.which("chromium"))
    args = parser.parse_args()
    options = ("--candidate-model", str(args.model.resolve()), "--candidate-sha256", args.sha256)
    with TemporaryDirectory(prefix="ph-cr05-currency-browser-") as directory, sync_playwright() as playwright:
        browser = playwright.chromium.launch(executable_path=args.chromium, headless=True,
                                               args=["--no-sandbox", "--disable-dev-shm-usage"])
        try:
            with browser_session(browser, Path(directory) / "workspace", serve_options=options) as (page, url, token, _):
                verify(page, url, token)
        finally:
            browser.close()
    print(json.dumps({"currency_and_original_visible": True, "remains_pending": True,
                      "acknowledgment_has_no_effect": True}, sort_keys=True, indent=2))


if __name__ == "__main__":
    main()
