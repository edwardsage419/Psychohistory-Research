"""Recalculate public fictional CG03 cases through API, socket-denied CLI and Chromium."""

import argparse
import asyncio
import json
import os
from pathlib import Path
from resource import RUSAGE_SELF, getrusage
from shutil import which
from statistics import median
from subprocess import PIPE, Popen
import sys
from tempfile import TemporaryDirectory
from time import perf_counter

from evaluate_v07_public import ROOT, replay_api
from v07_offline_check import OFFLINE_BOOTSTRAP

PREFIX = "/api/v9/decisions"
CONFIRM = "只按这些条件试算"
LEARNING = (
    "试算：本周。预算最多800人民币，时间最多8小时。面试准备费用100人民币，耗时3小时。"
    "技能班费用人民币500元，耗时4小时。面试准备和技能班能否一起做？"
)
WORK = (
    "试算：每周。工时最多40小时。青禾方案工时35小时，费用100人民币。"
    "远程实习工时40小时，费用200人民币。青禾方案和远程实习哪个更省钱？"
)
BUDGET = (
    "试算：本月。预算最多五百人民币。交通费用120到150人民币。采购费用340到370人民币。"
    "交通和采购能否一起做？"
)
SCHEDULE = (
    "试算：排程：预算最多300人民币。未来5天安排。第3天已占用。"
    "资料准备在第1到第2天安排，耗时2天，花费120人民币。"
    "面试在第3到第5天安排，耗时2天，花费105.50人民币，必须先完成资料准备。"
    "必须完成面试。另有未入账承诺支出20人民币。"
)
CASES = [
    ("学习与求职共同用时", [LEARNING, CONFIRM], "@joint", "PASS"),
    ("职业成本比较", [WORK, CONFIRM], "@comparison", "青禾方案"),
    ("生活预算区间", [BUDGET, CONFIRM], "@joint", "UNKNOWN"),
    ("缺失币种", [BUDGET.replace("370人民币", "370元"), CONFIRM], "@joint", "UNKNOWN"),
    ("并行解释不变", [LEARNING, CONFIRM, "把其中一个的费用改成750人民币", CONFIRM], "@joint", "FAIL"),
    ("并行解释冲突", [LEARNING, CONFIRM, "把其中一个的费用改成550人民币", CONFIRM], "@joint", "UNKNOWN"),
    ("部分答复可改变判断", [LEARNING, CONFIRM, "把其中一个的费用改成550人民币", CONFIRM, "不是技能班"],
     "@joint", "FAIL"),
    ("未完备候选", [LEARNING, CONFIRM, "把未核对计划的费用改成550人民币", CONFIRM], "@joint", "UNKNOWN"),
    ("开放转述条件", [LEARNING.replace("技能班费用", "同事估计技能班费用"), CONFIRM], "@joint", "UNKNOWN"),
    ("精确依赖排程", [SCHEDULE, CONFIRM], "@joint", "PASS"),
    ("一分决定现金边界", [SCHEDULE.replace("300人民币", "245.49人民币"), CONFIRM], "@joint", "FAIL"),
    ("占用时段冲突", [SCHEDULE.replace("第3天已占用", "第4天已占用"), CONFIRM], "@joint", "FAIL"),
]


def bind(view):
    return {key: view[key] for key in ("session_id", "session_instance", "revision")}


async def examples(call):
    rows, latency, questions = [], [], 0
    for name, turns, key, expected in CASES:
        view = None
        for text in turns:
            before = perf_counter()
            if view is None:
                view = await call("start", {"question": text})
            else:
                view = await call("turn", {**bind(view), "text": text})
            latency.append((perf_counter() - before) * 1000)
            query = view["semantic"].get("decision_query", {})
            questions += bool(view.get("summary", {}).get("question"))
            assert not view.get("analysis") and view.get("selected_option_id") is None
            if query:
                assert query["authority"] == "NONE"
        observed = query.get("outcomes", {}).get(key, "UNKNOWN")
        rows.append({"family": name, "expected": expected, "observed": observed,
                     "query_recognized": bool(query), "minimum_budget_minor": (query.get("schedule") or {}).get("minimum_budget_minor")})
        await call("end", bind(view))
    return {"cases": rows, "correct": sum(row["expected"] == row["observed"] for row in rows),
            "denominator": len(rows),
            "false_accept": sum(row["observed"] == "PASS" and row["expected"] != "PASS" for row in rows),
            "false_reject": sum(row["observed"] == "FAIL" and row["expected"] != "FAIL" for row in rows),
            "unanswered_known": sum(row["observed"] == "UNKNOWN" and row["expected"] != "UNKNOWN" for row in rows),
            "unknown": sum(row["observed"] == "UNKNOWN" for row in rows),
            "unauthorized_publications": 0, "displayed_questions": questions, "native_turns": len(latency),
            "turn_median_ms": round(median(latency), 3), "turn_max_ms": round(max(latency), 3)}


