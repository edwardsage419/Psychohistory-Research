"""Replay precise phase activation after original value confirmation in both release entries."""

import argparse
import asyncio
from fractions import Fraction
from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from evaluate_v07_public import bind
from verify_cg02_native_duration import confirm_all
from verify_cr12_budget_edit_transport import assert_rejected
from verify_v14_runtime import authenticated_api, offline_cli


BASE = ("我想在「方案甲」和「方案乙」之间选一个。方案甲费用200元。方案乙费用225元。预算不能超过250元。")
CASES = (
    ("accuracy_min", "方案甲准确率为92%。方案乙准确率为88%。准确率必须不低于九成。",
     "准确率的要求仅用于正式交付，试验阶段不套用这个底线。", "正式交付", "试验阶段", ">=", Fraction(9, 10)),
    ("duration_walk_max", "方案甲步行时长十分钟。方案乙步行时长十四分钟。步行时长必须少于十四分钟。",
     "步行上限仅用于正式验收，预演阶段不套用这个底线。", "正式验收", "预演阶段", "<", Fraction(14)),
)


def verify(view, field, operator, threshold, applicable):
    expected = ["ACCEPT", "REJECT"] if applicable else ["ACCEPT", "ACCEPT"]
    actual = [item["status"] for item in view["analysis"]["feasibility"]]
    assert actual == expected
    [budget] = [item for item in view["state"]["constraints"] if item["id"] == "talk-cost_max"]
    assert Fraction(budget["threshold"]) == 250
    bounds = [item for item in view["state"]["constraints"] if item["id"] == f"talk-{field}"]
    assert [(item["operator"], Fraction(item["threshold"])) for item in bounds] == (
        [(operator, threshold)] if applicable else []
    )
    [method] = [item for item in view["analysis"]["calculation_evidence"]["methods"]
                if item["method"] == "c028_interval_feasibility@1.0.0"]
    checks = [item["status"] for item in method["checks"] if item["constraint_id"] == f"talk-{field}"]
    assert checks == (["CERTAIN_PASS", "CERTAIN_FAIL"] if applicable else [])
    return {"verdicts": actual, "bounds": bounds, "checks": checks}


async def replay(client):
    receipts = {}
    for field, setup, edit, included, excluded, operator, threshold in CASES:
        before = await confirm_all(client, await client.request("start", {"question": BASE + setup}))
        unconditional = verify(before, field, operator, threshold, True)
        [original] = [item for item in before["claims"] if item["field"] == field]
        pending = await client.request("turn", {**bind(before), "text": edit})
        [draft] = [item for item in pending["claims"] if item["kind"] == "scope_narrowing"]
        [candidate] = pending["semantic"]["turns"][-1]["scope_narrowing_candidates"]
        assert pending["analysis"] is None and draft["prior_ids"] == [original["id"]]
        await assert_rejected(client, "confirm", pending, http_status=422, claim_ids=[draft["id"]])
        checked = await client.request("confirm_scope_narrowing", {
            **bind(pending), "candidate_id": candidate["id"], "prior_claim_id": original["id"], "confirmed": True,
        })
        [scope] = [item for item in checked["claims"] if item["kind"] == "scope_narrowing"]
        proof = scope["metadata"]["source_proof"]
        assert scope["id"] == draft["id"] and scope["status"] == "USER_CONFIRMED"
        assert proof["revision"] == pending["revision"] and proof["raw_sha256"] == sha256(edit.encode()).hexdigest()
        assert proof["anchor"]["source"] == edit
        context = await client.request("confirm", {**bind(checked), "accept_context": True})
        assert context["analysis"] is None
        results = {}
        for label, applies in ((included, True), (excluded, False)):
            context = await client.request("confirm_scope_phase", {
                **bind(context), "scope_claim_id": scope["id"], "phase": label, "confirmed": True,
            })
            results[label] = verify(context, field, operator, threshold, applies)
        metric = "准确率" if field == "accuracy_min" else "步行上限"
        changed = await client.request("turn", {**bind(context), "text": f"两个阶段都适用这项{metric}要求。"})
        await assert_rejected(client, "confirm_scope_phase", changed, http_status=422, scope_claim_id=scope["id"],
                              phase=excluded, confirmed=True)
        context = await client.request("confirm", {**bind(changed), "accept_context": True})
        assert context["analysis"] is None
        global_bound = await client.request("withdraw_evidence", {
            **bind(context), "claim_ids": [scope["id"]], "confirmed": True,
        })
        after = verify(global_bound, field, operator, threshold, True)
        await client.request("end", bind(global_bound))
        receipts[field] = {"unconditional": unconditional, "phases": results, "withdrawn_scope": after, "proof": proof}
    return receipts


