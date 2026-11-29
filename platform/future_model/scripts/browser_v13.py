"""Check the explicitly opted-in local model through the actual Web workbench."""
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
    with TemporaryDirectory(prefix="ph-v13-browser-") as path, sync_playwright() as playwright:
        browser = playwright.chromium.launch(executable_path=args.chromium, headless=True,
                                             args=["--no-sandbox", "--disable-dev-shm-usage"])
        try:
            with browser_session(browser, Path(path) / "workspace", serve_options=options) as (page, url, token, _):
                connect(page, url, token, version=None)
                text = "苗圃的育苗盒数最高可到16个。"
                view = start(page, text)
                parsers = view["semantic"]["turns"][-1]["alternative_parses"]
                [candidate] = [p for p in parsers if p["key"].startswith("learned_quantity_zh@")]
                assert candidate["authority"] == "NONE" and candidate["candidates"]
                assert view["analysis"] is None
                page.get_by_text("实验性数量解读", exact=True).click()
                panel = page.locator("details").filter(has=page.get_by_text("实验性数量解读", exact=True))
                expect(panel.get_by_role("listitem")).to_contain_text(text[:-1])
        finally:
            browser.close()
    print("Chromium candidate display, authenticated localhost, no off-loopback requests: PASS")


if __name__ == "__main__":
    main()
