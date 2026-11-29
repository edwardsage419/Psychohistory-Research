"""Replay competing read-only resolvers for explicit budget edit attribution."""
from dataclasses import dataclass
from decimal import Decimal
import json
from pathlib import Path
import re
from tempfile import TemporaryDirectory

from diagnose_cr04_alternative_budget_edits import Case, prepare
from diagnose_cr04_later_turn_budget_edits import apply_explicit, claims, last_turn, measure
from diagnose_cr04_revisions import DIGEST, ROOT, call, create_conversation_root
from psychohistory.decision_continuity import _SELF_SPEAKERS, later_budget_report


EDIT_450 = "预算上限改为450元。"
EDIT_480 = "预算上限改为480元。"
CONTRACT = "合同要签字。"
TRAVEL = "周末安排见面。"
MIXED = EDIT_450 + CONTRACT
WITHDRAW = "取消预算上限。"
BARE = "这是小林说的。"
NAMED = "这条预算更正是小林转述的。"
AMOUNT_450 = "450元那条预算更正是小林转述的。"
AMOUNT_480 = "480元那条预算更正是小林转述的。"
NAMED_WITHDRAW = "这条预算撤回是小林转述的。"
CORRECTION = "confirm_correction"
WITHDRAWAL = "withdraw_evidence"
AMOUNT = r"[1-9][0-9]{0,5}(?:\.[0-9]{1,2})?"
EXPLICIT_REPORT = re.compile(
    rf"(?:(?:这条|那条)(?:(?P<after>{AMOUNT})元的)?|(?P<before>{AMOUNT})元(?:这条|那条))"
    r"预算(?P<operation>更正|撤回)是\s*(?P<speaker>[\u4e00-\u9fff]{1,8}?)\s*(?:说|转述)的"
)


@dataclass(frozen=True)
class Probe:
    name: str
    steps: tuple[str, ...]
    report: str
    expected_step: int | None = None
    resolve_first: str | None = None


CASES = (
    Probe("adjacent_bare", (EDIT_450,), BARE, 0),
    Probe("mixed_bare", (MIXED,), BARE),
    Probe("mixed_named", (MIXED,), NAMED, 0),
    Probe("mixed_amount", (MIXED,), AMOUNT_450, 0),
    Probe("mixed_amount_inside", (CONTRACT + EDIT_450,), "那条450元的预算更正是小林说的。", 0),
    Probe("mixed_walk_obligation", (EDIT_450 + "步行时间要少于30分钟。",), NAMED, 0),
    Probe("mixed_budget_obligation", (EDIT_450 + "预算还没确定。",), NAMED, 0),
    Probe("historical_bound_named", ("预算上限原来是600元。改为450元。",), NAMED, 0),
    Probe("mixed_wrong_amount", (MIXED,), AMOUNT_480),
    Probe("mixed_foreign_amount", (MIXED,), "450美元那条预算更正是小林转述的。"),
    Probe("delayed_bare", (EDIT_450, CONTRACT), BARE),
    Probe("delayed_named", (EDIT_450, CONTRACT), NAMED, 0),
    Probe("delayed_amount", (EDIT_450, CONTRACT), AMOUNT_450, 0),
    Probe("one_turn_with_prior_other", (MIXED, CONTRACT), NAMED, 0),
    Probe("budget_interruption", (EDIT_450, "合同预算是多少？"), "那条预算更正是小林说的。"),
    Probe("beyond_window", (EDIT_450, CONTRACT, TRAVEL), NAMED),
    Probe("competing_same_turn", (EDIT_450 + EDIT_480,), AMOUNT_450),
    Probe("competing_earlier_unresolved", (EDIT_450 + EDIT_480, EDIT_450), AMOUNT_450),
    Probe("competing_named", (EDIT_450, EDIT_480), NAMED),
    Probe("competing_distinct_amount", (EDIT_450, EDIT_480), AMOUNT_480, 1),
    Probe("competing_obsolete_amount", (EDIT_450, EDIT_480), AMOUNT_450),
    Probe("competing_same_amount", (EDIT_450, EDIT_450), AMOUNT_450),
    Probe("independent_report", (MIXED,), "小林说450元的合同要签字。"),
    Probe("first_person", (MIXED,), "这条预算更正是我说的。"),
    Probe("quoted_example", (MIXED,), "“这条预算更正是小林转述的。”是例句。"),
    Probe("negated_report", (MIXED,), "这条预算更正是小林没说的。"),
    Probe("already_confirmed", (EDIT_450,), NAMED, resolve_first="confirm"),
    Probe("already_dismissed", (EDIT_450,), NAMED, resolve_first="dismiss"),
    Probe("withdrawal_mixed_named", (WITHDRAW + CONTRACT,), NAMED_WITHDRAW, 0),
    Probe("withdrawal_wrong_operation", (WITHDRAW + CONTRACT,), NAMED),
    Probe("withdrawal_delayed", (WITHDRAW, CONTRACT), NAMED_WITHDRAW),
    Probe("correction_wrong_operation", (MIXED,), NAMED_WITHDRAW),
)


