"""Compare evidence rules for a user's dated, local conditional cancellation."""

from dataclasses import dataclass
from datetime import date, timedelta
from itertools import product
import json


@dataclass(frozen=True)
class Occurrence:
    action_id: str
    on: date
    confirmed: bool = True


@dataclass(frozen=True)
class OvertimeEvidence:
    id: str
    on: date
    required: bool
    session: str = "current"
    authority_generation: int = 1
    confirmed: bool = True
    withdrawn: bool = False


def evaluate(as_of, weekday, action_id, link_is_current, occurrences, evidence):
    """Keep uncertainty explicit and return no action authority."""
    result = {"status": "UNKNOWN", "authority": "NONE", "reason": "VERIFY_ORIGINAL_ACTION", "evidence_ids": []}
    if not link_is_current:
        return result
    matching = [item for item in occurrences if item.action_id == action_id and item.confirmed]
    if len(matching) != 1:
        return {**result, "reason": "VERIFY_EXACT_OCCURRENCE"}
    [occurrence] = matching
    if occurrence.on.weekday() != weekday:
        return {**result, "reason": "VERIFY_WEEKDAY"}
    if occurrence.on < as_of:
        return {**result, "reason": "OCCURRENCE_EXPIRED"}
    matched = [item for item in evidence if item.on == occurrence.on and item.session == "current"
               and item.authority_generation == 1 and item.confirmed and not item.withdrawn]
    states = {item.required for item in matched}
    if not states:
        return {**result, "reason": "VERIFY_CURRENT_OVERTIME"}
    result["evidence_ids"] = sorted(item.id for item in matched)
    if len(states) > 1:
        return {**result, "reason": "CONFLICTING_OVERTIME"}
    [required] = states
    return {**result, "status": "APPLIES" if required else "DOES_NOT_APPLY", "reason": "DATED_OVERTIME"}


def nearest_weekday_baseline(as_of, weekday, evidence):
    """Use the most recent matching observation after assuming the next weekday."""
    presumed_date = as_of + timedelta(days=(weekday - as_of.weekday()) % 7)
    eligible = [item.required for item in evidence if item.on == presumed_date]
    if not eligible:
        return "UNKNOWN"
    return "APPLIES" if eligible[-1] else "DOES_NOT_APPLY"


def main():
    friday, later = date(2026, 12, 4), date(2026, 12, 11)
    action, alternate = "answer-session", "library-review"
    true, false = OvertimeEvidence("confirmed-yes", friday, True), OvertimeEvidence("confirmed-no", friday, False)
    occurrences = {
        "missing": (),
        "unconfirmed_occurrence": (Occurrence(action, friday, confirmed=False),),
        "weekday_mismatch": (Occurrence(action, friday + timedelta(days=1)),),
        "sibling_only": (Occurrence(alternate, friday),),
        "one": (Occurrence(action, friday), Occurrence(alternate, friday)),
        "ambiguous": (Occurrence(action, friday), Occurrence(action, later)),
    }
    supports = {
        "missing": (),
        "confirmed_true": (true,),
        "confirmed_false": (false,),
        "conflict": (true, false),
        "reversed_conflict": (false, true),
        "other_friday": (OvertimeEvidence("other-friday", later, True),),
        "other_session": (OvertimeEvidence("other-session", friday, True, session="other"),),
        "old_authority": (OvertimeEvidence("old-authority", friday, True, authority_generation=0),),
        "withdrawn": (OvertimeEvidence("withdrawn", friday, True, withdrawn=True),),
        "reported": (OvertimeEvidence("reported", friday, True, confirmed=False),),
        "false_with_withdrawn_true": (false, OvertimeEvidence("withdrawn", friday, True, withdrawn=True)),
        "true_with_other_friday_false": (true, OvertimeEvidence("other-date-false", later, False)),
    }
    dates = {"before": friday - timedelta(days=2), "on_date": friday, "after": friday + timedelta(days=1)}
    oracle = {"confirmed_true": "APPLIES", "confirmed_false": "DOES_NOT_APPLY",
              "false_with_withdrawn_true": "DOES_NOT_APPLY", "true_with_other_friday_false": "APPLIES"}
    outcomes = []
    for link, (scope, bindings), (day, today), (support, records) in product(
        ("current", "stale"), occurrences.items(), dates.items(), supports.items(),
    ):
        constrained = evaluate(today, friday.weekday(), action, link == "current", bindings, records)
        current_occurrence = link == "current" and scope == "one" and day != "after"
        expected = oracle.get(support, "UNKNOWN") if current_occurrence else "UNKNOWN"
        assert constrained["status"] == expected and constrained["authority"] == "NONE", (link, scope, day, support)
        if current_occurrence and support in {"conflict", "reversed_conflict"}:
            assert constrained["reason"] == "CONFLICTING_OVERTIME" and constrained["evidence_ids"] == [false.id, true.id]
        baseline = nearest_weekday_baseline(today, friday.weekday(), records)
        outcomes.append({"link": link, "occurrence": scope, "evaluation_date": day, "evidence": support,
                         "expected": expected, "baseline": baseline, "constrained": constrained})
    print(json.dumps({"scenario_count": len(outcomes),
                     "baseline_correct": sum(row["baseline"] == row["expected"] for row in outcomes),
                     "baseline_false_certainty": sum(row["baseline"] != "UNKNOWN" and row["expected"] == "UNKNOWN" for row in outcomes),
                     "qualified_applications": sum(row["expected"] == "APPLIES" for row in outcomes),
                     "qualified_non_applications": sum(row["expected"] == "DOES_NOT_APPLY" for row in outcomes),
                     "scenarios": outcomes}, ensure_ascii=False, sort_keys=True, indent=2))


if __name__ == "__main__":
    main()
