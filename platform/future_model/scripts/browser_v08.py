"""Verify actual Chromium interaction against the instance-bound local API."""

from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.parse import urlsplit
import argparse
import shutil

from playwright.sync_api import expect, sync_playwright

from browser_v06 import browser_session, connect, report_write


QUESTION = "预算最多3000元。A：费用4000元。B：费用2000元。我不能确定是否必须搬家。"


def post_ui(page, api, operation, click):
    with page.expect_response(lambda response: response.request.method == "POST"
                              and urlsplit(response.url).path == f"{api}/{operation}") as pending:
        click()
    response = pending.value
    assert response.ok, response.text()
    return response.json(), response.request.post_data_json


def button(page, label):
    return page.get_by_role("button", name=label, exact=True)


def session(view):
    return {key: view[key] for key in ("session_id", "session_instance", "revision")}


def run(report, chromium, release=False):
    api = "/api/v9/decisions" if release else "/api/v8/decisions"
    with TemporaryDirectory(prefix="ph-v08-browser-") as temp, sync_playwright() as playwright:
        browser = playwright.chromium.launch(executable_path=chromium, headless=True,
                                             args=["--no-sandbox", "--disable-dev-shm-usage"])
        try:
            with browser_session(browser, Path(temp) / "workspace") as (page, url, token, requests):
                connect(page, url, token, version=None if release else "v08")
                area = page.locator("#decision-conversation")
                expect(area).to_have_attribute("data-workflow", "v09" if release else "v08")
                page.get_by_role("textbox", name="你的决策问题", exact=True).fill(QUESTION)
                first, start_request = post_ui(page, api, "start", button(page, "开始对话").click)
                assert first["conversation_version"] == "0.8.0"
                assert first["cancel_nonce"] == start_request["cancel_nonce"] != first["session_id"]
                page.get_by_label("我已说明本次目的和硬约束", exact=True).check()
                page.get_by_label("我已核对本组理解", exact=True).check()
                confirmed, confirm_request = post_ui(page, api, "confirm", button(page, "确认本组理解").click)
                assert all(confirm_request[key] == value for key, value in session(first).items())
                assert confirmed["phase"] == "CLARIFY" and confirmed["analysis"] is None
                assert confirmed["partial_analysis"]["authority"] == "NONE"
                partial = page.get_by_role("region", name="已核对的局部分析")
                expect(partial).to_contain_text("4000")
                assert not page.request.post(f"{url}{api}/analyze", data=session(first),
                                             headers={"Authorization": f"Bearer {token}"}).ok
                with page.expect_request(lambda request: urlsplit(request.url).path == f"{api}/discard") as ended:
                    button(page, "结束本地会话").click()
                assert ended.value.post_data_json == session(confirmed)
                expect(partial).to_have_count(0)
                assert QUESTION not in page.content()
                assert f"{api}/start" in requests and f"{api}/confirm" in requests
                if release:
                    connect(page, url, token, version=None)
                    page.get_by_role("textbox", name="你的决策问题", exact=True).fill(
                        "预算最多3000元。A：费用4000元。B：费用2000元。")
                    post_ui(page, api, "start", button(page, "开始对话").click)
                    page.get_by_label("我已说明本次目的和硬约束", exact=True).check()
                    page.get_by_label("我已核对本组理解", exact=True).check()
                    final, _ = post_ui(page, api, "confirm", button(page, "确认本组理解").click)
                    assert {item["label"]: item["status"] for item in final["analysis"]["feasibility"]} == {
                        "A": "REJECT", "B": "ACCEPT"}
                    chart = page.get_by_role("img", name="费用 · 元")
                    expect(chart).to_contain_text("底线阈值")
                    expect(chart).to_contain_text("3000")
                    expect(chart.locator("line.decision-plot-range")).to_have_count(3)
                    page.get_by_text("共同资源与进度", exact=True).click()
                    page.get_by_label("当前可用余额", exact=True).fill("3700.50")
                    page.get_by_label("最低预留余额", exact=True).fill("800.25")
                    page.get_by_label("A · 尚需支付", exact=True).fill("3000.25")
                    page.get_by_label("B · 尚需支付", exact=True).fill("2500.75")
                    page.get_by_label("我已核对余额、预留及各方案剩余费用", exact=True).check()
                    budget, _ = post_ui(page, api, "update_resources", button(page, "计算现金余量").click)
                    resources = budget["resources"]["result"]["options"]
                    assert {option["label"]: resources[option["id"]]["cash"]["margin"]
                            for option in budget["options"]} == {"A": "-100.00", "B": "399.50"}
                    page.get_by_text("核算同时进行的计划", exact=True).click()
                    plans = page.get_by_role("group", name="选出能同时进行的计划")
                    plans.get_by_label("A", exact=True).check()
                    plans.get_by_label("B", exact=True).check()
                    plans.get_by_label("这些计划可以同时做，各自剩余费用没有重叠，按当前余额一起核算", exact=True).check()
                    joint, _ = post_ui(page, api, "joint_resources", button(page, "核算共同余量").click)
                    assert joint["authority"] == "NONE"
                    assert joint["analysis"]["status"] == "INFEASIBLE"
                    assert joint["analysis"]["cash"]["margin"] == "-2600.75"
                    page.get_by_text("公开参考汇率", exact=True).click()
                    cached, _ = post_ui(page, api, "public-facts/cached", button(page, "读取本地缓存").click)
                    assert cached["status"] == "OFFLINE_UNAVAILABLE" and cached["authority"] == "NONE"
                    records = page.get_by_role("region", name="本地决策记录")
                    page.get_by_text("本地记录与隐私", exact=True).click()
                    records.get_by_role("button", name="授权本地保存", exact=True).click()
                    records.get_by_label("我确认保存本次已核对的决策", exact=True).check()
                    original = "预算最多3000元。A：费用4000元。B：费用2000元。"
                    saved, _ = post_ui(page, api, "save", records.get_by_role("button", name="保存当前决策", exact=True).click)
                    assert saved["state"]["question"] == original
                    expect(records.get_by_text("已保存当前修订", exact=True)).to_be_visible()
                    button(page, "开始新决策").click()
                    page.get_by_role("textbox", name="你的决策问题", exact=True).fill("我想比较 A 和 B。")
                    post_ui(page, api, "start", button(page, "开始对话").click)
                    if not records.get_by_role("button", name=original, exact=True).is_visible():
                        page.get_by_text("本地记录与隐私", exact=True).click()
                    records.get_by_role("button", name=original, exact=True).click()
                    reused, _ = post_ui(page, api, "reuse_resources", button(page, "授权并用于本次决策").click)
                    assert reused["resources"]["reused"] and reused["resources"]["state"]["options"] == []
                    button(page, "撤回资源复用授权").click()
                    revoked, _ = post_ui(page, api, "resource-revoke", button(page, "确认撤回复用授权").click)
                    assert revoked["authorized"] is False
                    expect(page.get_by_role("textbox", name="你的决策问题", exact=True)).to_be_visible()
                    assert not page.request.post(f"{url}{api}/analyze", data=session(reused),
                                                 headers={"Authorization": f"Bearer {token}"}).ok
                browser_version = browser.version
        finally:
            browser.close()
    report_write(report, {"status": "PASS", "protocol": "0.8.0", "chromium": browser_version,
                          "checks": ["instance-bound real HTTP and UI", "read-only partial analysis",
                                     "obsolete revision rejected", "session end and UI cleanup",
                                     "zero off-loopback requests and page errors"]
                                    + (["default v0.9 route", "native feasibility and interval chart", "exact cash budget update", "joint plan margin", "offline public reference", "saved resource reuse and withdrawal"] if release else [])})


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--report", type=Path, default=Path("/tmp/psychohistory-browser-v08.json"))
    parser.add_argument("--chromium", default=shutil.which("chromium"))
    parser.add_argument("--release-v09", action="store_true")
    arguments = parser.parse_args()
    run(arguments.report, arguments.chromium, arguments.release_v09)
