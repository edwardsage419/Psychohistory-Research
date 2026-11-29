"""Verify candidate-specific budget stage dismissal in actual Chromium."""
from pathlib import Path
import shutil
from tempfile import TemporaryDirectory

from playwright.sync_api import expect, sync_playwright

from browser_v06 import browser_session, connect
from browser_v08 import post_ui
from browser_v11 import API, confirm, follow, start


def main():
    source = "预算这项底线只用于正式上线，内部试运行不适用。"
    with TemporaryDirectory(prefix="ph-cr04-browser-") as root, sync_playwright() as playwright:
        browser = playwright.chromium.launch(executable_path=shutil.which("chromium"), headless=True,
                                             args=["--no-sandbox", "--disable-dev-shm-usage"])
        try:
            with browser_session(browser, Path(root) / "workspace") as (page, url, token, _):
                connect(page, url, token, version=None)
                start(page, "我该选「方案甲」，还是「方案乙」？方案甲费用为四百元。预算五百元以内。")
                confirm(page)
                first = follow(page, source)
                [candidate] = first["semantic"]["pending_budget_scope_candidates"]
                second = follow(page, source)
                first_id, second_id = [item["id"] for item in second["semantic"]["pending_budget_scope_candidates"]]
                assert first_id == candidate["id"] and first_id != second_id
                panel = page.get_by_role("region", name="待核对的预算阶段")
                toggles = panel.locator("summary")
                expect(toggles).to_have_count(2)
                for index, identity in enumerate((first_id, second_id)):
                    expect(toggles.first.get_by_text(source, exact=True)).to_be_visible()
                    expect(toggles.first).to_contain_text(
                        f"原文修订 {second['semantic']['pending_budget_scope_candidates'][index]['source_revision']}"
                    )
                    toggles.first.click()
                    action = panel.get_by_role("button", name="确认略过这条阶段表述", exact=True)
                    view, request = post_ui(page, API, "dismiss_scope_narrowing", action.click)
                    assert request["candidate_id"] == identity and request["confirmed"] is True
                    assert request["revision"] == second["revision"] + index
                    assert request["session_instance"] == second["session_instance"]
                    assert len(view["semantic"].get("pending_budget_scope_candidates", [])) == 1 - index
                    expect(toggles).to_have_count(1 - index)
                assert view["semantic"]["blocking_obligations"] == []
                expect(panel).to_have_count(0)
            print("Chromium", browser.version, "verified both scoped dismissals and refreshed their readback.")
        finally:
            browser.close()


if __name__ == "__main__":
    main()
