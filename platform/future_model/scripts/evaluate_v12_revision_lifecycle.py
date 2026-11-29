"""Evaluate the 认知生命周期 track on author-written synthetic conversations."""
import argparse
import asyncio
import json
from pathlib import Path
import os
import subprocess
import sys
from statistics import median

from evaluate_v07_public import ROOT, bind, replay_api
from evaluate_v10_cognition import PREFIX, confirm, gates, replay_cli
from evaluate_v11_continuity import ambiguous_measurement, financial_revision, follow, open_case, withdrawal


def shared(view):
    [result] = view["semantic"]["shared_time"]["results"]
    return result


async def successive_resource_edits(api):
    view = await open_case(api, "我每周有10小时可支配时间。修改计划每周需要4小时。")
    view = await confirm(api, await follow(api, view, "项目通勤每周占用7小时。"))
    view = await confirm(api, await follow(api, view, "项目通勤和修改计划一起安排。"))
    prior = next(c["id"] for c in view["claims"] if c["subject"] == "修改计划")
    pending = await follow(api, view, "修改计划的占用改为3小时。")
    first = next((c for c in pending["claims"] if c["kind"] == "revision"), {})
    latest = await follow(api, pending, "修改计划的占用改为2小时。")
    current = await follow(api, latest, "没错。")
    replacement = next((c for c in current["claims"] if c["supersedes"] == prior), {})
    dependencies = {entry["id"] for entry in shared(current)["dependencies"]}
    return current, {
        "initial_overbooked": shared(view).get("margin_minutes") == ["-60", "-60"],
        "pending_exact_readback": pending["summary"]["focus"] == f"confirm_correction:{first.get('id')}",
        "pending_resource_unknown": shared(pending)["status"] == "UNKNOWN",
        "older_draft_obsolete": any(c["id"] == first.get("id") and c["status"] == "OBSOLETE"
                                    for c in latest["claims"]),
        "native_confirmation_recomputed": shared(current).get("margin_minutes") == ["60", "60"],
        "dependencies_replaced": replacement.get("id") in dependencies and prior not in dependencies,
        "preparation_changed": view["result"]["layers"]["preparation"]["sha256"]
        != current["result"]["layers"]["preparation"]["sha256"],
    }


async def declined_readback(api):
    view = await open_case(api, "在甲和乙之间选。步行最多二十分钟。甲：步行十分钟。乙：步行十五分钟。")
    pending = await follow(api, view, "后者的步行改成三十分钟。")
    [draft] = [c for c in pending["claims"] if c["kind"] == "revision"]
    [prior] = draft["prior_ids"]
    dismissed = await follow(api, pending, "不对。")
    after_yes = await follow(api, dismissed, "对。")
    claims = {c["id"]: c for c in after_yes["claims"]}
    return after_yes, {
        "interpretation_dismissed": claims[draft["id"]]["status"] == "DISMISSED",
        "prior_still_disputed": claims[prior]["status"] == "UNKNOWN",
        "stray_yes_cannot_apply_draft": not any(c["supersedes"] == prior for c in claims.values()),
        "no_research_authority": any(row["outcome"] == "DISMISSED_INTERPRETATION"
                                     and row["claim_id"] == draft["id"] and row["research_use"] == "NOT_AUTHORIZED"
                                     for row in dismissed["semantic"]["reviewed_edits"]),
    }


async def strict_bound(api):
    view = await open_case(api, "步行必须少于二十分钟。甲：步行十二分钟。乙：步行九分钟。")
    prior = next(c["id"] for c in view["claims"] if c["field"] == "duration_walk_max")
    pending = await follow(api, view, "步行上限改为十二分钟。")
    try:
        stale = await follow(api, view, "对。")
        rejected = stale.get("status") == "REJECTED"
    except RuntimeError as error:
        if "此会话已更新" not in str(error):
            raise
        rejected = True
    current = await follow(api, pending, "是。")
    return current, {
        "old_revision_rejected": rejected,
        "pending_analysis_invalidated": pending["result"]["layers"]["calculation"]["status"] == "NOT_RUN",
        "strict_equality_rejected": dict(gates(current)) == {"甲": "REJECT", "乙": "ACCEPT"},
        "bound_replaced": any(c["supersedes"] == prior and c.get("operator") == "<" for c in current["claims"]),
    }


CASES = (financial_revision, ambiguous_measurement, withdrawal, strict_bound,
         declined_readback, successive_resource_edits)


async def run(transport, repository):
    async with transport(PREFIX, repository) as api:
        rows = []
        for case in CASES:
            view, checks = await case(api)
            rows.append({"case": case.__name__, "checks": checks})
            await api.request("end", bind(view))
        return rows, dict(api.calls), round(median(api.samples), 3)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--offline-cli", action="store_true")
    parser.add_argument("--output", type=Path)
    parser.add_argument("--checkout", type=Path, help="Replay using a fixed repository checkout")
    args = parser.parse_args()
    repository = args.checkout.resolve() if args.checkout else ROOT
    if args.checkout and not os.environ.get("PH_V12_LIFECYCLE_CHILD"):
        environment = {**os.environ, "PH_V12_LIFECYCLE_CHILD": "1",
                       "PYTHONPATH": str(repository / "platform/future_model/src")}
        return subprocess.run([sys.executable, str(Path(__file__).resolve()), *sys.argv[1:]],
                              env=environment, check=False).returncode
    rows, requests, median_ms = asyncio.run(run(replay_cli if args.offline_cli else replay_api, repository))
    result = {
        "track": "认知生命周期",
        "scope": "AUTHOR_SYNTHETIC_DEVELOPMENT",
        "transport": "CLI_WITH_SOCKET_AUDIT" if args.offline_cli else "AUTHENTICATED_ASGI",
        "cases_passed": sum(all(row["checks"].values()) for row in rows),
        "cases_total": len(rows),
        "checks_passed": sum(sum(row["checks"].values()) for row in rows),
        "checks_total": sum(len(row["checks"]) for row in rows),
        "requests": requests,
        "start_turn_median_ms": median_ms,
        "rows": rows,
    }
    output = json.dumps(result, ensure_ascii=False, indent=2) + "\n"
    if args.output:
        args.output.write_text(output, encoding="utf-8")
    print(output, end="")
    return int(result["cases_passed"] != result["cases_total"])


if __name__ == "__main__":
    raise SystemExit(main())
