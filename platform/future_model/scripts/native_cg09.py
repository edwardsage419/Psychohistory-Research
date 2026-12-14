"""Reuse the unmodified CG03 transports, including socket-denied CLI."""
from pathlib import Path
from shutil import which
from tempfile import TemporaryDirectory
import verify_cg03 as runner
from verify_cg09 import DEV

CASES = [(n, t, "@joint", v) for n, t, v in DEV]

def browser(*, record_only=False):
    from browser_v06 import browser_session, connect
    from browser_v08 import button, post_ui
    from playwright.sync_api import sync_playwright, expect

    rows = []
    with TemporaryDirectory() as data, sync_playwright() as pw:
        chrome = pw.chromium.launch(executable_path=which('chromium'), args=['--no-sandbox', '--disable-dev-shm-usage'])
        try:
            for name, turns, key, expected in CASES:
                with browser_session(chrome, Path(data) / name) as (page, url, token, _):
                    connect(page, url, token, version=None)
                    page.get_by_role('textbox', name='你的决策问题', exact=True).fill(turns[0])
                    view, _ = post_ui(page, runner.PREFIX, 'start', button(page, '开始对话').click)
                    if not record_only:
                        assert view['semantic']['decision_query']['semantic_ir']['qualification'] == 'unconfirmed'
                    for turn in turns[1:]:
                        page.get_by_role('textbox', name='补充或修正', exact=True).fill(turn)
                        view, _ = post_ui(page, runner.PREFIX, 'turn', button(page, '发送').click)
                    query = view['semantic'].get('decision_query', {})
                    if record_only:
                        rows.append([name,query.get('outcomes',{}).get(key,'UNKNOWN')])
                        continue
                    assert query['outcomes'][key] == expected and query['authority'] == 'NONE'
                    panel = page.get_by_role('region', name='试算结果')
                    if expected != 'UNKNOWN':
                        expect(panel).to_contain_text({'FAIL': '违反底线', 'PASS': '符合底线'}.get(expected, expected))
                    rows.append([name, expected])
        finally:
            chrome.close()
    return dict(cases=rows, chromium=chrome.version)


if __name__ == "__main__":
    runner.CASES = CASES
    runner.browser_check = browser
    runner.main()