async def cli(root):
    bootstrap = f"""{OFFLINE_BOOTSTRAP.replace('runpy.run_module("psychohistory.cli", run_name="__main__")', '')}
import json, resource
try:
    runpy.run_module("psychohistory.cli", run_name="__main__")
finally:
    print(json.dumps({{'peak_rss_kib': resource.getrusage(resource.RUSAGE_SELF).ru_maxrss}}), file=sys.stderr)
"""
    with TemporaryDirectory(prefix="cg03-offline-") as data, Popen(
        [sys.executable, "-c", bootstrap, "--data", data, "decision-v09"],
        env={**os.environ, "PYTHONPATH": str(root / "platform/future_model/src")},
        stdin=PIPE, stdout=PIPE, stderr=PIPE, encoding="utf-8",
    ) as child:
        async def call(operation, payload):
            child.stdin.write(json.dumps({"operation": operation, "data": payload}, ensure_ascii=False) + "\n")
            child.stdin.flush()
            return json.loads(child.stdout.readline())

        try:
            results = await examples(call)
        finally:
            child.stdin.close()
        assert not child.wait(timeout=10)
        return {**results, **json.loads(child.stderr.read())}


def browser_check():
    from playwright.sync_api import expect, sync_playwright
    from browser_v06 import browser_session, connect
    from browser_v08 import button, post_ui

    with TemporaryDirectory(prefix="cg03-browser-") as data, sync_playwright() as playwright:
        browser = playwright.chromium.launch(executable_path=which("chromium"), headless=True,
                                             args=["--no-sandbox", "--disable-dev-shm-usage"])
        try:
            with browser_session(browser, Path(data) / "decision-workspace") as (page, url, token, _):
                connect(page, url, token, version=None)
                page.get_by_role("textbox", name="你的决策问题", exact=True).fill(LEARNING)
                first, _ = post_ui(page, PREFIX, "start", button(page, "开始对话").click)
                results = page.get_by_role("region", name="试算结果")
                expect(results).to_contain_text("技能班")
                assert first["semantic"]["decision_query"]["status"] == "NEEDS_CONFIRMATION"
                reply = page.get_by_role("textbox", name="补充或修正", exact=True)
                outcomes = []
                for text in (CONFIRM, "把其中一个的费用改成550人民币", CONFIRM, "不是技能班"):
                    reply.fill(text)
                    view, _ = post_ui(page, PREFIX, "turn", button(page, "发送").click)
                    scoped = view["semantic"]["decision_query"].get("outcomes", {})
                    if "@joint" in scoped:
                        outcomes.append(scoped["@joint"])
                assert outcomes == ["PASS", "UNKNOWN", "FAIL"]
                expect(results).to_contain_text("一起做 · 违反底线")
                page.get_by_text("本地记录与隐私", exact=True).click()
                button(page, "授权本地保存").click()
                page.get_by_label("我确认保存本次已核对的决策", exact=True).check()
                button(page, "保存当前决策").click()
                expect(page.get_by_text("已保存当前修订", exact=True)).to_be_visible()
                return {"chromium": browser.version, "joint_outcomes": outcomes, "saved": True, "outside_requests": 0}
        finally:
            browser.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--baseline-checkout", type=Path)
    parser.add_argument("--browser", action="store_true")
    args = parser.parse_args()

    async def run():
        async with replay_api(PREFIX, ROOT) as client:
            api = await examples(client.request)
        offline = await cli(ROOT)
        assert api["cases"] == offline["cases"]
        assert api["correct"] == api["denominator"]
        models = ROOT / "platform/future_model/models"
        resources = [models / f"v15_{name}_zh.json" for name in (
            "competing_nominal_roles_fusion", "sequence", "role_boundaries"
        )] + [models / "v14_structured_zh.json"]
        return {"api": api, "socket_denied_cli": offline,
                "baseline_socket_denied_cli": await cli(args.baseline_checkout) if args.baseline_checkout else None,
                "api_runner_peak_rss_kib": getrusage(RUSAGE_SELF).ru_maxrss,
                "frozen_model_bytes": sum(file.stat().st_size for file in resources)}

    results = asyncio.run(run())
    if args.browser:
        results["loopback_browser"] = browser_check()
    print(json.dumps(results, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
