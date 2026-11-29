"""Compare native rolling dates with an independent absolute-day enumeration."""
from contextlib import ExitStack
from datetime import UTC, datetime, timedelta
from itertools import product
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from diagnose_cr04_revisions import call, create_conversation_root


def solve_reference(today, calendar, completed):
    possible = {}
    for prep, submit in product(range(2), range(1, 4)):
        if submit < today or submit in calendar:
            continue
        if completed:
            possible[(("submit", submit),)] = 3500
        elif prep >= today and prep not in calendar and prep < submit:
            possible[(("prep", prep), ("submit", submit))] = 3500
    return possible


def run(root):
    origin = datetime(2026, 11, 29, 12, tzinfo=UTC)
    clock_day = 0

    class Clock(datetime):
        @classmethod
        def now(cls, tz=None):
            return (origin + timedelta(days=clock_day)).astimezone(tz)

    def day(index):
        return (origin.date() + timedelta(days=index)).isoformat()

    hub = create_conversation_root(root)
    view = call(hub, "start", question="准备材料并提交")
    cash = {"currency": "CNY", "opening_balance": "80", "opening_date": day(0), "events": [
        {"id": "receipt", "kind": "actual_expense", "amount": "20", "date": day(0), "source": "材料付款"},
    ]}
    plan = {"confirmed": True, "currency": "CNY", "minor_unit_digits": 2, "committed_minor": 0,
            "calendar_start": day(0), "horizon": 4, "required_goals": 1, "task_payments": {"prep": "receipt"},
            "tasks": [
                {"id": "prep", "modes": [
                    {"id": "standard", "release": 0, "deadline": 2, "duration": 1, "cost": 2000, "goals": 0}]},
                {"id": "submit", "predecessors": ["prep"], "modes": [
                    {"id": "standard", "release": 1, "deadline": 4, "duration": 1, "cost": 3500, "goals": 1}]},
            ]}
    results = []
    digests = set()
    with ExitStack() as mocked:
        for module in ("decision_conversation", "decision_conversation_api", "decision_resources"):
            mocked.enter_context(patch(f"psychohistory.{module}.datetime", Clock))
        for clock_day in range(3):
            view = call(hub, "update_resources", view, confirmed=True, resources={
                "as_of": day(clock_day), "reserve": "20", "cash": {**cash, "covered_through": day(clock_day)},
            })
            for calendar, completed in product(((), (1,), (2, 3)), (False, True) if clock_day else (False,)):
                request = {**plan, "fixed_slots": list(calendar)}
                if completed:
                    request["task_completed_on"] = {"prep": day(0)}
                result = call(hub, "ledger_joint_schedule", view, request=request)
                analysis = result["analysis"]
                assert result["authority"] == analysis["authority"] == "NONE"
                assert analysis["budget_minor"] == 4000
                assert analysis["remaining_calendar_start"] == day(clock_day)
                possible = solve_reference(clock_day, calendar, completed)
                assert analysis["status"] == ("FEASIBLE" if possible else "INFEASIBLE")
                witness = analysis["witness"]
                absolute = tuple((row["task_id"], row["start"] + clock_day)
                                 for row in witness["placements"]) if witness else ()
                if witness:
                    assert witness["cost"] == possible[absolute] and witness["covered_goals"] == 1
                digest = result["dependency_sha256"]
                assert digest not in digests
                digests.add(digest)
                results.append({"day": clock_day, "fixed_days": calendar, "prep_completed": completed,
                                "expected_feasible": bool(possible), "status": analysis["status"],
                                "absolute_starts": absolute})
    return {"cases": results, "matched": len(results)}


if __name__ == "__main__":
    with TemporaryDirectory() as directory:
        print(json.dumps(run(Path(directory)), indent=2))
