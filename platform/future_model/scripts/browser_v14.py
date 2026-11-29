"""Check v0.14 structured proposals in the authenticated browser workbench."""
import argparse
from pathlib import Path
import shutil
from tempfile import TemporaryDirectory

from playwright.sync_api import expect, sync_playwright

from browser_v06 import browser_session, connect
from browser_v11 import start


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("model", type=Path)
    parser.add_argument("sha256")
    parser.add_argument("--chromium", default=shutil.which("chromium"))
    args = parser.parse_args()
    options = ("--candidate-model", str(args.model.resolve()), "--candidate-sha256", args.sha256)
    with TemporaryDirectory(prefix="psy-v14-browser-") as directory, sync_playwright() as playwright:
        browser = playwright.chromium.launch(executable_path=args.chromium, headless=True,
                                             args=["--no-sandbox", "--disable-dev-shm-usage"])
        try:
            with browser_session(browser, Path(directory) / "workspace", serve_options=options) as (page, url, token, _):
                connect(page, url, token, version=None)
                view = start(page, "如果要轮早班，青栎的通勤不能超过四十分钟。朋友说薪资至少有一万元。")
                parsers = view["semantic"]["turns"][-1]["alternative_parses"]
                [candidate] = [item for item in parsers if item["key"] == "structured_zh@0.14.0"]
                assert candidate["authority"] == "NONE" and view["analysis"] is None
                assert [item["reading"] for item in candidate["candidates"]] == ["conditional", "reported"]
                page.get_by_text("实验性数量解读", exact=True).click()
                items = page.locator("details").filter(
                    has=page.get_by_text("实验性数量解读", exact=True)).get_by_role("listitem")
                expect(items.nth(0)).to_contain_text("如果要轮早班")
                expect(items.nth(1)).to_contain_text("转述")
        finally:
            browser.close()
    print("Authenticated Chromium v0.14 candidate, exact guard and reported status: PASS")


if __name__ == "__main__":
    main()
