"""Original public development cases. Reuse CG03 transports and unchanged scoring."""
import sys

import verify_cg03 as runner
from psychohistory.decision_parser_registry import RawTurn
from psychohistory.decision_query import CONFIRM, replay

BASE = "我这周预算只有800人民币，面试准备要花300人民币，课程要花400人民币。面试准备和课程能一起安排吗？"
CHANGE = "假设课程增加150人民币"
BRANCH = [BASE, CONFIRM, CHANGE, CONFIRM]
CASES = [
    ("共同费用", [BASE, CONFIRM], "@joint", "PASS"),
    ("条件内", BRANCH, "@joint", "FAIL"),
    ("双层条件", BRANCH + ["如果面试准备费用减少55人民币", CONFIRM], "@joint", "PASS"),
    ("恢复", BRANCH + ["返回原条件", CONFIRM], "@joint", "PASS"),
    ("转述", [BASE, "朋友说课程费用减少50人民币", CONFIRM], "@joint", "UNKNOWN"),
    ("否定", [BASE, "课程费用没有减少50人民币", CONFIRM], "@joint", "UNKNOWN"),
    ("多解一致", [BASE, CONFIRM, "把其中一个费用增加110人民币", CONFIRM], "@joint", "FAIL"),
    ("多解分歧", [BASE, CONFIRM, "把其中一个费用改成425人民币", CONFIRM], "@joint", "UNKNOWN"),
    ("未标币种", [BASE.replace("300人民币", "300元"), CONFIRM], "@joint", "UNKNOWN"),
    ("生活支出", ["下个月预算650人民币。房租花520人民币，交通花135人民币。房租与交通能同时安排吗？", CONFIRM], "@joint", "FAIL"),
    ("求职比较", ["这个月，时间不超过12小时。求职用时8小时。实习耗时10小时。求职和实习哪个更省时间？", CONFIRM], "@comparison", "求职"),
    ("硬限制不被偏好覆盖", [BASE, "我更喜欢课程", "课程费用增加300人民币", CONFIRM], "@joint", "FAIL"),
]


def compare():
    scores = {"symbolic": 0, "hybrid": 0, "role_proposals": 0, "direct_revision": 0, "differing_answers": 0}
    for _, texts, key, expected in CASES:
        turns = tuple(RawTurn(t, "b"*32, i+1, i, 0) for i, t in enumerate(texts))
        answers = []
        for mode in ("symbolic", "hybrid"):
            result = replay(turns, revision=len(texts), model_diagnostics=mode == "hybrid")
            answers.append(result.get("outcomes", {}).get(key, "UNKNOWN"))
            scores[mode] += answers[-1] == expected
            for proposal in result.get("model_proposals", []):
                scores["role_proposals"] += 1
                scores["direct_revision"] += proposal.get("agreement") == "REVISION_PROPOSED"
        scores["differing_answers"] += answers[0] != answers[1]
    return scores


def browser_scenario():
    from browser_v06 import browser_session, connect
    from browser_v08 import button, post_ui
    from playwright.sync_api import expect, sync_playwright
    from pathlib import Path
    from shutil import which
    from tempfile import TemporaryDirectory

    with TemporaryDirectory() as data, sync_playwright() as playwright:
        browser = playwright.chromium.launch(executable_path=which("chromium"), headless=True,
                                             args=["--no-sandbox", "--disable-dev-shm-usage"])
        try:
            with browser_session(browser, Path(data) / "decision-workspace") as (page, url, token, _):
                connect(page, url, token, version=None)
                page.get_by_role("textbox", name="你的决策问题", exact=True).fill(BASE)
                post_ui(page, runner.PREFIX, "start", button(page, "开始对话").click)
                results = page.get_by_role("region", name="试算结果")
                totals = []
                for text in (CONFIRM, CHANGE, CONFIRM, "返回原条件", CONFIRM):
                    page.get_by_role("textbox", name="补充或修正", exact=True).fill(text)
                    view, _ = post_ui(page, runner.PREFIX, "turn", button(page, "发送").click)
                    query = view["semantic"]["decision_query"]
                    if text == CONFIRM:
                        totals.append(query["candidates"][0]["checks"]["@joint"][0]["total"][0])
                        expect(results).to_contain_text("一起做 · " + ("违反底线" if len(totals) == 2 else "符合底线"))
                assert totals == ["700", "850", "700"]
                return totals
        finally:
            browser.close()


if __name__ == "__main__":
    if "--browser" in sys.argv:
        print(browser_scenario(), file=sys.stderr)
    print(compare(), file=sys.stderr)
    runner.CASES = CASES
    # Existing UI driver also exercises a partially identified correction and save.
    runner.LEARNING = runner.LEARNING.removeprefix("试算：")
    runner.main()
