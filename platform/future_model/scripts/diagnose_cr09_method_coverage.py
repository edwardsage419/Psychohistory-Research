"""Exercise method coverage at the release schedule and policy entry points."""
import json
from contextlib import ExitStack
from datetime import timedelta
from tempfile import TemporaryDirectory

from diagnose_cr08_tracking_rollover import DAY_ONE, fixed_clock, update
from psychohistory.decision_conversation_api import create_conversation_root, invoke
from test_v09_conditional_policy import resources, sample


def binding(view):
    return {key: view[key] for key in ("session_id", "session_instance", "revision")}


def schedule_cases(root):
    hub = create_conversation_root(root)
    session = invoke(hub, "start", {"question": "安排培训"}, release=True)
    incomplete = invoke(hub, "update_resources", {
        **binding(session), "confirmed": True, "resources": {
            "as_of": DAY_ONE.date().isoformat(), "reserve": "20",
        },
    }, release=True)
    task = "培训可在第一到第二天安排，耗时一天，花费20元"
    head = "接下来两天可以排程"
    goal = "必须完成培训"
    commitments = "没有其他未入账承诺支出"
    cases = {
        "complete_no_ledger": (head, task, goal, commitments),
        "missing_task": (head, goal, commitments),
        "missing_cost": (head, task.split("，花费")[0], goal, commitments),
        "cost_range": (head, task.replace("20元", "20到30元"), goal, commitments),
        "missing_commitments": (head, task, goal),
        "conditional_window": (head, "如果场地开放，" + task, goal, commitments),
        "complete": (head, task, goal, commitments),
    }
    rows = {}
    view = incomplete
    for name, parts in cases.items():
        expected = {"complete_no_ledger": "UNKNOWN", "complete": "FEASIBLE"}.get(name)
        if name == "missing_task":
            view = update(hub, view, DAY_ONE.date(), [])
        request = {**binding(view), "text": "。".join(parts) + "。"}
        try:
            draft = invoke(hub, "ledger_schedule_language", request, release=True)["analysis"]
        except ValueError as error:
            assert expected is None
            rows[name] = {"status": "REJECTED", "detail": str(error)}
            continue
        assert expected is not None, name
        assert draft["status"] == "NEEDS_CONFIRMATION" and not draft.get("witness")
        checked = {**request, "confirmed": True, "proposal_sha256": draft["proposal_sha256"]}
        result = invoke(hub, "ledger_schedule_language", checked, release=True)["analysis"]
        witnessed = result.get("witness") is not None
        assert result["status"] == expected and witnessed == (expected == "FEASIBLE")
        rows[name] = {"status": result["status"], "reason": result["reason"], "witness": witnessed}
    return rows


def policy_cases(root):
    hub = create_conversation_root(root)
    session = invoke(hub, "start", {"question": "核对培训费用"}, release=True)
    view = invoke(hub, "update_resources", {
        **binding(session), "confirmed": True, "resources": resources().model_dump(mode="json"),
    }, release=True)
    today = DAY_ONE.date()
    base = sample(first_date=today.isoformat(), second_date=(today + timedelta(days=1)).isoformat())
    rows = {}
    for name, request, expected, optimistic in (
        ("missing_policy_fee", {**base, "fees": [{"id": "fa", "amount": 1}, {"id": "fb"}]}, "UNKNOWN", 1),
        ("incomplete_policy_domain", {**base, "exhaustive": False}, "UNKNOWN_COVERAGE", 0),
        ("unaffordable_policy", {**base, "fees": [{"id": "fa", "amount": 2}, {"id": "fb", "amount": 2}]},
         "NO_GUARANTEED_POLICY", 0),
    ):
        response = invoke(hub, "conditional_policy", {**binding(view), "request": request}, release=True)
        result = response["analysis"]
        assert result["authority"] == "NONE" and result["status"] == expected and not result["frontier"]
        assert len(result.get("optimistic_bounds", [])) == optimistic
        rows[name] = {"status": result["status"], "frontier_points": len(result["frontier"]),
                      "optimistic_points": optimistic, "missing_fees": len(result["missing_fees"]) if "missing_fees" in result else None}
    return rows


def main():
    with TemporaryDirectory() as schedules, TemporaryDirectory() as policies, ExitStack() as stack:
        fixed_clock(stack, DAY_ONE)
        rows = {**schedule_cases(schedules), **policy_cases(policies)}
    print(json.dumps(rows, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