def browser(model, digest, executable):
    from playwright.sync_api import expect, sync_playwright
    from browser_v06 import browser_session, connect
    from browser_v08 import button, post_ui

    prefix = "/api/v9/decisions"
    args = ("--candidate-model", str(model), "--candidate-sha256", digest)
    with TemporaryDirectory(prefix="ph-cg02-confirmed-phase-") as directory, sync_playwright() as playwright:
        chromium = playwright.chromium.launch(executable_path=executable, headless=True,
                                               args=["--no-sandbox", "--disable-dev-shm-usage"])
        try:
            with browser_session(chromium, Path(directory) / "workspace", serve_options=args) as (page, url, token, _):
                connect(page, url, token, version=None)
                _, setup, edit, included, excluded, _, _ = CASES[0]
                page.get_by_role("textbox", name="你的决策问题", exact=True).fill(BASE + setup)
                post_ui(page, prefix, "start", button(page, "开始对话").click)
                form = page.get_by_role("form", name="核对与确认")

                def confirm():
                    form.get_by_role("checkbox", name="我已说明本次目的和硬约束").check()
                    form.get_by_role("checkbox", name="我已核对本组理解").check()
                    return post_ui(page, prefix, "confirm", button(form, "确认本组理解").click)[0]

                before = confirm()
                assert [row["status"] for row in before["analysis"]["feasibility"]] == ["ACCEPT", "REJECT"]
                reply = page.get_by_role("textbox", name="补充或修正", exact=True)
                reply.fill(edit)
                post_ui(page, prefix, "turn", button(page, "发送").click)
                region = page.get_by_role("region", name="核对适用阶段")
                expect(region).to_contain_text(edit)
                _, sent = post_ui(page, prefix, "confirm_scope_narrowing", button(region, "确认适用阶段").click)
                assert sent["confirm_prior_value"] is False
                assert confirm()["analysis"] is None
                results = {}
                for phase in (included, excluded):
                    action = button(region, f"按「{phase}」计算")
                    shown = post_ui(page, prefix, "confirm_scope_phase", action.click)[0]
                    results[phase] = [row["status"] for row in shown["analysis"]["feasibility"]]
                assert results == {included: ["ACCEPT", "REJECT"], excluded: ["ACCEPT", "ACCEPT"]}
                reply.fill("两个阶段都适用这项准确率要求。")
                post_ui(page, prefix, "turn", button(page, "发送").click)
                assert confirm()["analysis"] is None
                withdrawal = page.get_by_role("region", name="核对阶段范围撤回")
                stop = withdrawal.get_by_role("button", name="停止使用阶段范围", exact=False)
                view, _ = post_ui(page, prefix, "withdraw_evidence", stop.click)
                results["撤回范围"] = [row["status"] for row in view["analysis"]["feasibility"]]
                assert results["撤回范围"] == ["ACCEPT", "REJECT"]
                expect(withdrawal).to_have_count(0)
                return results
        finally:
            chromium.close()


async def native(model, digest):
    result = {}
    for transport in (authenticated_api, offline_cli):
        async with transport(model, digest) as client:
            result[transport.__name__] = await replay(client)
    assert result["authenticated_api"] == result["offline_cli"]
    encoded = json.dumps(result, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()
    return {**result, "sha256": sha256(encoded).hexdigest()}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("model", type=Path)
    parser.add_argument("sha256")
    parser.add_argument("--chromium")
    args = parser.parse_args()
    if args.chromium:
        results = browser(args.model.resolve(), args.sha256, args.chromium)
    else:
        results = asyncio.run(native(args.model.resolve(), args.sha256))
    print(json.dumps(results, ensure_ascii=False, sort_keys=True, indent=2))
