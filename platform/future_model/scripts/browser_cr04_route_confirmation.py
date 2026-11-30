"""Verify source-bound route confirmation in the local Chromium workbench."""

import argparse
import json
from pathlib import Path
import shutil
from tempfile import TemporaryDirectory

from playwright.sync_api import expect, sync_playwright

from browser_v06 import browser_session, connect
from browser_v08 import button, post_ui, session
from diagnose_cr04_unnamed_route_revision import EDIT, STATION, public_probe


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


def verify_measurements(page, url, token):
    connect(page, url, token, version=None)
    q = "我该选「方案甲」，还是「方案乙」？方案甲每周到岗1天，方案乙每周到岗4天。我每周最多到岗4天。"
    page.get_by_role("textbox", name="你的决策问题", exact=True).fill(q + STATION)
    initial, _ = post_ui(page, API, "start", button(page, "开始对话").click)
    measurements = page.get_by_role("region", name="核对步行实测")
    expect(measurements).to_have_count(0)
    view, _ = post_ui(page, API, "confirm_destination_bound",
                      lambda: button(page, "确认车站步行上限为 15 分钟（任何一套都）").press("Enter"))
    expect(measurements).to_have_count(0)

    def confirm_context():
        form = page.get_by_role("form", name="核对与确认")
        form.get_by_role("checkbox", name="我已说明本次目的和硬约束").check()
        form.get_by_role("checkbox", name="我已核对本组理解").check()
        return post_ui(page, API, "confirm", button(form, "确认本组理解").click)[0]

    def record(current, label, lower, source, *, upper="", effective=None, prior=None, check_reverse=False):
        prefix = "更正" if prior else "记录"
        name = f"{label} · 车站"
        button(measurements, f"{prefix}{name}步行实测").press("Enter")
        form = measurements.get_by_role("form", name=name, exact=True)
        first = form.get_by_role("textbox", name="实测分钟数或区间下界")
        second = form.get_by_role("textbox", name="区间上界（单次测量可留空）")
        expect(first).to_be_focused()
        first.fill(lower)
        form.get_by_role("textbox", name="实测来源").fill(source)
        submit = button(form, f"确认{prefix}实测")
        if check_reverse:
            second.fill("10.999999999999")
            submit.click()
            expect(form.get_by_role("alert")).to_contain_text("区间上界须大于或等于下界")
            expect(form).to_be_visible()
        second.fill(upper)
        result, sent = post_ui(page, API, "record_destination_observation", submit.click)
        option = next(item for item in current["options"] if item["label"] == label)
        minimum, maximum = effective or (lower, upper or lower)
        assert sent == {**session(current), "option_id": option["id"], "confirmed": True,
                        "observation": {"destination": "车站", "time_scope": "", "all_options": True,
                                        "interval": {"lower": minimum, "upper": maximum, "unit": "minute",
                                                     "kind": "fact", "source": source}},
                        **({"prior_claim_id": prior} if prior else {})}
        return result, sent

    def screening(current):
        return {row["label"]: row["status"] for row in current["analysis"]["feasibility"]}

    assert view["revision"] > initial["revision"]
    view = confirm_context()
    a, _ = record(view, "方案甲", "11.0", "甲方案计时记录", effective=("11", "11"), check_reverse=True)
    assert a["analysis"] is None
    expect(button(measurements, "记录方案乙 · 车站步行实测")).to_be_focused()
    b, sent = record(a, "方案乙", "13", "乙方案首次计时记录")
    at_15 = screening(b)
    assert at_15 == {"方案甲": "ACCEPT", "方案乙": "ACCEPT"}
    b_observation = b["claims"][-1]
    stale = page.request.post(f"{url}{API}/record_destination_observation", data=sent,
                              headers={"Authorization": f"Bearer {token}"})
    assert stale.status == 422
    reply = page.get_by_role("textbox", name="补充或修正", exact=True)
    expect(reply).to_be_focused()
    reply.fill(EDIT)
    post_ui(page, API, "turn", button(page, "发送").click)
    revised, _ = post_ui(page, API, "confirm_route_scope_revision",
                         lambda: button(page, "确认更正车站步行上限为 12 分钟（任何一套都）").press("Enter"))
    assert revised["analysis"] is None
    checked = confirm_context()
    at_12 = screening(checked)
    assert at_12 == {"方案甲": "ACCEPT", "方案乙": "REJECT"}
    uncertain, _ = record(checked, "方案乙", "11.50", "乙方案复测原始计时区间", upper="12.50",
                          effective=("11.5", "12.5"), prior=b_observation["id"])
    assert uncertain["analysis"] is None
    assert uncertain["claims"][-1]["supersedes"] == b_observation["id"]
    assert next(row for row in uncertain["claims"] if row["id"] == b_observation["id"])["status"] == "SUPERSEDED"
    expect(measurements).to_contain_text("11.5 至 12.5 分钟 · 乙方案复测原始计时区间")
    return {"at_15": at_15, "at_12": at_12, "missing_measurement_pauses": True,
            "crossing_measurement_pauses": True, "stale_status": stale.status, "exact_decimal_order": True}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("model", type=Path)
    parser.add_argument("sha256")
    parser.add_argument("--chromium", default=shutil.which("chromium"))
    parser.add_argument("--measurements", action="store_true")
    args = parser.parse_args()
    options = ("--candidate-model", str(args.model.resolve()), "--candidate-sha256", args.sha256)
    with TemporaryDirectory(prefix="ph-cr04-route-browser-") as directory, sync_playwright() as playwright:
        browser = playwright.chromium.launch(executable_path=args.chromium, headless=True,
                                               args=["--no-sandbox", "--disable-dev-shm-usage"])
        try:
            with browser_session(browser, Path(directory) / "workspace", serve_options=options) as (page, url, token, _):
                check = verify_measurements if args.measurements else verify
                result = check(page, url, token)
        finally:
            browser.close()
    print(json.dumps(result, ensure_ascii=False, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
