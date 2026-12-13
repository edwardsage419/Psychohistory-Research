"""Loopback synthetic UI check, private temporary profile and records."""

from pathlib import Path
from tempfile import TemporaryDirectory
from shutil import which
from playwright.sync_api import expect, sync_playwright
from browser_v06 import browser_session, connect


def browser():
    with TemporaryDirectory() as data, sync_playwright() as pw:
        chrome = pw.chromium.launch(
            executable_path=which("chromium"),
            args=["--no-sandbox", "--disable-dev-shm-usage"],
        )
        try:
            with browser_session(chrome, Path(data) / "local") as (page, url, token, _):
                connect(page, url, token, version=None)
                page.set_default_timeout(6000)
                page.get_by_text("本地记录与隐私", exact=True).click()

                def click(label):
                    page.get_by_role("button", name=label, exact=True).click()

                click("授权本地保存")
                page.get_by_text("长期任务与复盘", exact=True).click()
                click("读取本机任务")
                field = page.get_by_label("任务名或分钟数")
                for text, button in [
                    ("读书", "确认新建任务"),
                    ("精读", "确认更名"),
                    ("30", "记录预计分钟数"),
                    ("", "确认已做"),
                    ("40", "记录或更正实际分钟数"),
                    ("25", "记录或更正实际分钟数"),
                ]:
                    expect(field).to_be_enabled()
                    field.fill(text)
                    click(button)
                    expect(field).to_have_value("")
                expect(
                    page.get_by_text(
                        "预计 30 分钟，实际 25 分钟，偏差 -5 分钟", exact=True
                    )
                ).to_be_visible()
                click("确认撤回")
                expect(page.get_by_role("button", name="确认更名")).to_have_count(0)
                return chrome.version
        finally:
            chrome.close()


if __name__ == "__main__":
    print(browser())
