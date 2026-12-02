"""Verify continued phase narrowing and exact conditional screening in native hosts."""

import argparse
import asyncio
import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from evaluate_v07_public import CORPORA, bind, load_corpus
from verify_v14_runtime import authenticated_api, offline_cli


OPTIONS = "我想在「方案甲」和「方案乙」之间选一个。"
CASES = {
    "accuracy_min": (
        "方案甲：准确率95%。方案乙：准确率85%。准确率必须不低于90%。",
        "准确率的要求仅用于正式交付，试验阶段不套用这个底线。",
    ),
    "cost_max": (
        "方案甲费用为四百元。方案乙费用为六百元。预算最多五百元。",
        "预算的要求仅用于正式上线，内部试运行不适用。",
    ),
    "duration_walk_max": (
        "方案甲：步行时间为八分钟。方案乙：步行时间为十二分钟。步行时间最多十分钟。",
        "步行上限的要求仅用于正式验收，预演阶段不执行这项要求。",
    ),
}
REPLACEMENTS = {
    "accuracy_min": ("准确率下限改为82%。", "0.82"),
    "cost_max": ("预算上限改为600元。", "600"),
    "duration_walk_max": ("步行上限改为12分钟。", "12"),
}


async def scope_pair(client, initial, change, field):
    view = await client.request("start", {"question": initial})
    [original] = [claim for claim in view["claims"] if claim["field"] == field]
    preview = await client.request("turn", {**bind(view), "text": change})
    [candidate] = preview["semantic"]["turns"][-1]["scope_narrowing_candidates"]
    [draft] = [claim for claim in preview["claims"] if claim["field"] == f"scope_narrowing:{field}"]
    assert draft["prior_ids"] == [original["id"]] and draft["status"] == "PROVISIONAL"
    assert draft["supersedes"] is None and candidate["authority"] == "NONE" and preview["analysis"] is None
    assert candidate["prior_source_revision"] == original["source_revision"]
    for key in ("target", "included", "excluded"):
        anchor = candidate[key]
        assert change[anchor["span"]["start"]:anchor["span"]["end"]] == anchor["source"]
    view = await client.request("turn", {**bind(preview), "text": "对。"})
    assert view["claims"] == preview["claims"] and view["summary"]["focus"] is None and view["analysis"] is None
    view = await client.request("confirm_scope_narrowing", {**bind(view), "candidate_id": candidate["id"],
                                "prior_claim_id": original["id"], "confirmed": True, "confirm_prior_value": True})
    by_id = {claim["id"]: claim for claim in view["claims"]}
    assert by_id[draft["id"]]["prior_ids"] == [original["id"]] and by_id[draft["id"]]["supersedes"] is None
    assert by_id[original["id"]]["status"] == by_id[draft["id"]]["status"] == "USER_CONFIRMED"
    assert by_id[original["id"]]["value"] == original["value"] and view["analysis"] is None
    return view, draft, candidate, original


async def replay(client, *, rebind=False):
    [case] = [row for source in CORPORA for row in load_corpus(*source) if row["id"] == "S13"]
    first, change = (row["text"] for row in case["turns"])
    view, draft, _, original = await scope_pair(client, first, change, "accuracy_min")
    fixed = {"source": draft["source"], "prior_source": original["source"], "prior_value": original["value"]}
    await client.request("end", bind(view))
    cases = {}
    for field, (initial, edit) in CASES.items():
        view, draft, candidate, original = await scope_pair(client, OPTIONS + initial, edit, field)
        view = await client.request("confirm", {**bind(view), "accept_context": True,
            "option_ids": [item["id"] for item in view["options"]],
            "claim_ids": [item["id"] for item in view["claims"] if item["status"] == "PROVISIONAL"]})
        assert view["analysis"] is None
        results = {}
        for label, expected in (("included", ["ACCEPT", "REJECT"]), ("excluded", ["ACCEPT", "ACCEPT"])):
            phase = candidate[label]["source"]
            view = await client.request("confirm_scope_phase", {**bind(view), "scope_claim_id": draft["id"],
                                        "phase": phase, "confirmed": True})
            analysis = view["analysis"]
            assert view["scope_phase"]["phase"] == phase
            verdicts = [item["status"] for item in analysis["feasibility"]]
            constraints = [item["threshold"] for item in view["state"]["constraints"] if item["id"] == f"talk-{field}"]
            assert verdicts == expected and constraints == ([original["value"]] if label == "included" else [])
            results[phase] = verdicts
        cases[field] = {"threshold": original["value"], "operator": original["operator"], "results": results}
        if rebind:
            text, value = REPLACEMENTS[field]
            view = await client.request("turn", {**bind(view), "text": text})
            [threshold] = [claim for claim in view["claims"] if claim["field"] == field
                           and claim["kind"] == "revision" and claim["status"] == "PROVISIONAL"]
            assert threshold["prior_ids"] == [original["id"]] and view["analysis"] is None
            view = await client.request("confirm", {**bind(view), "corrections": [
                {"claim_id": threshold["id"], "supersedes": original["id"]}], "accept_context": True})
            scope = next(claim for claim in view["claims"] if claim["id"] == draft["id"])
            assert scope["scope_rebind_claim_id"] == threshold["id"] and "scope_phase" not in view
            assert view["analysis"] is None
            view = await client.request("rebind_scope_narrowing", {**bind(view), "scope_claim_id": draft["id"],
                                        "replacement_claim_id": threshold["id"], "confirmed": True})
            [rebound] = [claim for claim in view["claims"] if claim["field"] == draft["field"]
                         and claim["status"] == "USER_CONFIRMED"]
            assert rebound["supersedes"] == draft["id"] and rebound["prior_ids"] == [threshold["id"]]
            assert rebound["source"] == draft["source"] and rebound["source_revision"] == draft["source_revision"]
            assert view["analysis"] is None and "scope_phase" not in view
            updated = {}
            for label, expected in (("included", [value]), ("excluded", [])):
                phase = candidate[label]["source"]
                view = await client.request("confirm_scope_phase", {**bind(view), "scope_claim_id": rebound["id"],
                                            "phase": phase, "confirmed": True})
                constraints = [item["threshold"] for item in view["state"]["constraints"] if item["id"] == f"talk-{field}"]
                verdicts = [item["status"] for item in view["analysis"]["feasibility"]]
                assert constraints == expected and verdicts == ["ACCEPT", "ACCEPT"]
                updated[phase] = {"thresholds": constraints, "verdicts": verdicts}
            view = await client.request("withdraw_evidence", {**bind(view), "claim_ids": [threshold["id"]],
                                                              "confirmed": True})
            assert view["analysis"] is None and "scope_phase" not in view
            cases[field]["rebound"] = {"phases": updated, "withdrawal_blocks_analysis": True}
        await client.request("end", bind(view))
    return {"fixed": fixed, "screening": cases}


