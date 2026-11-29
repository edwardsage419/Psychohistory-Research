"""Compare read-only gates for later-turn attribution of pending budget edits."""
import json
from dataclasses import dataclass
from pathlib import Path
from tempfile import TemporaryDirectory

from diagnose_cr04_alternative_budget_edits import Case, prepare
from diagnose_cr04_revisions import DIGEST, ROOT, call, create_conversation_root
from psychohistory.decision_continuity import _POSTPOSED_BUDGET_REPORT, _SELF_SPEAKERS


CORRECTION = "预算上限改为450元。"
WITHDRAWAL = "取消预算上限。"
DOUBLE_EDIT = "预算上限改为450元。预算上限改为480元。"
DIRECT = "这是小林说的。"
NAMED = "这条预算更正是小林转述的。"
SUGGESTION = "这只是小林的建议。"
SOURCE = "这个改动来自小林的转述。"
INDEPENDENT = "小林说要签合同。"


@dataclass(frozen=True)
class Probe:
    name: str
    annotation: str
    withhold: bool = False
    edit: str = CORRECTION
    intervening: str = ""
    commit_first: bool = False
    dismiss_first: bool = False


CASES = (
    Probe("correction_direct", DIRECT, True),
    Probe("correction_named", NAMED, True),
    Probe("correction_suggestion", SUGGESTION, True),
    Probe("correction_source", SOURCE, True),
    Probe("correction_independent", INDEPENDENT),
    Probe("correction_self", "这是我说的。"),
    Probe("correction_literal", "“这是小林说的。”是例句。"),
    Probe("correction_delayed", DIRECT, intervening="合同要签字。"),
    Probe("correction_outside_vocabulary", "这是小林记录的。"),
    Probe("correction_already_confirmed", DIRECT, commit_first=True),
    Probe("correction_already_dismissed", DIRECT, dismiss_first=True),
    Probe("correction_competing_edits", DIRECT, edit=DOUBLE_EDIT),
    Probe("withdrawal_direct", DIRECT, True, edit=WITHDRAWAL),
    Probe("withdrawal_suggestion", SUGGESTION, True, edit=WITHDRAWAL),
    Probe("withdrawal_source", SOURCE, True, edit=WITHDRAWAL),
    Probe("withdrawal_independent", INDEPENDENT, edit=WITHDRAWAL),
    Probe("withdrawal_self", "这是我说的。", edit=WITHDRAWAL),
    Probe("withdrawal_literal", "“这是小林说的。”是例句。", edit=WITHDRAWAL),
    Probe("withdrawal_delayed", DIRECT, edit=WITHDRAWAL, intervening="合同要签字。"),
    Probe("withdrawal_already_confirmed", DIRECT, edit=WITHDRAWAL, commit_first=True),
)


def claims(view):
    return {item["id"]: item for item in view["claims"] if item["field"] == "cost_max"}


def last_turn(view):
    return view["semantic"]["turns"][-1]


def measure(view):
    return {
        "revision": view["revision"],
        "raw_revision": last_turn(view)["raw_turn"]["revision"],
        "focus": (view["summary"]["focus"] or "").partition(":")[0] or None,
        "claims": [
            {"value": item["value"], "status": item["status"],
             "source_revision": item["source_revision"], "confirmed": bool(item["confirmed_at"])}
            for item in claims(view).values()
        ],
        "edits": [
            {"source": edit["target"]["source"], "requires": edit.get("requires"), "status": edit["status"]}
            for edit in last_turn(view)["edits"]
        ],
    }


def resolve_target(view, original_id):
    """Resolve only one immediately preceding edit against its own source revision."""
    turn = last_turn(view)
    eligible = [
        edit for edit in turn["edits"] if edit.get("prior_claim_ids") == [original_id]
        and edit.get("requires") in {"confirm_correction", "withdraw_evidence"}
    ]
    if len(eligible) != 1 or turn["raw_turn"]["revision"] != view["revision"]:
        return None
    [edit] = eligible
    operation = edit["requires"]
    if operation == "withdraw_evidence":
        if view["summary"]["focus"] == f"confirm_withdrawal:{original_id}":
            return {"operation": operation, "source_revision": view["revision"]}
        return None
    candidates = [
        item for item in claims(view).values() if item["status"] == "PROVISIONAL"
        and item["source_revision"] == view["revision"] and item["source"] == edit["target"]["source"]
        and item["prior_ids"] == [original_id]
    ]
    return {"operation": operation, "source_revision": view["revision"]} if len(candidates) == 1 else None


