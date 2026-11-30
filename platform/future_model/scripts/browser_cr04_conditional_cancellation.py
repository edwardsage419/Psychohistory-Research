"""Verify the local Chromium explanation when the cancellation condition is unknown."""

import argparse
import json
from pathlib import Path
import shutil
from tempfile import TemporaryDirectory

from playwright.sync_api import expect, sync_playwright

from browser_v06 import browser_session, connect
from browser_v08 import button, post_ui, session
from verify_cr04_conditional_cancellation import public_turns
from verify_cr04_dated_cancellation import INDEPENDENT, OCCURRENCE, OP, SATURDAY, SOURCE, observation, selection


API = "/api/v9/decisions"


def verify(page, url, token, *, dated=False):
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
    expect(region.get_by_role("button", name="取消答疑")).to_have_count(0)
    assert reviewed["analysis"] is None and reviewed["claims"] == started["claims"] and reviewed["options"] == started["options"]
    if dated:
        form = region.get_by_role("form", name="核对取消条件")
        date_input = form.get_by_label("场次日期", exact=True)
        overtime = form.get_by_label("当日是否需要加班", exact=True)
        run = button(form, "核对条件是否适用")
        status = region.get_by_role("status")
        expect(run).to_be_disabled()
        date_input.fill(OCCURRENCE)
        unresolved, request = post_ui(page, API, OP, run.click)
        assert request == {**session(reviewed), **selection(reviewed), "occurrence_date": OCCURRENCE,
                           "confirmed": True, "evidence": []}
        assert unresolved["status"] == "UNKNOWN" and unresolved["authority"] == "NONE"
        expect(status).to_contain_text("还需核对所选日期是否需要加班")
        overtime.select_option("required")
        expect(status).to_have_count(0)
        expect(run).to_be_disabled()
        form.get_by_label("加班依据", exact=True).fill(SOURCE)
        yes, request = post_ui(page, API, OP, run.click)
        assert request["evidence"] == [observation(True)] and yes["status"] == "APPLIES"
        expect(status).to_contain_text("所选日期满足取消条件")
        overtime.select_option("not_required")
        no, request = post_ui(page, API, OP, run.click)
        assert request["evidence"] == [observation(False)] and no["status"] == "DOES_NOT_APPLY"
        expect(status).to_contain_text("所选日期的取消条件不成立")
        date_input.fill(INDEPENDENT)
        expect(status).to_have_count(0)
        expect(overtime).to_have_value("unknown")
        expect(form.get_by_label("加班依据", exact=True)).to_have_count(0)
        other, request = post_ui(page, API, OP, run.click)
        assert request["evidence"] == [] and other["status"] == "UNKNOWN"
        date_input.fill(SATURDAY)
        expect(status).to_have_count(0)
        wrong, request = post_ui(page, API, OP, run.click)
        assert wrong["reason"] == "VERIFY_WEEKDAY"
        expect(status).to_contain_text("所选日期与原文星期不一致")
    reply.fill("对。")
    later, _ = post_ui(page, API, "turn", button(page, "发送").click)
    expect(region).to_have_count(0)
    assert later["analysis"] is None and later["claims"] == started["claims"] and later["options"] == started["options"]
    result = {"source_and_condition_visible": True, "requires_dated_overtime_evidence": True,
              "read_only_and_no_effect_after_acknowledgment": True}
    if dated:
        stale = page.request.post(f"{url}{API}/{OP}", data=request, headers={"Authorization": f"Bearer {token}"})
        assert stale.status == 422
        result.update(dated_statuses=[unresolved["status"], yes["status"], no["status"], other["status"], wrong["reason"]],
                      prior_revision_rejected=stale.status)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("model", type=Path)
    parser.add_argument("sha256")
    parser.add_argument("--chromium", default=shutil.which("chromium"))
    parser.add_argument("--dated", action="store_true")
    args = parser.parse_args()
    options = ("--candidate-model", str(args.model.resolve()), "--candidate-sha256", args.sha256)
    with TemporaryDirectory(prefix="ph-cr04-conditional-cancel-browser-") as directory, sync_playwright() as playwright:
        browser = playwright.chromium.launch(executable_path=args.chromium, headless=True,
                                               args=["--no-sandbox", "--disable-dev-shm-usage"])
        try:
            with browser_session(browser, Path(directory) / "workspace", serve_options=options) as (page, url, token, _):
                result = verify(page, url, token, dated=args.dated)
        finally:
            browser.close()
    print(json.dumps(result, ensure_ascii=False, sort_keys=True, indent=2))


if __name__ == "__main__":
    main()