@dataclass(frozen=True)
class Reference:
    operation: str | None
    amount: Decimal | None = None


@dataclass(frozen=True)
class Edit:
    step: int
    revision: int
    anchor: dict
    operation: str
    original_id: str
    draft_id: str | None = None
    amount: Decimal | None = None

    def is_actionable(self, view):
        if self.operation == WITHDRAWAL:
            return (view["revision"] == self.revision and
                    view["summary"]["focus"] == f"confirm_withdrawal:{self.original_id}")
        draft = claims(view).get(self.draft_id)
        return (draft is not None and draft["status"] == "PROVISIONAL"
                and draft["prior_ids"] == [self.original_id])

    def matches(self, reference):
        return ((reference.operation is None or self.operation == reference.operation) and
                (reference.amount is None or self.amount in {None, reference.amount}))

    def describe(self):
        return {"step": self.step, "revision": self.revision, "target": self.anchor,
                "operation": self.operation, "replacement": str(self.amount) if self.amount is not None else None}


def read_report(text, digest):
    match = EXPLICIT_REPORT.fullmatch(text.strip().rstrip("。！!").strip())
    if match:
        speaker = match["speaker"]
        if speaker in _SELF_SPEAKERS or speaker.endswith(("没", "没有", "不", "未")):
            return None
        operation = CORRECTION if match["operation"] == "更正" else WITHDRAWAL
        amount = match["before"] or match["after"]
        if amount is None or operation == CORRECTION:
            return Reference(operation, Decimal(amount) if amount else None)
        return None
    if later_budget_report(text, digest):
        return Reference(None)
    return None


def introduced_edits(step, view):
    turn = last_turn(view)
    revision = turn["raw_turn"]["revision"]
    assert revision == view["revision"]
    budget_claims = claims(view)
    for edit in turn["edits"]:
        operation = edit.get("requires")
        if edit["status"] == "CONFLICTING_EDITS":
            priors = [key for key in edit.get("prior_claim_ids", ()) if key in budget_claims]
            if len(priors) == 1:
                [original] = priors
                operation = WITHDRAWAL if edit["operation"] == "retract" else CORRECTION
                yield Edit(step, revision, edit["target"], operation, original)
            continue
        if operation not in {CORRECTION, WITHDRAWAL}:
            continue
        [original] = edit["prior_claim_ids"]
        if original not in budget_claims or not budget_claims[original]["confirmed_at"]:
            continue
        target = edit["target"]
        if operation == WITHDRAWAL:
            if view["summary"]["focus"] == f"confirm_withdrawal:{original}":
                yield Edit(step, revision, target, operation, original)
            continue
        drafts = [draft for draft in budget_claims.values()
                  if draft["source_revision"] == revision and draft["status"] == "PROVISIONAL"
                  and draft["prior_ids"] == [original] and draft["source"] == target["source"]]
        if len(drafts) == 1:
            [draft] = drafts
            yield Edit(step, revision, target, operation, original, draft["id"], Decimal(draft["value"]))


