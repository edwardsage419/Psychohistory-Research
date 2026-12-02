"""Verify explicit tardiness confirmation in the local Chromium workbench."""

import argparse
import json
from pathlib import Path
import shutil
from tempfile import TemporaryDirectory

from playwright.sync_api import expect, sync_playwright

from browser_v06 import browser_session, connect
from browser_v08 import button, post_ui, session
from verify_cr07_tardiness_confirmation import CHANGE, FIELD, OP, PRIOR


API = "/api/v9/decisions"


def send(page, text):
    page.get_by_role("textbox", name="补充或修正", exact=True).fill(text)
    return post_ui(page, API, "turn", button(page, "发送").click)[0]


def expected_selection(view, **fields):
    [item] = [candidate for candidate in view["semantic"]["pending_tardiness_confirmations"]
              if ("prior_source" in candidate) == ("prior_source" in fields)]
    selection = {key: item[key] for key in ("candidate_id", "source_revision")}
    return {**session(view), **selection, "confirmed": True, **fields}


def verify(page, url, token):
    connect(page, url, token, version=None)
    page.get_by_role("textbox", name="你的决策问题", exact=True).fill(PRIOR)
    initial, _ = post_ui(page, API, "start", button(page, "开始对话").click)
    assert not [claim for claim in initial["claims"] if claim["field"] == FIELD]
    preview = page.get_by_role("region", name="核对通勤迟到天数")
    expect(preview).to_contain_text("2024-02 · 骑车上班 · 3 天")
    before = send(page, CHANGE)
    expect(button(preview, "确认更正为 2 天")).to_have_count(0)
    expect(preview).to_contain_text("2024年二月选择了骑车上班，实际有三天迟到")
    original, selected = post_ui(page, API, OP, lambda: button(preview, "确认记录 3 天").press("Enter"))
    assert selected == expected_selection(before)
    [claim] = [item for item in original["claims"] if item["field"] == FIELD]
    expect(preview).to_contain_text("原记录 3 天")
    expect(preview).to_contain_text(CHANGE.removesuffix("。"))
    correction = button(preview, "确认更正为 2 天")
    expect(correction).to_be_focused()
    corrected, selection = post_ui(page, API, OP, lambda: correction.press("Enter"))
    assert selection == expected_selection(original, prior_claim_id=claim["id"])
    stale = page.request.post(f"{url}{API}/{OP}", data=selection, headers={"Authorization": f"Bearer {token}"})
    assert stale.status == 422
    history = [item for item in corrected["claims"] if item["field"] == FIELD]
    assert [(item["value"], item["status"]) for item in history] == [("3", "SUPERSEDED"), ("2", "USER_CONFIRMED")]
    expect(preview).to_have_count(0)
    expect(page.get_by_role("textbox", name="补充或修正", exact=True)).to_be_focused()
    unknown = send(page, "记录更正一下，实际是两天迟到吗？")
    assert [item for item in unknown["claims"] if item["field"] == FIELD] == history
    expect(preview).to_have_count(0)
    return {"outcome": [[item["value"], item["status"]] for item in history], "stale_status": stale.status, "keyboard_focus": True,
            "pending_before_original_confirmation": 1, "pending_after_question": 0}


def verify_preliminary(page, url, token):
    connect(page, url, token, version=None)
    page.get_by_role("textbox", name="你的决策问题", exact=True).fill(PRIOR)
    post_ui(page, API, "start", button(page, "开始对话").click)
    before = send(page, CHANGE)
    preview = page.get_by_role("region", name="核对通勤迟到天数")
    expect(preview).to_contain_text("原草案 3 天（未确认）")
    [proposal] = [item for item in before["semantic"]["pending_tardiness_confirmations"] if "prior_source" in item]
    prior = {key: proposal["prior_source"][key] for key in ("candidate_id", "source_revision")}
    checked, selection = post_ui(page, API, OP, lambda: button(preview, "替换草案，只确认 2 天").press("Enter"))
    assert selection == expected_selection(before, prior_source=prior)
    history = [item for item in checked["claims"] if item["field"] == FIELD]
    assert [(item["value"], item["status"]) for item in history] == [("3", "OBSOLETE"), ("2", "USER_CONFIRMED")]
    assert history[0]["confirmed_at"] is None and history[1]["replaces_proposal"] == history[0]["id"]
    expect(preview).to_have_count(0)
    expect(page.get_by_role("textbox", name="补充或修正", exact=True)).to_be_focused()
    return {"outcome": [[item["value"], item["status"]] for item in history], "bound_sources": 2, "keyboard_focus": True}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("model", type=Path)
    parser.add_argument("sha256")
    parser.add_argument("--chromium", default=shutil.which("chromium"))
    parser.add_argument("--preliminary-replacement", action="store_true")
    args = parser.parse_args()
    options = ("--candidate-model", str(args.model.resolve()), "--candidate-sha256", args.sha256)
    with TemporaryDirectory(prefix="ph-cr07-browser-") as directory, sync_playwright() as playwright:
        browser = playwright.chromium.launch(executable_path=args.chromium, headless=True,
                                               args=["--no-sandbox", "--disable-dev-shm-usage"])
        try:
            with browser_session(browser, Path(directory) / "workspace", serve_options=options) as (page, url, token, _):
                result = verify(page, url, token)
            if args.preliminary_replacement:
                with browser_session(browser, Path(directory) / "preliminary", serve_options=options) as (page, url, token, _):
                    result["preliminary_replacement"] = verify_preliminary(page, url, token)
        finally:
            browser.close()
    print(json.dumps(result, ensure_ascii=False, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
