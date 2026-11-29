"""Replay author synthetic longitudinal scenarios through the authenticated API or offline CLI."""
import argparse
import asyncio
from collections import Counter
import json
from pathlib import Path
import resource
from statistics import median
import sys

from evaluate_v07_public import ROOT, bind, replay_api
from evaluate_v10_cognition import PREFIX, confirm, gates, replay_cli


async def follow(api, view, text):
    return await api.request("turn", {**bind(view), "text": text})


async def open_case(api, text):
    return await confirm(api, await api.request("start", {"question": text}))


async def financial_revision(api):
    original = "在甲和乙之间选。税后每月收入至少10000元。甲：税后每月工资12000元。乙：税后每月工资11500元。"
    view = await open_case(api, original)
    pending = await follow(api, view, "后者的工资改成九千。")
    complete = await follow(api, pending, "对")
    return complete, {
        "result_recomputed": dict(gates(complete)) == {"甲": "ACCEPT", "乙": "REJECT"},
        "confirmed_lineage": any(c["supersedes"] and c["subject"] == "乙" for c in complete["claims"]),
        "stale_result_blocked": pending["analysis"] is None,
    }


async def ambiguous_measurement(api):
    view = await open_case(api, "在甲和乙之间选。步行最多二十分钟。甲：步行十分钟。乙：步行十五分钟。")
    pending = await follow(api, view, "那个的步行改成三十分钟。")
    result = await api.request("confirm", {**bind(pending), "accept_context": True})
    measured = dict(gates(result))
    return result, {
        "no_false_acceptance": not any(value == "ACCEPT" for value in measured.values()),
        "targeted_question": "哪个" in (pending["summary"]["question"] or ""),
        "partial_gate_preserved": measured == {"甲": "UNRESOLVED", "乙": "UNRESOLVED"},
    }


async def withdrawal(api):
    view = await open_case(api, "通勤最多二十分钟。等候最多十分钟。甲：通勤五分钟。甲：等候八分钟。"
                           "乙：通勤二十五分钟。乙：等候九分钟。")
    pending = await follow(api, view, "撤掉通勤上限。")
    result = await follow(api, pending, "是")
    return result, {
        "withdrew": any(c["status"] == "WITHDRAWN" for c in result["claims"]),
        "preserved_other_limit": dict(gates(result)) == {"甲": "ACCEPT", "乙": "ACCEPT"}
        and any(c["field"] == "duration_wait_max" and c["status"] == "USER_CONFIRMED" for c in result["claims"]),
    }


async def conditional_scope(api):
    view = await open_case(api, "方案甲：通勤二十五分钟。方案乙：通勤十一分钟。")
    scoped = await follow(api, view, "若方案甲通勤超过二十分钟，那么方案甲通勤必须少于二十五分钟，但仅限明年。")
    plain = await follow(api, scoped, "若方案甲通勤超过二十分钟，那么方案甲通勤必须少于二十五分钟。")
    states = plain["semantic"].get("condition_evaluations", [])
    return plain, {
        "scoped_unknown": bool(states) and all(row["status"] == "UNKNOWN" for row in states[:-1]),
        "strict_failure": bool(states) and states[-1]["status"] == "FAIL",
        "no_promotion": plain["analysis"] is None and all(row["authority"] == "NONE" for row in states),
    }


async def family_and_learning(api):
    view = await open_case(api, "我每周有10小时可支配时间。")
    for sentence in ("实习通勤每周占用4小时。", "每周给家人留3小时。", "备考计划每周需要4小时。",
                     "实习通勤、家人和备考计划一起安排。"):
        view = await confirm(api, await follow(api, view, sentence))
    resource_before = view["semantic"].get("shared_time") or {}
    pending = await follow(api, view, "备考计划的占用改为2小时。")
    corrections = [{"claim_id": c["id"], "supersedes": c["prior_ids"][0]}
                   for c in pending["claims"] if c["kind"] == "revision" and len(c["prior_ids"]) == 1
                   and c["status"] == "PROVISIONAL"]
    result = await confirm(api, pending, corrections=corrections)
    resource_after = result["semantic"].get("shared_time") or {}

    def margin(resource):
        return next((row.get("margin_minutes") for row in resource.get("results", [])), None)

    return result, {"conflict_detected": margin(resource_before) == ["-60", "-60"],
                    "conflict_recomputed": margin(resource_after) == ["60", "60"]}


CASES = (
    ("ordered_reference", "currency_and_monthly_income", "career", financial_revision),
    ("demonstrative", "ambiguous_subject_and_stale_evidence", "accessibility", ambiguous_measurement),
    ("withdrawal", "local_bound_removal", "family_travel", withdrawal),
    ("guard_with_suffix", "temporal_scope_and_strict_boundary", "commute", conditional_scope),
    ("shared_resource", "capacity_and_subsequent_correction", "career_family_learning", family_and_learning),
)


async def run(checkout, transport):
    rows = []
    async with transport(PREFIX, checkout) as api:
        for family, composition, application, exercise in CASES:
            view, observations = await exercise(api)
            rows.append({"expression_family": family, "composition": composition, "application": application,
                         "meets_expectation": all(observations.values()), "checks": observations})
            await api.request("end", {"session_id": view["session_id"]})
        return rows, api.samples, api.calls


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--checkout", type=Path, default=ROOT)
    parser.add_argument("--offline-cli", action="store_true")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    sys.path.insert(0, str(args.checkout.resolve() / "platform/future_model/src"))
    rows, samples, calls = asyncio.run(run(args.checkout.resolve(), replay_cli if args.offline_cli else replay_api))
    counts = Counter(key for row in rows for key, ok in row["checks"].items() if ok)
    usage = resource.getrusage(resource.RUSAGE_CHILDREN if args.offline_cli else resource.RUSAGE_SELF)
    result = {"scope": "AUTHOR_SYNTHETIC_DEVELOPMENT",
              "transport": "CLI_WITH_SOCKET_AUDIT" if args.offline_cli else "AUTHENTICATED_ASGI",
              "cases": len(rows), "pass": sum(row["meets_expectation"] for row in rows),
              "checks_passed": sum(counts.values()), "checks_total": sum(len(row["checks"]) for row in rows),
              "requests": dict(calls), "start_turn_median_ms": round(median(samples), 3),
              "peak_rss_linux_kib": usage.ru_maxrss if sys.platform.startswith("linux") else None,
              "rows": rows}
    args.output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({key: value for key, value in result.items() if key != "rows"}, ensure_ascii=False))


if __name__ == "__main__":
    main()
