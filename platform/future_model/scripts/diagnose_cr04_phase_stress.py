"""Replay missing evidence, independent constraints, and phase source invalidation."""
from copy import deepcopy
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from diagnose_cr04_revisions import call, create_conversation_root
from psychohistory.decision_conversation_api import invoke

BASE = "我该选「方案甲」，还是「方案乙」？方案甲费用为四百元。"
BUDGET = "预算五百元以内。"
SCOPE = "预算这项底线只用于正式交付，试验阶段不适用。"


def prepare(hub, facts):
    view = call(hub, "start", question=BASE + facts + BUDGET)
    view = call(hub, "confirm", view, claim_ids=[item["id"] for item in view["claims"]],
                option_ids=[item["id"] for item in view["options"]], accept_context=True)
    [original] = [item for item in view["claims"] if item["field"] == "cost_max"]
    view = call(hub, "turn", view, text=SCOPE)
    [proposal] = view["semantic"]["turns"][-1]["scope_narrowing_candidates"]
    view = call(hub, "confirm_scope_narrowing", view, candidate_id=proposal["id"],
                prior_claim_id=original["id"], confirmed=True)
    view = call(hub, "confirm", view, accept_context=True)
    assert view["analysis"] is None
    return view, original["id"], view["claims"][-1]["id"]


def phase(hub, view, scope, value):
    return call(hub, "confirm_scope_phase", view, scope_claim_id=scope, phase=value, confirmed=True)


def statuses(view):
    return [item["status"] for item in view["analysis"]["feasibility"]]


def run(root):
    hub = create_conversation_root(root)
    missing, _, missing_scope = prepare(hub, "")
    included = phase(hub, missing, missing_scope, "正式交付")
    assert statuses(included) == ["ACCEPT", "UNRESOLVED"]
    excluded = phase(hub, included, missing_scope, "试验阶段")
    assert statuses(excluded) == ["ACCEPT", "ACCEPT"]

    separate, original, scope = prepare(
        hub, "方案乙费用为六百元。方案甲每周到岗1天。方案乙每周到岗4天。我每周最多到岗2天。"
    )
    active = phase(hub, separate, scope, "正式交付")
    trial = phase(hub, active, scope, "试验阶段")
    assert statuses(active) == statuses(trial) == ["ACCEPT", "REJECT"]
    assert {item["id"] for item in trial["state"]["constraints"]} == {"talk-onsite_max"}

    advanced = deepcopy(excluded["state"])
    advanced["constraints"].append({"id": "service", "label": "独立服务时间上限", "unit": "minute",
                                    "threshold": "10", "operator": "<=", "source": "虚构用户确认上限"})
    for option, lo, hi in zip(advanced["options"], ("8", "9"), ("10", "11"), strict=True):
        option["measurements"]["service"] = {"lower": lo, "upper": hi, "unit": "minute",
                                             "kind": "fact", "source": "虚构核对区间"}
    request = {key: excluded[key] for key in ("session_id", "session_instance", "revision")}
    crossed = invoke(hub, "analyze", {**request, "state": advanced, "confirmed": True}, release=True)
    assert statuses(crossed) == ["ACCEPT", "UNRESOLVED"]

    changed = call(hub, "turn", trial, text="预算上限改为350元。")
    [replacement] = [item for item in changed["claims"] if item["kind"] == "revision"]
    changed = call(hub, "confirm", changed, accept_context=True,
                   corrections=[{"claim_id": replacement["id"], "supersedes": original}])
    assert next(item for item in changed["claims"] if item["id"] == original)["status"] == "SUPERSEDED"
    stale_binding = phase(hub, changed, scope, "试验阶段")
    assert stale_binding["analysis"] is None
    assert any("正式交付" in item["source"] for item in stale_binding["semantic"]["blocking_obligations"])
    for claim_id, confirmed, expected in ((replacement["id"], False, PermissionError),
                                          (original, True, ValueError)):
        try:
            call(hub, "rebind_scope_narrowing", stale_binding, scope_claim_id=scope,
                 replacement_claim_id=claim_id, confirmed=confirmed)
        except expected:
            pass
        else:
            raise AssertionError("Rebinding accepted an unconfirmed request or a retired threshold")
    rebound = call(hub, "rebind_scope_narrowing", stale_binding, scope_claim_id=scope,
                   replacement_claim_id=replacement["id"], confirmed=True)
    [new_scope] = [item for item in rebound["claims"] if item["kind"] == "scope_narrowing"
                   and item["status"] == "USER_CONFIRMED"]
    assert new_scope["supersedes"] == scope
    assert new_scope["metadata"]["scope_narrowing"]["prior_claim_id"] == replacement["id"]
    assert rebound["analysis"] is None
    new_included = phase(hub, rebound, new_scope["id"], "正式交付")
    assert statuses(new_included) == ["REJECT", "REJECT"]
    new_excluded = phase(hub, new_included, new_scope["id"], "试验阶段")
    assert statuses(new_excluded) == ["ACCEPT", "REJECT"]
    epoch = hub.records.grant()["epoch"]
    saved = call(hub, "save", new_excluded, epoch=epoch, save_confirmed=True)
    [snapshot] = hub.records.get(epoch, saved["decision_id"])["snapshots"]
    persisted = snapshot["analysis"]["conversation"]
    assert persisted["scope_phase"]["scope_claim_id"] == new_scope["id"]
    assert {replacement["id"], new_scope["id"]} <= {item["id"] for item in persisted["confirmed_sources"]}
    old_scope = next(item for item in persisted["evidence_history"] if item["id"] == scope)
    assert old_scope["status"] == "SUPERSEDED"
    revoked = call(hub, "withdraw_evidence", new_excluded, claim_ids=[new_scope["id"]], confirmed=True)
    assert revoked["analysis"] is None
    return {"rebound_included": statuses(new_included), "rebound_excluded": statuses(new_excluded),
            "rebound_withdrawn": "BLOCKED", "missing_budget_included": statuses(included), "missing_budget_excluded": statuses(excluded),
            "independent_attendance": statuses(trial), "independent_crossing_interval": statuses(crossed),
            "superseded_budget_scope": "BLOCKED"}


if __name__ == "__main__":
    with TemporaryDirectory() as directory:
        print(json.dumps(run(Path(directory)), indent=2))
