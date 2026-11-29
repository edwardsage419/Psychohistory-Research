"""Replay budget edits with unresolved alternative evidence and confirmed bounds."""
from dataclasses import dataclass
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from diagnose_cr04_revisions import DIGEST, ROOT, call, create_conversation_root


BASE = "我该选「方案甲」，还是「方案乙」？方案甲费用为四百元。方案乙费用为五百五十元。"
ALTERNATIVE = "小林说预算500元以内，或者提供接送"
CONFIRMED = "我要求预算600元以内"


@dataclass(frozen=True)
class Case:
    name: str
    text: str
    setup: str = f"{ALTERNATIVE}，但{CONFIRMED}。"
    confirmed_value: str | None = "600"


CASES = (
    Case("standalone_unqualified", "预算上限改为450元。", "预算600元以内。"),
    Case("standalone_wrong_old_value", "预算上限从500元改为450元。", "预算600元以内。"),
    Case("coexisting_unqualified", "预算上限改为450元。"),
    Case("demonstrative", "那条预算上限改为450元。"),
    Case("recent_budget", "刚才的预算改为450元。"),
    Case("alternative_old_value_prefix", "500元的预算上限改为450元。"),
    Case("alternative_old_value_from", "预算上限从500元改为450元。"),
    Case("active_old_value_prefix", "600元的预算上限改为450元。"),
    Case("active_old_value_from", "预算上限从600元改为450元。"),
    Case("absent_old_value", "预算上限从800元改为450元。"),
    Case("reported_role", "中介说预算上限改为450元。"),
    Case("reported_name", "小林说预算上限改为450元。"),
    Case("quoted_name", "小林说：‘预算上限改为450元。’"),
    Case("conditional_edit", "如果能退款，预算上限改为450元。"),
    Case("unqualified_withdrawal", "取消预算上限。"),
    Case("alternative_old_value_withdrawal", "取消500元的预算上限。"),
    Case("active_old_value_withdrawal", "取消600元的预算上限。"),
    Case("branch_correction_continuation", "那条500元预算改成450元，接送仍保留。"),
    Case("only_alternative", "预算上限从500元改为450元。", ALTERNATIVE + "。", None),
)
ROUTES = ("short_yes", "plain_confirmation", "explicit_prior_selection")


def snapshot(view, initial):
    claims = []
    for item in view["claims"]:
        if item["id"] in initial and item["field"] == "cost":
            continue
        binding = (item.get("metadata") or {}).get("revision_binding") or {}
        claims.append({
            "field": item["field"], "kind": item["kind"], "value": item["value"], "status": item["status"],
            "source": item["source"], "prior_values": [initial[key]["value"] for key in item["prior_ids"] if key in initial],
            "binding": initial.get(binding.get("prior_claim_id"), {}).get("value"),
            "supersedes": initial.get(item["supersedes"], {}).get("value"),
        })
    analysis = view["analysis"]
    return {"claims": claims, "analysis": (analysis or {}).get("status"),
            "feasibility": [item["status"] for item in (analysis or {}).get("feasibility", [])]}


def edits(view, initial):
    turns = view["semantic"]["turns"]
    frames = {frame["id"]: frame["source"] for turn in turns[:-1] for frame in turn["frames"]}
    return [{
        "operation": item["operation"], "status": item["status"], "target": item["target"]["source"],
        "prior_frames": [frames[key] for key in item.get("prior_ids", ()) if key in frames],
        "bound_claim_values": [initial[key]["value"] for key in item.get("prior_claim_ids", ()) if key in initial],
        "challenged_values": [initial[key]["value"] for key in item.get("challenged_claim_ids", ()) if key in initial],
        "requires": item.get("requires"),
    } for item in turns[-1]["edits"]]


def prepare(hub, case):
    view = call(hub, "start", question=BASE)
    view = call(hub, "turn", view, text=case.setup)
    view = call(hub, "confirm", view, claim_ids=[item["id"] for item in view["claims"]],
                option_ids=[item["id"] for item in view["options"]], accept_context=True)
    values = [item["value"] for item in view["claims"] if item["field"] == "cost_max" and
              item["status"] == "USER_CONFIRMED"]
    assert values == ([case.confirmed_value] if case.confirmed_value else []), case.name
    return view


def apply_route(hub, route, proposed, initial):
    if route == "short_yes":
        return call(hub, "turn", proposed, text="对。"), "ACKNOWLEDGED"
    pending = [item for item in proposed["claims"] if item["id"] not in initial and item["status"] == "PROVISIONAL"]
    if not pending:
        return proposed, "NO_PROPOSAL"
    if route == "plain_confirmation":
        checked = call(hub, "confirm", proposed, claim_ids=[item["id"] for item in pending], accept_context=True)
        return checked, "CONFIRMED"
    if len(pending) != 1:
        return proposed, "MULTIPLE_PROPOSALS"
    [draft] = pending
    displayed = [item for key, item in initial.items() if key in draft["prior_ids"] and item["field"] == "cost_max"]
    if len(displayed) != 1:
        return proposed, "NO_UNIQUE_DISPLAYED_PRIOR"
    [prior] = displayed
    return call(hub, "confirm", proposed, accept_context=True, corrections=[{
        "claim_id": draft["id"], "supersedes": prior["id"],
    }]), "CONFIRMED"


def replay(hub, case, route):
    before = prepare(hub, case)
    initial = {item["id"]: item for item in before["claims"]}
    proposed = call(hub, "turn", before, text=case.text)
    try:
        after, outcome = apply_route(hub, route, proposed, initial)
    except ValueError as exc:
        after, outcome = proposed, f"REJECTED: {exc}"
    result = {"before": snapshot(before, initial), "request": snapshot(proposed, initial),
              "edits": edits(proposed, initial), "outcome": outcome, "after": snapshot(after, initial),
              "obligations": [[item["source"], item["reason"], item["reference"], item["condition"]]
                              for item in proposed["semantic"]["turns"][-1]["obligations"]]}
    call(hub, "end", after)
    return result


def main():
    with TemporaryDirectory() as directory:
        hub = create_conversation_root(Path(directory), candidate_model=ROOT / "models/v15_sequence_zh.json",
                                       candidate_sha256=DIGEST)
        results = {case.name: {"question": case.text, "setup": case.setup,
                               "routes": {route: replay(hub, case, route) for route in ROUTES}}
                   for case in CASES}
    print(json.dumps(results, ensure_ascii=False, sort_keys=True, indent=2))


if __name__ == "__main__":
    main()