def verify_browser(model, digest, executable, rebind):
    from playwright.sync_api import expect, sync_playwright
    from browser_v06 import browser_session, connect
    from browser_v08 import button, post_ui

    prefix = "/api/v9/decisions"
    options = ("--candidate-model", str(model), "--candidate-sha256", digest)
    with TemporaryDirectory(prefix="ph-cg02-scope-") as directory, sync_playwright() as playwright:
        browser = playwright.chromium.launch(executable_path=executable, headless=True,
                                              args=["--no-sandbox", "--disable-dev-shm-usage"])
        try:
            with browser_session(browser, Path(directory) / "workspace", serve_options=options) as (page, url, token, _):
                connect(page, url, token, version=None)
                initial, edit = CASES["accuracy_min"]
                page.get_by_role("textbox", name="你的决策问题", exact=True).fill(OPTIONS + initial)
                post_ui(page, prefix, "start", button(page, "开始对话").click)
                reply = page.get_by_role("textbox", name="补充或修正", exact=True)
                reply.fill(edit)
                post_ui(page, prefix, "turn", button(page, "发送").click)
                region = page.get_by_role("region", name="核对适用阶段")
                expect(region).to_be_visible()
                action = region.get_by_role("button", name="确认原要求", exact=False)
                view, request = post_ui(page, prefix, "confirm_scope_narrowing", action.click)
                assert request["confirm_prior_value"] is True and view["analysis"] is None
                form = page.get_by_role("form", name="核对与确认")
                form.get_by_role("checkbox", name="我已说明本次目的和硬约束").check()
                form.get_by_role("checkbox", name="我已核对本组理解").check()
                post_ui(page, prefix, "confirm", button(form, "确认本组理解").click)
                results = {}
                for phase in ("正式交付", "试验阶段"):
                    action = button(region, f"按「{phase}」计算")
                    view = post_ui(page, prefix, "confirm_scope_phase", action.click)[0]
                    results[phase] = [row["status"] for row in view["analysis"]["feasibility"]]
                assert results == {"正式交付": ["ACCEPT", "REJECT"], "试验阶段": ["ACCEPT", "ACCEPT"]}
                if rebind:
                    text, _ = REPLACEMENTS["accuracy_min"]
                    reply.fill(text)
                    draft = post_ui(page, prefix, "turn", button(page, "发送").click)[0]
                    assert draft["analysis"] is None and "scope_phase" not in draft
                    form.get_by_role("checkbox", name="我已说明本次目的和硬约束").check()
                    form.get_by_role("checkbox", name="我已核对本组理解").check()
                    checked = post_ui(page, prefix, "confirm", button(form, "确认本组理解").click)[0]
                    assert checked["analysis"] is None
                    action = region.get_by_role("button", name="确认原阶段仍适用", exact=False)
                    view, request = post_ui(page, prefix, "rebind_scope_narrowing", action.click)
                    assert request["confirmed"] is True and view["analysis"] is None and "scope_phase" not in view
                    action = button(region, "按「正式交付」计算")
                    view = post_ui(page, prefix, "confirm_scope_phase", action.click)[0]
                    assert [row["status"] for row in view["analysis"]["feasibility"]] == ["ACCEPT", "ACCEPT"]
                    return {"rebound_included": ["ACCEPT", "ACCEPT"], "prior_phase_cleared": True}
                reply.fill("准确率必须不低于92%。")
                view = post_ui(page, prefix, "turn", button(page, "发送").click)[0]
                assert view["analysis"] is None
                for phase in results:
                    expect(button(region, f"按「{phase}」计算")).to_be_disabled()
                return results
        finally:
            browser.close()


async def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("model", type=Path)
    parser.add_argument("sha256")
    parser.add_argument("--chromium")
    parser.add_argument("--rebind", action="store_true")
    args = parser.parse_args()
    results = {}
    for transport in (authenticated_api, offline_cli):
        async with transport(args.model.resolve(), args.sha256) as client:
            results[transport.__name__] = await replay(client, rebind=args.rebind)
    assert results["authenticated_api"] == results["offline_cli"]
    canonical = json.dumps(results, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    receipt = {"sha256": hashlib.sha256(canonical.encode()).hexdigest(), **results}
    if args.chromium:
        receipt["browser"] = await asyncio.to_thread(verify_browser, args.model.resolve(), args.sha256,
                                                     args.chromium, args.rebind)
    print(json.dumps(receipt, ensure_ascii=False, sort_keys=True, indent=2))


if __name__ == "__main__":
    asyncio.run(main())
