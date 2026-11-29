"""Read a cold-restored phase audit in the actual local Web history."""
from pathlib import Path
import shutil
from tempfile import TemporaryDirectory

from playwright.sync_api import expect, sync_playwright

from browser_v06 import browser_session, connect
from diagnose_cr04_budget_scope import combined
from diagnose_cr04_phase_stress import create_conversation_root


def main():
    with TemporaryDirectory(prefix="ph-cr07-browser-") as root, sync_playwright() as playwright:
        workspace = Path(root) / "workspace"
        hub = create_conversation_root(workspace)
        combined(hub)
        epoch = hub.records.grant()["epoch"]
        [record] = hub.records.list(epoch)
        backup = hub.records.export(epoch)
        (hub.records.root / "records.sqlite3").rename(Path(root) / "pre-restore.sqlite3")
        cold = create_conversation_root(workspace)
        assert cold.records.restore(epoch, backup, confirm=True)["decision_count"] == 1
        [snapshot] = cold.records.get(epoch, record["decision_id"])["snapshots"]
        [revision] = snapshot["phase_audit"]["dismissed_scope_candidates"].values()
        browser = playwright.chromium.launch(executable_path=shutil.which("chromium"), headless=True,
                                             args=["--no-sandbox", "--disable-dev-shm-usage"])
        try:
            with browser_session(browser, workspace) as (page, url, token, posts):
                connect(page, url, token, version=None)
                page.get_by_text("本地记录与隐私", exact=True).click()
                page.get_by_role("button", name=record["question"], exact=True).click()
                details = page.get_by_role("region", name="决策记录详情")
                details.locator(".decision-snapshot > summary").click()
                audit = details.get_by_role("region", name="历史阶段核对")
                expect(audit.get_by_text("保存时确认的阶段：正式交付", exact=True)).to_be_visible()
                expect(audit.get_by_text(f"已略过原文修订 {revision} 的阶段表述", exact=True)).to_be_visible()
                expect(details.get_by_text("恢复后需要重新计算", exact=True)).to_be_visible()
                expect(audit.get_by_role("button")).to_have_count(0)
                assert not any(path.endswith(("/analyze", "/dismiss_scope_narrowing")) for path in posts)
            print("Chromium", browser.version, "displayed restored phase audit alongside recomputation state.")
        finally:
            browser.close()


if __name__ == "__main__":
    main()
