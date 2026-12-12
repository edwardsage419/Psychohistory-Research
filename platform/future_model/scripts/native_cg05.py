"""Reuse the unmodified CG03 transports, including socket-denied CLI."""
from pathlib import Path
from shutil import which
from tempfile import TemporaryDirectory
import verify_cg03 as runner
from psychohistory.decision_query import CONFIRM

CASES = [
    ('职业', ['夜班费用70人民币，白班费用60人民币，本月预算最多100人民币，夜班和白班哪个更省钱？', CONFIRM], '@comparison', '白班'),
    ('学习', ['进修耗时3小时。下周时间不超过170分钟。进修是否可行？', CONFIRM], '进修', 'FAIL'),
    ('生活', ['租房费用400美元，本月预算少于400美元，租房是否可行？', CONFIRM], '租房', 'FAIL'),
    ('联合', ['面试和搬家能一起做吗？面试费用200人民币，搬家费用300人民币，本月预算最多500人民币', CONFIRM], '@joint', 'PASS'),
]


def browser():
    from browser_v06 import browser_session, connect
    from browser_v08 import button, post_ui
    from playwright.sync_api import sync_playwright, expect

    rows = []
    with TemporaryDirectory() as data, sync_playwright() as pw:
        chrome = pw.chromium.launch(executable_path=which('chromium'), args=['--no-sandbox', '--disable-dev-shm-usage'])
        try:
            for name, (question, confirmation), key, expected in CASES:
                with browser_session(chrome, Path(data) / name) as (page, url, token, _):
                    connect(page, url, token, version=None)
                    page.get_by_role('textbox', name='你的决策问题', exact=True).fill(question)
                    view, _ = post_ui(page, runner.PREFIX, 'start', button(page, '开始对话').click)
                    assert view['semantic']['decision_query']['semantic_ir']['qualification'] == 'unconfirmed'
                    page.get_by_role('textbox', name='补充或修正', exact=True).fill(confirmation)
                    view, _ = post_ui(page, runner.PREFIX, 'turn', button(page, '发送').click)
                    query = view['semantic']['decision_query']
                    assert query['outcomes'][key] == expected and query['derivations']
                    panel = page.get_by_role('region', name='试算结果')
                    expect(panel).to_contain_text({'FAIL': '违反底线', 'PASS': '符合底线'}.get(expected, expected))
                    rows.append([name, expected])
        finally:
            chrome.close()
    return dict(cases=rows, chromium=chrome.version)


if __name__ == '__main__':
    runner.CASES = CASES
    runner.browser_check = browser
    runner.main()