def resolve(reference, view, history, edits):
    if reference is None:
        return None, None
    latest = len(history) - 1
    eligible_sources = [edit for edit in edits if latest - edit.step <= 1 and edit.matches(reference)]
    actionable = [edit for edit in eligible_sources if edit.is_actionable(view)]
    recent = actionable[-1] if actionable else None
    if len(eligible_sources) != 1 or recent is None:
        return recent, None
    if reference.operation is None:
        source = history[latest]["text"].strip().rstrip("。！!").strip()
        exact = recent.step == latest and recent.revision == view["revision"] and source == recent.anchor["source"]
        return recent, recent if exact else None
    if any("预算" in entry["text"] or any(frame["concept"] == "cost" for frame in entry["frames"])
           for entry in history[recent.step + 1:]):
        return recent, None
    return recent, recent


def replay(hub, probe):
    view = prepare(hub, Case(probe.name, probe.steps[0]))
    [original] = claims(view)
    history, edits = [], []
    for step, text in enumerate(probe.steps):
        view = call(hub, "turn", view, text=text)
        history.append({"text": text, "frames": last_turn(view)["frames"]})
        for edit in introduced_edits(step, view):
            span = edit.anchor["span"]
            assert text[span["start"]:span["end"]] == edit.anchor["source"], probe.name
            edits.append(edit)
    if probe.resolve_first:
        [edit] = edits
        if probe.resolve_first == "confirm":
            view, receipt = apply_explicit(hub, view, original, edit.draft_id, withdrawal=False)
            assert "claims" in receipt, probe.name
        else:
            view = call(hub, "confirm", view, dismiss_claim_ids=[edit.draft_id])
            assert claims(view)[edit.draft_id]["status"] == "DISMISSED", probe.name
    active = [edit for edit in edits if edit.is_actionable(view)]
    after = call(hub, "turn", view, text=probe.report)
    turn = last_turn(after)
    recent, unique = resolve(read_report(probe.report, turn["raw_sha256"]), view, history, edits)
    installed = None
    if attribution := turn.get("budget_edit_attribution"):
        [installed] = [edit for edit in edits if edit.revision == attribution["target_revision"]
                       and edit.anchor == attribution["target"] and edit.original_id == attribution["evidence_id"]]
    expected = None
    if probe.expected_step is not None:
        matching = [edit for edit in active if edit.step == probe.expected_step]
        assert len(matching) == 1, probe.name
        expected = matching[0]
    row = {
        "name": probe.name, "turns": [*probe.steps, probe.report],
        "expected_source": expected.describe() if expected else None,
        "decisions": {name: edit.describe() if edit else None
                      for name, edit in (("installed", installed), ("recent_actionable", recent),
                                         ("unique_compatible_source", unique))},
        "source_edits": [edit.describe() for edit in edits], "before": measure(view), "after": measure(after),
        "blockers_after": [item["source"] for item in after["semantic"]["blocking_obligations"]],
    }
    follow_up = call(hub, "turn", after, text="对。")
    row["short_ack"] = measure(follow_up)
    if operable_sources := [edit for edit in edits if edit.draft_id or edit.operation == WITHDRAWAL]:
        selected = active[-1] if active else operable_sources[-1]
        row["explicit_test_source"] = selected.describe()
        withdrawal = selected.operation == WITHDRAWAL
        follow_up, row["current_explicit"] = apply_explicit(
            hub, follow_up, original, selected.draft_id, withdrawal=withdrawal, confirmed=not withdrawal,
        )
        if withdrawal:
            assert row["current_explicit"].get("error") == "PermissionError", probe.name
    call(hub, "end", follow_up)
    return row


def score(rows, policy):
    errors = {"missed": [], "false_links": [], "wrong_source": []}
    matches = 0
    for row in rows:
        expected = row["expected_source"]
        target = row["decisions"][policy]
        if target == expected:
            matches += 1
        else:
            error = "false_links" if expected is None else "missed" if target is None else "wrong_source"
            errors[error].append(row["name"])
    return {"matches": matches, **errors}


def main():
    with TemporaryDirectory() as directory:
        hub = create_conversation_root(Path(directory), candidate_model=ROOT / "models/v15_sequence_zh.json",
                                       candidate_sha256=DIGEST)
        rows = [replay(hub, probe) for probe in CASES]
    summary = {policy: score(rows, policy) for policy in rows[0]["decisions"]}
    print(json.dumps({"model_sha256": DIGEST, "score": summary, "cases": rows}, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
