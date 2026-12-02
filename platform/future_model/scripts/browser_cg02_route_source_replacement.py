"""Verify the two-source route confirmation control in local Chromium."""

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
    start, _ = post_ui(page, API, "start", button(page, "开始对话").click)
    assert not start["claims"]
    reply = page.get_by_role("textbox", name="补充或修正", exact=True)
    reply.fill(probe.change)
    preview, _ = post_ui(page, API, "turn", button(page, "发送").click)
    [item] = preview["semantic"]["pending_route_confirmations"]
    panel = page.get_by_role("region", name="核对步行上限")
    expect(panel).to_contain_text("原上限草案 15 分钟（未确认）")
    expect(panel).to_contain_text(item["prior_source"]["source"])
    expect(panel).to_contain_text(item["source"])
    control = button(panel, "替换草案，确认车站步行上限为 12 分钟（任何一套都）")
    final, sent = post_ui(page, API, item["operation"], lambda: control.press("Enter"))
    assert sent == {**session(preview), "candidate_id": item["candidate_id"], "source_revision": item["source_revision"],
                    "prior_source": {key: item["prior_source"][key] for key in ("candidate_id", "source_revision")},
                    "confirmed": True}
    [old, active] = final["claims"]
    assert old["confirmed_at"] is None and active["replaces_proposal"] == old["id"] and final["analysis"] is None
    states = [(row["value"], row["status"]) for row in final["claims"]]
    assert states == [("15", "OBSOLETE"), ("12", "USER_CONFIRMED")]
    expect(panel).to_have_count(0)
    expect(reply).to_be_focused()
    return {"states": states, "sources": [old["source"], active["source"]], "keyboard_focus": True}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("model", type=Path)
    parser.add_argument("sha256")
    parser.add_argument("--chromium", default=shutil.which("chromium"))
    args = parser.parse_args()
    options = ("--candidate-model", str(args.model.resolve()), "--candidate-sha256", args.sha256)
    with TemporaryDirectory(prefix="ph-cg02-route-replacement-") as directory, sync_playwright() as playwright:
        browser = playwright.chromium.launch(executable_path=args.chromium, headless=True,
                                               args=["--no-sandbox", "--disable-dev-shm-usage"])
        try:
            with browser_session(browser, Path(directory) / "workspace", serve_options=options) as (page, url, token, _):
                result = verify(page, url, token)
        finally:
            browser.close()
    print(json.dumps(result, ensure_ascii=False, indent=2, sort_keys=True))