def apply_explicit(hub, state, original, draft, *, withdrawal, confirmed=True):
    try:
        if withdrawal:
            result = call(hub, "withdraw_evidence", state, claim_ids=[original], confirmed=confirmed)
        else:
            result = call(hub, "confirm", state, accept_context=True,
                          corrections=[{"claim_id": draft, "supersedes": original}])
    except (ValueError, PermissionError) as exc:
        return state, {"error": type(exc).__name__, "message": str(exc)}
    return result, {"claims": measure(result)["claims"]}


def replay(hub, probe):
    base = prepare(hub, Case(probe.name, probe.edit))
    [original] = claims(base)
    proposed = call(hub, "turn", base, text=probe.edit)
    drafts = [key for key, item in claims(proposed).items()
              if key != original and item["status"] == "PROVISIONAL"]
    assert len(drafts) <= 1, probe.name
    draft = next(iter(drafts), None)
    withdrawal = probe.edit == WITHDRAWAL
    before = proposed
    if probe.commit_first and withdrawal:
        before = call(hub, "turn", before, text="对。")
        assert claims(before)[original]["status"] == "WITHDRAWN", probe.name
    elif probe.commit_first:
        before, committed = apply_explicit(hub, before, original, draft, withdrawal=withdrawal)
        assert "claims" in committed, (probe.name, committed)
    elif probe.dismiss_first:
        before = call(hub, "confirm", before, dismiss_claim_ids=[draft])
        assert claims(before)[draft]["status"] == "DISMISSED", probe.name
    if probe.intervening:
        before = call(hub, "turn", before, text=probe.intervening)

    match = _POSTPOSED_BUDGET_REPORT.fullmatch(probe.annotation.rstrip("。！!").strip())
    actor = next((value for value in match.groupdict().values() if value), None) if match else None
    exact = actor is not None and actor not in _SELF_SPEAKERS
    target = resolve_target(before, original)
    result = {
        "name": probe.name,
        "annotation": probe.annotation,
        "withhold": probe.withhold,
        "candidate_gates": {
            "third_party_mention": "小林" in probe.annotation,
            "exact_report": exact,
            "exact_report_and_source_revision": exact and target is not None,
        },
        "selected_edit": target if exact else None,
        "proposed": measure(proposed),
        "before": measure(before),
    }
    after = call(hub, "turn", before, text=probe.annotation)
    result["after"] = measure(after)
    if draft or withdrawal:
        _, result["stale_explicit"] = apply_explicit(hub, before, original, draft, withdrawal=withdrawal)
        assert result["stale_explicit"].get("error") == "ValueError", probe.name

    ack = call(hub, "turn", after, text="对。")
    result["short_ack"] = measure(ack)
    if withdrawal:
        _, result["withdraw_without_consent"] = apply_explicit(
            hub, ack, original, draft, withdrawal=True, confirmed=False,
        )
        assert result["withdraw_without_consent"].get("error") == "PermissionError", probe.name
    if draft or withdrawal:
        ack, result["current_explicit"] = apply_explicit(hub, ack, original, draft, withdrawal=withdrawal)
    call(hub, "end", ack)
    return result


def main():
    with TemporaryDirectory() as directory:
        hub = create_conversation_root(Path(directory), candidate_model=ROOT / "models/v15_sequence_zh.json",
                                       candidate_sha256=DIGEST)
        rows = [replay(hub, probe) for probe in CASES]
    gates = {
        name: {
            "missed": [row["name"] for row in rows if row["withhold"] and not row["candidate_gates"][name]],
            "overmatched": [row["name"] for row in rows if not row["withhold"] and row["candidate_gates"][name]],
        }
        for name in rows[0]["candidate_gates"]
    }
    print(json.dumps({"model_sha256": DIGEST, "gates": gates, "cases": rows}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
