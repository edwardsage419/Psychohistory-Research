"""Compare stepwise and delayed phase rebinding after two budget corrections."""
import json
from tempfile import TemporaryDirectory

from diagnose_cr04_phase_stress import call, create_conversation_root, phase, prepare, statuses

FACTS = "方案乙费用为六百元。方案甲每周到岗1天。方案乙每周到岗4天。我每周最多到岗2天。"


def correct(hub, view, prior, amount):
    view = call(hub, "turn", view, text=f"预算上限改为{amount}元。")
    [claim] = [item for item in view["claims"] if item["kind"] == "revision" and item["status"] == "PROVISIONAL"]
    checked = call(hub, "confirm", view, accept_context=True,
                   corrections=[{"claim_id": claim["id"], "supersedes": prior}])
    return checked, claim["id"]


def rebind(hub, view, scope, budget):
    return call(hub, "rebind_scope_narrowing", view, scope_claim_id=scope,
                replacement_claim_id=budget, confirmed=True)


def active_scope(view):
    [active] = [item for item in view["claims"] if item["kind"] == "scope_narrowing"
                and item["status"] == "USER_CONFIRMED"]
    return active["id"]


def replay(hub, stepwise):
    view, original, scope = prepare(hub, FACTS)
    view, intermediate = correct(hub, view, original, 350)
    if stepwise:
        view = rebind(hub, view, scope, intermediate)
        scope = active_scope(view)
        view = phase(hub, view, scope, "正式交付")
        assert statuses(view) == ["REJECT", "REJECT"]
    view, latest = correct(hub, view, intermediate, 450)
    assert view["analysis"] is None
    try:
        rebind(hub, view, scope, intermediate)
    except ValueError:
        pass
    else:
        raise AssertionError("Retired budget accepted")
    if not stepwise:
        try:
            rebind(hub, view, scope, latest)
        except ValueError as error:
            return {"status": "BLOCKED", "reason": str(error), "retired_budget_rejected": True}
        raise AssertionError("Current method unexpectedly supports a skipped replacement")
    view = rebind(hub, view, scope, latest)
    final_scope = active_scope(view)
    included = phase(hub, view, final_scope, "正式交付")
    trial = phase(hub, included, final_scope, "试验阶段")
    assert statuses(included) == statuses(trial) == ["ACCEPT", "REJECT"]
    assert {item["id"] for item in trial["state"]["constraints"]} == {"talk-onsite_max"}
    withdrawn = call(hub, "withdraw_evidence", trial, claim_ids=[final_scope], confirmed=True)
    assert withdrawn["analysis"] is None
    return {"included": statuses(included), "excluded": statuses(trial),
            "unrelated_constraint_preserved": True, "withdrawal_blocks_analysis": True,
            "retired_budget_rejected": True}


if __name__ == "__main__":
    with TemporaryDirectory() as root:
        hub = create_conversation_root(root)
        print(json.dumps({"stepwise": replay(hub, True), "delayed": replay(hub, False)},
                         ensure_ascii=False, indent=2))
