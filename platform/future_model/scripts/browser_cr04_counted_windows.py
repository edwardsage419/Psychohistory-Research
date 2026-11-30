"""View the fixed counted-window and rejected-upper-bound receipts in Chromium."""

import argparse
import json
from pathlib import Path
import shutil
from tempfile import TemporaryDirectory

from playwright.sync_api import expect, sync_playwright

from browser_v06 import browser_session, connect
from browser_v08 import button, post_ui, session
from verify_cr04_counted_windows import HOURS_COMPARISON, episodes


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


def verify_followup(page, url, token):
    connect(page, url, token, version=None)
    page.get_by_role("textbox", name="你的决策问题", exact=True).fill(HOURS_COMPARISON)
    post_ui(page, API, "start", button(page, "开始对话").click)
    reply = page.get_by_role("textbox", name="补充或修正", exact=True)
    reply.fill("每周最多十小时。")
    old, _ = post_ui(page, API, "turn", button(page, "发送").click)
    [claim] = [item for item in old["claims"] if item["field"] == "hours_max"]
    reply.fill("这只是个例子。")
    after, _ = post_ui(page, API, "turn", button(page, "发送").click)
    region = page.get_by_role("region", name="每周工时草案")
    expect(region).to_contain_text("已把前一轮的「每周最多十小时」作为例子")
    invalid = page.request.post(f"{url}{API}/confirm", data={**session(after), "claim_ids": [claim["id"]]},
                                headers={"Authorization": f"Bearer {token}"})
    assert invalid.status == 422
    form = page.get_by_role("form", name="核对与确认")
    form.get_by_role("checkbox", name="我已说明本次目的和硬约束").check()
    form.get_by_role("checkbox", name="我已核对本组理解").check()
    checked, request = post_ui(page, API, "confirm", button(form, "确认本组理解").click)
    assert claim["id"] not in request["claim_ids"]
    assert {item["label"]: item["status"] for item in checked["analysis"]["feasibility"]} == {"A": "ACCEPT", "B": "ACCEPT"}
    reply.fill("每周最多十小时。")
    fresh, _ = post_ui(page, API, "turn", button(page, "发送").click)
    expect(region).to_have_count(0)
    assert fresh["semantic"]["blocking_obligations"] and fresh["analysis"] is None


def verify_confirmed_withdrawal(page, url, token):
    connect(page, url, token, version=None)
    page.get_by_role("textbox", name="你的决策问题", exact=True).fill(HOURS_COMPARISON)
    post_ui(page, API, "start", button(page, "开始对话").click)
    reply = page.get_by_role("textbox", name="补充或修正", exact=True)
    reply.fill("每周最多十小时。")
    post_ui(page, API, "turn", button(page, "发送").click)

    def confirm_context():
        form = page.get_by_role("form", name="核对与确认")
        form.get_by_role("checkbox", name="我已说明本次目的和硬约束").check()
        form.get_by_role("checkbox", name="我已核对本组理解").check()
        return post_ui(page, API, "confirm", button(form, "确认本组理解").click)[0]

    confirmed = confirm_context()
    [claim] = [item for item in confirmed["claims"] if item["field"] == "hours_max"]
    assert claim["status"] == "USER_CONFIRMED"
    reply.fill("这只是个例子。")
    disputed, _ = post_ui(page, API, "turn", button(page, "发送").click)
    assert disputed["analysis"] is None
    reply.fill("对。")
    ack, _ = post_ui(page, API, "turn", button(page, "发送").click)
    assert ack["analysis"] is None
    pending = confirm_context()
    assert pending["analysis"] is None
    region = page.get_by_role("region", name="核对已确认的每周工时")
    withdraw = button(region, "确认停止使用「每周最多十小时」")
    cleared, request = post_ui(page, API, "withdraw_evidence", lambda: withdraw.press("Enter"))
    assert request == {**session(pending), "claim_ids": [claim["id"]], "confirmed": True}
    assert {item["label"]: item["status"] for item in cleared["analysis"]["feasibility"]} == {"A": "ACCEPT", "B": "ACCEPT"}
    expect(reply).to_be_focused()
    expect(region).to_have_count(0)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("model", type=Path)
    parser.add_argument("sha256")
    parser.add_argument("--chromium", default=shutil.which("chromium"))
    parser.add_argument("--followup", action="store_true")
    parser.add_argument("--confirmed-withdrawal", action="store_true")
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
            if args.followup:
                with browser_session(browser, Path(directory) / "weekly-followup", serve_options=options) as (page, url, token, _):
                    verify_followup(page, url, token)
            if args.confirmed_withdrawal:
                with browser_session(browser, Path(directory) / "weekly-withdrawal", serve_options=options) as (page, url, token, _):
                    verify_confirmed_withdrawal(page, url, token)
        finally:
            browser.close()
    result = {"unanchored_window_visible": True, "rejected_bound_visible": True,
              "explicit_window_keeps_its_existing_display": True, "no_action_controls": True}
    if args.followup:
        result["weekly_followup"] = {"example_readback_visible": True, "old_claim_reconfirmation_status": 422,
                                     "both_options_pass_after_context_confirmation": True, "restatement_requires_own_review": True}
    if args.confirmed_withdrawal:
        result["confirmed_weekly_withdrawal"] = {"generic_confirmation_held": True, "exact_claim_withdrawn": True,
                                                 "both_options_pass": True, "focus_in_reply": True}
    print(json.dumps(result, ensure_ascii=False, sort_keys=True, indent=2))


if __name__ == "__main__":
    main()
