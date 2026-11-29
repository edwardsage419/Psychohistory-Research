"""Verify source-grounded composed candidate readback in Chromium."""
import argparse
from pathlib import Path
import shutil
from tempfile import TemporaryDirectory

from playwright.sync_api import expect, sync_playwright

from browser_v06 import browser_session, connect
from browser_v11 import start
from verify_v15_runtime import QUESTION


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("model", type=Path)
    parser.add_argument("sha256")
    parser.add_argument("--chromium", default=shutil.which("chromium"))
    args = parser.parse_args()
    flags = ("--candidate-model", str(args.model.resolve()), "--candidate-sha256", args.sha256)
    with TemporaryDirectory(prefix="ph-v15-browser-") as directory, sync_playwright() as playwright:
        browser = playwright.chromium.launch(executable_path=args.chromium, headless=True,
                                             args=["--no-sandbox", "--disable-dev-shm-usage"])
        try:
            with browser_session(browser, Path(directory) / "workspace", serve_options=flags) as (page, url, token, _):
                connect(page, url, token, version=None)
                view = start(page, QUESTION)
                entries = view["semantic"]["turns"][-1]["alternative_parses"]
                [sequence] = [entry for entry in entries if entry["key"] == "sequence_zh@0.15.0"]
                assert sequence["authority"] == "NONE" and view["analysis"] is None
                page.get_by_text("实验性数量解读", exact=True).click()
                for displayed in ("转述人「借展人」", "条件「若有人值夜」", "时间「展期内」", "不确定「大概」"):
                    expect(page.get_by_text(displayed, exact=False)).to_be_visible()
            print("Chromium", browser.version, "displayed all four grounded scopes.")
        finally:
            browser.close()


if __name__ == "__main__":
    main()
