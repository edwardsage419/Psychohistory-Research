"""Verify explicit outlet count validation through the API and offline CLI."""
import argparse
import asyncio
import json
from pathlib import Path

from evaluate_v07_public import bind
from verify_cr12_budget_edit_transport import assert_rejected
from verify_cr12_refund_transport import turn
from verify_v14_runtime import authenticated_api, offline_cli


INVALID_RECORDS = {
    "fractional": ("空插座数量", "1.5个"), "halved": ("空闲插座数", "1个半"),
    "negative": ("可用插座数量", "-1个"), "range": ("插座总数", "两到三个"),
    "people": ("插座总量", "两人"), "distance": ("插座数", "两公里"),
}
INVALID_REPLACEMENTS = {
    "fractional_named": "把「家里」的「空插座数量」改为1.5个。",
    "people_bare_named": "把家里的空插座数量改为两人。",
    "fractional_implicit": "改成1.5个。",
    "fractional_inherited_unit": "改成1.5。",
}


def claims(view):
    return [claim for claim in view["claims"] if claim["field"].startswith("open_quantity:")]


def claim_receipt(claim):
    return {key: claim[key] for key in ("field", "subject", "value", "unit", "status")}


async def record(client, name, value):
    view = await client.request("start", {"question": f"记录「家里」的「{name}」为{value}。"})
    [draft] = claims(view)
    return await client.request("confirm", {**bind(view), "claim_ids": [draft["id"]]})


async def replace_and_confirm(client, name, initial, text, expected):
    before = await record(client, name, initial)
    after = await client.request("turn", {**bind(before), "text": text})
    old, draft = claims(after)
    assert (draft["value"], draft["unit"]) == expected and draft["prior_ids"] == [old["id"]]
    correction = [{"claim_id": draft["id"], "supersedes": old["id"]}]
    await assert_rejected(client, "confirm", before, http_status=422, corrections=correction)
    await assert_rejected(client, "confirm", after, http_status=422, claim_ids=[draft["id"]])
    checked = await client.request("confirm", {**bind(after), "corrections": correction})
    assert [claim["status"] for claim in claims(checked)] == ["SUPERSEDED", "USER_CONFIRMED"]
    await client.request("end", bind(checked))
    return [claim_receipt(claim) for claim in claims(checked)]


async def replay(transport, model, digest):
    reports = {"invalid_records": {}, "invalid_replacements": {}}
    async with transport(model, digest) as client:
        for name, (field, value) in INVALID_RECORDS.items():
            view = await client.request("start", {"question": f"记录「家里」的「{field}」为{value}。"})
            assert not claims(view) and "非负整数" in view["summary"]["question"]
            reports["invalid_records"][name] = view["summary"]["question"]
            await client.request("end", bind(view))
        for name, text in INVALID_REPLACEMENTS.items():
            before = await record(client, "空插座数量", "一个")
            after = await client.request("turn", {**bind(before), "text": text})
            [claim] = claims(after)
            assert claim["status"] == "UNKNOWN" and claim["value"] == "1"
            [edit] = turn(after)["edits"]
            assert edit["status"] == "UNRESOLVED_VALUE" and "非负整数" in after["summary"]["question"]
            ack = await client.request("turn", {**bind(after), "text": "对。"})
            assert not any(item["kind"] == "revision" for item in claims(ack))
            reports["invalid_replacements"][name] = {"edit_status": edit["status"], "prior": claim_receipt(claim)}
            await client.request("end", bind(ack))
        reports["zero"] = await replace_and_confirm(client, "插座总数", "2.0个", "改成零。", ("0", "item"))
        reports["continuous"] = await replace_and_confirm(client, "插座离地高度", "1.5米", "改成1.25。", ("1.25", "meter"))
        other = await record(client, "育苗盒", "1.5个")
        [claim] = claims(other)
        assert (claim["value"], claim["unit"], claim["status"]) == ("1.5", "item", "USER_CONFIRMED")
        reports["unregistered_fraction"] = claim_receipt(claim)
        await client.request("end", bind(other))
    return reports


async def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("model", type=Path)
    parser.add_argument("sha256")
    args = parser.parse_args()
    results = {}
    for transport in (authenticated_api, offline_cli):
        results[transport.__name__] = await replay(transport, args.model.resolve(), args.sha256)
    assert results["authenticated_api"] == results["offline_cli"]
    print(json.dumps(results, ensure_ascii=False, indent=2, sort_keys=True))


if __name__ == "__main__":
    asyncio.run(main())
