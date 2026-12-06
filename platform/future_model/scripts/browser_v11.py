"""Replay v0.11 updates and the shared-time result through actual Chromium."""
import argparse
from pathlib import Path
import shutil
from tempfile import TemporaryDirectory

from playwright.sync_api import expect, sync_playwright

from browser_v06 import browser_session, connect, report_write
from browser_v08 import button, post_ui, session


API = "/api/v9/decisions"


def start(page, text):
    page.get_by_role("textbox", name="你的决策问题", exact=True).fill(text)
    return post_ui(page, API, "start", button(page, "开始对话").click)[0]


def follow(page, text):
    page.get_by_role("textbox", name="补充或修正", exact=True).fill(text)
    return post_ui(page, API, "turn", button(page, "发送").click)[0]


def confirm(page):
    page.get_by_label("我已说明本次目的和硬约束", exact=True).check()
    page.get_by_label("我已核对本组理解", exact=True).check()
    return post_ui(page, API, "confirm", button(page, "确认本组理解").click)[0]


def gates(view):
    return {item["label"]: item["status"] for item in view["analysis"]["feasibility"]}


def run(report, chromium):
    with TemporaryDirectory(prefix="ph-v11-browser-") as temp, sync_playwright() as playwright:
        browser = playwright.chromium.launch(executable_path=chromium, headless=True,
                                             args=["--no-sandbox", "--disable-dev-shm-usage"])
        try:
            with browser_session(browser, Path(temp) / "workspace") as (page, url, token, _):
                connect(page, url, token, version=None)
                start(page, "在甲和乙之间选。通勤最多二十分钟。甲：通勤八分钟。乙：通勤十五分钟。")
                first = confirm(page)
                assert gates(first) == {"甲": "ACCEPT", "乙": "ACCEPT"}
                chart = page.get_by_role("img", name="通勤时间 · 分钟")
                expect(chart).to_be_visible()
                revised = follow(page, "后者的通勤改成三十。")
                assert revised["analysis"] is None
                expect(chart).to_have_count(0)
                expect(page.get_by_text("替换「乙：通勤十五分钟」为 30 分钟", exact=True)).to_be_visible()
                final = follow(page, "是")
                assert gates(final) == {"甲": "ACCEPT", "乙": "REJECT"}
                assert final["semantic"]["reviewed_edits"][0]["outcome"] == "CORRECTION"
                expect(chart).to_be_visible()
                expired = page.request.post(f"{url}{API}/analyze", data=session(first),
                                            headers={"Authorization": f"Bearer {token}"})
                assert not expired.ok
                button(page, "开始新决策").click()
                start(page, "我每周可用7小时。运动每周需要3小时。备考每周占用5小时。运动和备考同时做。")
                resource = confirm(page)
                [result] = resource["semantic"]["shared_time"]["results"]
                assert result["status"] == "INFEASIBLE"
                expect(page.get_by_text("合计时间冲突 · 余量 -60 分钟", exact=True)).to_be_visible()
            version = browser.version
        finally:
            browser.close()
    report_write(report, {"status": "PASS", "chromium": version, "checks": [
        "authorized actual HTTP session", "natural language correction and native chart recomputation",
        "revision-local feedback lineage", "stale request rejection", "shared time conflict in Web",
        "zero off-loopback requests and page errors",
    ]})


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--report", type=Path, default=Path("/tmp/psychohistory-browser-v11.json"))
    parser.add_argument("--chromium", default=shutil.which("chromium"))
    args = parser.parse_args()
    run(args.report, args.chromium)
