"""Verify source-bound route confirmation in the local Chromium workbench."""

import argparse
import json
from pathlib import Path
import shutil
from tempfile import TemporaryDirectory

from playwright.sync_api import expect, sync_playwright

from browser_v06 import browser_session, connect
from browser_v08 import button, post_ui, session
from diagnose_cr04_unnamed_route_revision import public_probe


API = "/api/v9/decisions"


def verify(page, url, token):
    connect(page, url, token, version=None)
    probe = public_probe()
    page.get_by_role("textbox", name="你的决策问题", exact=True).fill(probe.before)
    view, _ = post_ui(page, API, "start", button(page, "开始对话").click)
    assert not view["claims"] and view["analysis"] is None
    preview = page.get_by_role("region", name="核对步行上限")
    reply = page.get_by_role("textbox", name="补充或修正", exact=True)

    def confirm(current, label, **fields):
        [item] = current["semantic"]["pending_route_confirmations"]
        name = f"{label}（{item['scope']}）" if item["scope"] else label
        after, sent = post_ui(page, API, item["operation"], lambda: button(preview, name).press("Enter"))
        assert sent == {**session(current), "candidate_id": item["candidate_id"], "confirmed": True, **fields}
        expect(preview).to_have_count(0)
        expect(reply).to_be_focused()
        return after, sent

    def say(text):
        reply.fill(text)
        return post_ui(page, API, "turn", button(page, "发送").click)[0]

    expect(preview).to_contain_text("车站 · 任何一套都 · 至多 15 分钟")
    original, _ = confirm(view, "确认车站步行上限为 15 分钟")
    [prior] = original["claims"]
    change = say(probe.change)
    expect(preview).to_contain_text("车站 · 任何一套都 · 至多 12 分钟")
    expect(preview).to_contain_text("原上限 15 分钟")
    expect(preview).to_contain_text("原文 · 步行上限改为十二分钟")
    [item] = change["semantic"]["pending_route_confirmations"]
    corrected, sent = confirm(change, "确认更正车站步行上限为 12 分钟",
                              source_revision=item["source_revision"], prior_claim_id=prior["id"])
    stale = page.request.post(f"{url}{API}/confirm_route_scope_revision", data=sent,
                              headers={"Authorization": f"Bearer {token}"})
    assert stale.status == 422
    assert corrected["claims"][-1]["supersedes"] == prior["id"]

    named = say("车站的步行上限改为十分钟。")
    expect(preview).to_contain_text("原上限 12 分钟")
    updated, _ = confirm(named, "确认更正车站步行上限为 10 分钟", prior_claim_id=corrected["claims"][-1]["id"])
    routes = [(claim["value"], claim["status"]) for claim in updated["claims"]]
    assert routes == [("15", "SUPERSEDED"), ("12", "SUPERSEDED"), ("10", "USER_CONFIRMED")]
    assert updated["analysis"] is None
    assert len({(claim["field"], claim["subject"]) for claim in updated["claims"]}) == 1

    withheld = say("车站的步行上限改为八分钟。这个只适用于周末。")
    expect(preview).to_have_count(0)
    assert withheld["claims"] == updated["claims"]

    button(page, "开始新决策").click()
    page.get_by_role("textbox", name="你的决策问题", exact=True).fill(
        "必须离车站步行十五分钟以内。任何一套都必须离车站步行十五分钟以内。")
    post_ui(page, API, "start", button(page, "开始对话").click)
    unscoped = button(preview, "确认车站步行上限为 15 分钟")
    scoped = button(preview, "确认车站步行上限为 15 分钟（任何一套都）")
    expect(unscoped).to_have_count(1)
    expect(scoped).to_have_count(1)
    post_ui(page, API, "confirm_destination_bound", lambda: unscoped.press("Enter"))
    expect(scoped).to_be_focused()
    return {"routes": routes, "stale_status": stale.status, "keyboard_focus": True,
            "qualified_preview": False, "distinct_scope_controls": 2}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("model", type=Path)
    parser.add_argument("sha256")
    parser.add_argument("--chromium", default=shutil.which("chromium"))
    args = parser.parse_args()
    options = ("--candidate-model", str(args.model.resolve()), "--candidate-sha256", args.sha256)
    with TemporaryDirectory(prefix="ph-cr04-route-browser-") as directory, sync_playwright() as playwright:
        browser = playwright.chromium.launch(executable_path=args.chromium, headless=True,
                                               args=["--no-sandbox", "--disable-dev-shm-usage"])
        try:
            with browser_session(browser, Path(directory) / "workspace", serve_options=options) as (page, url, token, _):
                result = verify(page, url, token)
        finally:
            browser.close()
    print(json.dumps(result, ensure_ascii=False, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
