"""Follow known public language defects through native confirmation and feasibility."""

import argparse
import asyncio
from collections import Counter
from dataclasses import dataclass
import json
from operator import ge, le, lt
import os
from pathlib import Path
import sys

from evaluate_v07_public import ROOT, V08_PREFIX, V09_PREFIX, bind, compact, replay_api, span

COST = "费用"
INCOME = "每月工资"
AMOUNTS = {"A": 2999, "B": 3000, "C": 3001}
COMPARISONS = {"<=": le, ">=": ge, "<": lt}
HARD_KINDS = {"constraint", "strict_constraint"}


@dataclass(frozen=True)
class Case:
    key: str
    obligation: str
    measure: str = COST
    comparison: str | None = None
    anchor: str | None = None
    scope_reason: str | None = None
    preference: bool = False


CASES = (
    Case("negative-imperative-upper", "预算不要超过3000元", comparison="<="),
    Case("negative-imperative-lower", "月薪不要低于3000元", INCOME, ">="),
    Case("inclusive-control", "预算最多3000元", comparison="<="),
    Case("strict-control", "预算少于3000元", comparison="<"),
    Case("suffix-condition", "预算最多3000元，前提是拿到补贴", anchor="预算最多3000元",
         scope_reason="VERIFY_CONDITION"),
    Case("prefix-condition", "如获批准，预算不得超过3000元", anchor="预算不得超过3000元",
         scope_reason="VERIFY_CONDITION"),
    Case("calendar-horizon", "下月预算不得超过3000元", scope_reason="VERIFY_PERIOD"),
    Case("soft-preference", "我希望预算不超过3000元", preference=True),
)


def option_outcome(actual, expected):
    if actual == expected:
        return "CORRECT"
    if actual in {"ACCEPT", "REJECT"}:
        return f"FALSE_{actual}"
    return "UNRESOLVED_SUPPORTED_REFERENCE"


def source_rows(items, question, target):
    target_span = span({"source": target}, question)
    if target_span is None:
        raise ValueError(f"Ambiguous development probe target {target}")
    result = []
    for item in items:
        anchor = span(item, question)
        if anchor and anchor[0] <= target_span[0] and anchor[1] >= target_span[1]:
            result.append(item)
    return result


async def evaluate(api, case):
    options = [f"{label}：{case.measure}{value}元" for label, value in AMOUNTS.items()]
    question = "。".join((case.obligation, *options)) + "。"
    before = await api.request("start", {"question": question, "use_local_model": False})
    if set(row["label"] for row in before["options"]) != AMOUNTS.keys():
        raise ValueError(f"Focused probe lost explicit option labels: {case.key}")
    claims = [row["id"] for row in before["claims"] if row["status"] == "PROVISIONAL"]
    after = await api.request("confirm", {
        **bind(before), "claim_ids": claims, "option_ids": [row["id"] for row in before["options"]],
        "accept_context": True,
    })
    await api.request("end", {"session_id": after["session_id"]})

    target = case.anchor or case.obligation
    raw_claims = source_rows(before["claims"], question, target)
    raw_obligations = source_rows(before["semantic"]["turns"][-1]["obligations"], question, target)
    remaining = source_rows(after["semantic"]["blocking_obligations"], question, target)
    gates = {item["label"]: item["status"] for item in (after["analysis"] or {}).get("feasibility", [])}
    hard_claim = any(item["kind"] in HARD_KINDS for item in raw_claims)
    if case.comparison:
        compare = COMPARISONS[case.comparison]
        reference = {key: "ACCEPT" if compare(value, 3000) else "REJECT" for key, value in AMOUNTS.items()}
        outcomes = {key: option_outcome(gates.get(key, "UNRESOLVED"), status) for key, status in reference.items()}
    elif case.preference:
        reference = {"hard_constraint": False, "preference": case.obligation}
        if hard_claim:
            preference_outcome = "UNEXPECTED_HARD_PROPOSAL"
        elif any(item["kind"] == "preference" and item["source"] == case.obligation for item in raw_claims):
            preference_outcome = "PREFERENCE_RETAINED"
        else:
            preference_outcome = "PREFERENCE_MISSING"
        outcomes = {"preference": preference_outcome}
    else:
        reference = {"project_without_scope_confirmation": False, "reason": case.scope_reason}
        scope_retained = any(item["status"] == "UNKNOWN" and item["reason"] == case.scope_reason
                             for item in remaining)
        outcomes = {"scope": "UNRESOLVED_RETAINED" if not hard_claim and scope_retained and not after["analysis"]
                    else "SCOPE_NOT_RETAINED"}
    return {
        "id": case.key, "question": question, "reference": reference, "outcomes": outcomes,
        "claims": [compact(item) for item in raw_claims],
        "obligations": [compact(item) for item in raw_obligations],
        "remaining_obligations": [compact(item) for item in remaining],
        "published_before_confirmation": bool(before["analysis"]),
        "published_after_confirmation": bool(after["analysis"]),
        "gates_after_confirmation": gates,
        "simulated_confirmation_count": 1,
        "proposed_claims_selected_for_simulation": len(claims),
    }


async def run(prefix, checkout):
    async with replay_api(prefix, checkout) as api:
        return [await evaluate(api, case) for case in CASES]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--prefix", choices=(V08_PREFIX, V09_PREFIX), default=V09_PREFIX)
    parser.add_argument("--checkout", type=Path, default=ROOT)
    args = parser.parse_args()
    checkout = args.checkout.resolve()
    sys.path.insert(0, str(checkout / "platform/future_model/src"))
    os.environ["PSYCHOHISTORY_LOCAL_AI"] = "0"
    rows = asyncio.run(run(args.prefix, checkout))
    print(json.dumps({
        "api": args.prefix, "sample_type": "PUBLIC_AUTHOR_DEVELOPMENT_ONLY",
        "reference": "Direct integer comparisons on explicit amounts, plus source scope checks",
        "outcome_counts": dict(sorted(Counter(x for row in rows for x in row["outcomes"].values()).items())),
        "preconfirmation_publications": sum(row["published_before_confirmation"] for row in rows),
        "cases": rows,
    }, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
