"""Exercise budget scope conflicts and disconnected replacement through release."""
import json
from tempfile import TemporaryDirectory

from diagnose_cr04_budget_chain import FACTS, active_scope, correct, rebind
from diagnose_cr04_phase_stress import call, create_conversation_root, phase, prepare, statuses


def reject(operation, expected):
    try:
        operation()
    except ValueError as error:
        assert expected in str(error), str(error)
    else:
        raise AssertionError("An ambiguous or disconnected request was accepted")


def competitor(hub, view):
    view = call(hub, "turn", view, text="另外，预算不能超过四百八十元。")
    [claim] = [item for item in view["claims"] if item["field"] == "cost_max" and item["status"] == "PROVISIONAL"]
    view = call(hub, "confirm", view, claim_ids=[claim["id"]], accept_context=True)
    return view, claim["id"]


def combined(hub):
    view, original, scope = prepare(hub, FACTS)
    alternate = "预算这项底线只用于正式上线，内部试运行不适用。"
    view = call(hub, "turn", view, text=alternate)
    [candidate] = view["semantic"]["turns"][-1]["scope_narrowing_candidates"]
    reject(lambda: call(hub, "confirm_scope_narrowing", view, candidate_id=candidate["id"],
                        prior_claim_id=original, confirmed=True), "已有确认的阶段更正")
    view, replacement = correct(hub, view, original, 350)
    view, other = competitor(hub, view)
    view = call(hub, "withdraw_evidence", view, claim_ids=[other], confirmed=True)
    view = rebind(hub, view, scope, replacement)
    current = active_scope(view)
    view = phase(hub, view, current, "正式交付")
    assert view["analysis"] is None
    [blocker] = view["semantic"]["blocking_obligations"]
    assert blocker["source"] in alternate, blocker
    assert all(item["id"] not in {candidate["id"], blocker["id"]} for item in view["claims"])
    for claim_id in {candidate["id"], blocker["id"]}:
        reject(lambda: call(hub, "confirm", view, dismiss_claim_ids=[claim_id]), "string_pattern_mismatch")
        reject(lambda: call(hub, "withdraw_evidence", view, claim_ids=[claim_id], confirmed=True), "string_pattern_mismatch")
    assert active_scope(view) == current
    return {"blocker": blocker["reason"], "source": blocker["source"],
            "candidate_is_ledger_claim": False, "claim_dismissal": "REJECTED", "claim_withdrawal": "REJECTED"}


def run(hub):
    view, original, scope = prepare(hub, FACTS)
    view = call(hub, "turn", view, text="预算这项底线只用于正式上线，内部试运行不适用。")
    [candidate] = view["semantic"]["turns"][-1]["scope_narrowing_candidates"]
    reject(lambda: call(hub, "confirm_scope_narrowing", view, candidate_id=candidate["id"],
                        prior_claim_id=original, confirmed=True), "已有确认的阶段更正")
    assert active_scope(view) == scope

    view, original, scope = prepare(hub, FACTS)
    view, replacement = correct(hub, view, original, 350)
    view, other = competitor(hub, view)
    reject(lambda: rebind(hub, view, scope, replacement), "请选择仍有效")
    view = call(hub, "withdraw_evidence", view, claim_ids=[other], confirmed=True)
    view = rebind(hub, view, scope, replacement)
    recovered = statuses(phase(hub, view, active_scope(view), "正式交付"))
    assert recovered == ["REJECT", "REJECT"]

    view, original, scope = prepare(hub, FACTS)
    view = call(hub, "withdraw_evidence", view, claim_ids=[original], confirmed=True)
    view, other = competitor(hub, view)
    view, replacement = correct(hub, view, other, 450)
    reject(lambda: rebind(hub, view, scope, replacement), "沿已确认的替代链")
    blocked = phase(hub, view, scope, "正式交付")
    assert blocked["analysis"] is None and active_scope(blocked) == scope
    return {"second_phase_scope": "REJECTED", "competing_budget": "REJECTED",
            "after_competitor_withdrawal": recovered, "disconnected_chain": "REJECTED",
            "old_phase_after_disconnected_rebind": "BLOCKED", "combined": combined(hub)}


if __name__ == "__main__":
    with TemporaryDirectory() as root:
        print(json.dumps(run(create_conversation_root(root)), indent=2))
