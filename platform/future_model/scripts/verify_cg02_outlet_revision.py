"""Verify the exact pair of scoped inventory statements in normal product entry points."""

import argparse
import asyncio
from hashlib import sha256
import json
from pathlib import Path

from evaluate_v07_public import bind
from verify_cr12_budget_edit_transport import assert_rejected
from verify_v14_runtime import authenticated_api, offline_cli


PRIOR = "我们两个人都得能用厨房。想买电饭煲或者买小烤箱，家里只有一个空插座。"
CHANGE = "插座数量刚核实是两个，之前那个数字不准。"
DECISION = "我想在「方案甲」和「方案乙」之间选一个。方案甲费用200元。方案乙费用300元。预算不能超过250元。"
OPERATION = "confirm_outlet_revision"


def selection(view):
    [item] = view["semantic"]["pending_outlet_confirmations"]
    return {"location": item["location"], "availability": item["availability"], "confirmed": True,
            **{role: {field: item[role][field] for field in ("candidate_id", "source_revision")}
               for role in ("source", "prior_source")}}


def audit(view, texts):
    original, current = [claim for claim in view["claims"] if claim["field"].startswith("open_quantity:")]
    assert original["status"] == "OBSOLETE" and original["confirmed_at"] is None
    assert current["status"] == "USER_CONFIRMED" and current["supersedes"] is None
    assert current["replaces_proposal"] == original["id"] and current["prior_ids"] == [original["id"]]
    assert not view["semantic"].get("pending_outlet_confirmations")
    records = []
    for claim, text in zip((original, current), texts, strict=True):
        source = claim["metadata"]["observation_source"]
        span = source["anchor"]["span"]
        assert text[span["start"]:span["end"]] == source["anchor"]["source"] == claim["source"]
        assert source["raw_sha256"] == sha256(text.encode()).hexdigest()
        assert source["revision"] == claim["source_revision"]
        records.append({key: claim[key] for key in ("field", "subject", "value", "unit", "status")} | {"source": source})
    return records, current["id"]


async def replay(client):
    initial = await client.request("start", {"question": PRIOR})
    changed = await client.request("turn", {**bind(initial), "text": CHANGE})
    reviewed = selection(changed)
    previous, pending = [item for item in changed["claims"] if item["field"].startswith("open_quantity:")]
    assert previous["status"] == pending["status"] == "REVIEW_REQUIRED" and pending["prior_ids"] == [previous["id"]]
    await assert_rejected(client, "confirm", changed, http_status=422, claim_ids=[previous["id"]])
    await assert_rejected(client, "confirm", changed, http_status=422, corrections=[
        {"claim_id": pending["id"], "supersedes": previous["id"], "replace_provisional": True},
    ])
    assert (reviewed["location"], reviewed["availability"]) == ("家里", "FREE")
    await assert_rejected(client, OPERATION, changed, http_status=422, **(reviewed | {"availability": "TOTAL"}))
    checked = await client.request(OPERATION, {**bind(changed), **reviewed})
    home, current = audit(checked, (PRIOR, CHANGE))
    assert current == pending["id"]
    assert [item["value"] for item in home] == ["1", "2"]
    assert [item["source"] for item in checked["semantic"]["blocking_obligations"]] == ["我们两个人都得能用厨房"]
    assert checked["analysis"] is None and not checked["state"]["constraints"]
    removed = await client.request("withdraw_evidence", {**bind(checked), "claim_ids": [current], "confirmed": True})
    await assert_rejected(client, OPERATION, removed, http_status=422, **reviewed)
    await client.request("end", bind(removed))

    initial = await client.request("start", {"question": DECISION})
    checked = await client.request("confirm", {**bind(initial), "accept_context": True,
        "claim_ids": [item["id"] for item in initial["claims"]], "option_ids": [item["id"] for item in initial["options"]]})
    original = "办公室一共有四个插座。"
    correction = "办公室插座总数改为零个。"
    observed = await client.request("turn", {**bind(checked), "text": original})
    changed = await client.request("turn", {**bind(observed), "text": correction})
    confirmed = await client.request(OPERATION, {**bind(changed), **selection(changed)})
    office, _ = audit(confirmed, (original, correction))
    assert [item["value"] for item in office] == ["4", "0"]
    analyzed = await client.request("confirm", {**bind(confirmed), "accept_context": True})
    screening = [item["status"] for item in analyzed["analysis"]["feasibility"]]
    assert screening == ["ACCEPT", "REJECT"] and [item["threshold"] for item in analyzed["state"]["constraints"]] == ["250"]
    await client.request("end", bind(analyzed))
    return {"home_available": home, "office_total": office, "unrelated_budget_verdicts": screening}


async def native(model, digest):
    results = {}
    for transport in (authenticated_api, offline_cli):
        async with transport(model, digest) as client:
            results[transport.__name__] = await replay(client)
    assert results["authenticated_api"] == results["offline_cli"]
    encoded = json.dumps(results, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()
    return {"sha256": sha256(encoded).hexdigest(), **results}


def browser(model, digest):
    from shutil import which
    from tempfile import TemporaryDirectory
    from playwright.sync_api import expect, sync_playwright
    from browser_v06 import browser_session, connect
    from browser_v08 import button, post_ui, session

    api = "/api/v9/decisions"
    options = ("--candidate-model", str(model), "--candidate-sha256", digest)
    with TemporaryDirectory(prefix="ph-cg02-outlets-") as directory, sync_playwright() as playwright:
        chromium = playwright.chromium.launch(executable_path=which("chromium"), headless=True,
                                               args=["--no-sandbox", "--disable-dev-shm-usage"])
        try:
            with browser_session(chromium, Path(directory) / "workspace", serve_options=options) as (page, url, token, _):
                connect(page, url, token, version=None)
                page.get_by_role("textbox", name="你的决策问题", exact=True).fill(PRIOR)
                post_ui(page, api, "start", button(page, "开始对话").click)
                reply = page.get_by_role("textbox", name="补充或修正", exact=True)
                reply.fill(CHANGE)
                changed, _ = post_ui(page, api, "turn", button(page, "发送").click)
                region = page.get_by_role("region", name="核对插座数量")
                expect(region).to_contain_text("家里 · 空插座 · 2 个")
                expect(region).to_contain_text("原草案 1 个（未确认）")
                expect(region).to_contain_text(CHANGE.removesuffix("。"))
                checked, sent = post_ui(page, api, OPERATION, lambda: button(region, "替换草案，只确认 2 个").press("Enter"))
                assert sent == {**session(changed), **selection(changed)}
                records, _ = audit(checked, (PRIOR, CHANGE))
                expect(region).to_have_count(0)
                expect(reply).to_be_focused()
                return {"statuses": [item["status"] for item in records], "keyboard_focus": True}
        finally:
            chromium.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("model", type=Path)
    parser.add_argument("sha256")
    parser.add_argument("--browser", action="store_true")
    args = parser.parse_args()
    path = args.model.resolve()
    result = browser(path, args.sha256) if args.browser else asyncio.run(native(path, args.sha256))
    print(json.dumps(result, ensure_ascii=False, sort_keys=True, indent=2))
