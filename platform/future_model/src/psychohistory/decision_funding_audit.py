"""Replayable historical receipts for explicitly tracked funding schedules."""

from collections import Counter
from hashlib import sha256
import json
from typing import Literal
from unicodedata import normalize

from pydantic import Field, model_validator

from .contracts import canonical
from .decision_consequences import dated_consequence, dated_funding_groups, evaluate_dated_consequence, funding_ledger_evidence
from .decision_joint_schedule import MAX_TASKS
from .decision_language import interpret
from .decision_resources import CivilDate, ResourceState
from .decision_state import InputModel, Key, Original, Text


FUNDING_SCHEDULE_OPTION = "tracked-funding-schedule"
SHARED_FUNDING_AUDIT_VERSION = "1.1.0"
INDEPENDENT_FUNDING_AUDIT_VERSION = "1.2.0"


def funding_task_key(name):
    return normalize("NFKC", name).strip().casefold()


def funding_task_ids(selection):
    return {selection["task_id"], *(task["task_id"] for task in selection.get("additional_tasks", ()))}


def independent_funding_scopes(selections):
    count = len(selections)
    if (not 2 <= count <= MAX_TASKS or len({item.payment for item in selections}) != count
            or len({item.cash_event_id for item in selections}) != count):
        raise ValueError("请为每笔独立资金选择不同的付款和到账事件。")
    scopes = tuple(scope for selection in selections for scope in selection.task_scopes())
    names = set()
    for scope in scopes:
        current = {funding_task_key(name) for name in (scope.task_id, scope.task_label) if name is not None}
        if current & names:
            raise ValueError("请为每笔资金选用不同的待执行任务和任务名称。")
        names.update(current)
    return scopes


def funding_scope_matches(held_tasks, task_ids, scopes):
    lookup = {}
    for held_id, aliases in held_tasks.items():
        for name in {held_id, *aliases}:
            lookup.setdefault(funding_task_key(name), set()).add(held_id)
    labels = {scope.task_id: scope.task_label for scope in scopes if scope.task_label is not None}

    def matches(task_id):
        return {held_id for name in (task_id, labels.get(task_id)) if name is not None
                for held_id in lookup.get(funding_task_key(name), ())}

    # Apply the proposed identities on the first evaluation as well as on retries.
    proposed = [(scope, matches(scope.task_id) or {scope.task_id}) for scope in scopes]
    for scope, held in proposed:
        for name in (scope.task_id, scope.task_label):
            if name is not None:
                lookup.setdefault(funding_task_key(name), set()).update(held)
    return {task_id: matches(task_id) for task_id in task_ids}


def uncovered_funding_tasks(held_tasks, task_ids, scopes):
    covered = {scope.task_id for scope in scopes}
    matches = funding_scope_matches(held_tasks, task_ids, scopes)
    counts = Counter(held_id for held in matches.values() for held_id in held)
    return sorted({held_id for task_id, held in matches.items() for held_id in held
                   if task_id not in covered or len(held) > 1 or counts[held_id] > 1})


class FundingSourceTurn(InputModel):
    revision: int = Field(ge=1, le=1_000_000, strict=True)
    text: Original
    raw_sha256: str = Field(pattern=r"^[a-f0-9]{64}$")


class FundingTaskScope(InputModel):
    task_id: Key
    task_label: Text | None = Field(default=None, exclude_if=lambda value: value is None)


class ArchivedFundingSelection(FundingTaskScope):
    source_revision: int = Field(ge=1, le=1_000_000, strict=True)
    payment: Text
    cash_event_id: Key
    additional_tasks: tuple[FundingTaskScope, ...] = Field(default=(), max_length=MAX_TASKS - 1,
                                                        exclude_if=lambda value: not value)

    def task_scopes(self):
        return (self, *self.additional_tasks)

    @model_validator(mode="after")
    def validate_task_scopes(self):
        seen = set()
        for scope in self.task_scopes():
            names = {funding_task_key(name) for name in (scope.task_id, scope.task_label) if name is not None}
            if seen & names:
                raise ValueError("请为每项资金关联任务提供唯一标识及任务名。")
            seen.update(names)
        return self


class FundingScheduleAuditBase(InputModel):
    authority: Literal["NONE"]
    scope: Literal["SCHEDULE_ONLY", "DECISION_ATTACHMENT"]
    as_of: CivilDate
    source_turns: list[FundingSourceTurn] = Field(min_length=1, max_length=3)
    request: dict
    result: dict


class FundingScheduleAudit(FundingScheduleAuditBase):
    version: Literal["1.0.0", "1.1.0"]
    selection: ArchivedFundingSelection


class IndependentFundingScheduleAudit(FundingScheduleAuditBase):
    version: Literal["1.2.0"]
    selections: tuple[ArchivedFundingSelection, ...] = Field(min_length=2, max_length=MAX_TASKS)


def build_funding_schedule_audit(tracked, semantic_turns, messages):
    if tracked is None or not tracked.funding_dependencies:
        return None
    analysis = tracked.latest["analysis"]
    independent = len(tracked.funding_dependencies) > 1
    field = "funding_dependencies" if independent else "funding_dependency"
    proofs = analysis[field] if independent else [analysis[field]]
    if analysis["status"] == "UNKNOWN" or any(proof["status"] == "UNKNOWN" for proof in proofs):
        return None
    used = {item["revision"] for proof in proofs for item in proof["sources"].values()}
    source_turns = [{"revision": raw["revision"], "raw_sha256": raw["raw_sha256"], "text": text}
                    for semantic, text in zip(semantic_turns[-4:], messages[-4:], strict=True)
                    for raw in (semantic["raw_turn"],) if raw["revision"] in used]
    cleaned = [{**proof, "selection": {key: value for key, value in proof["selection"].items() if key != "candidate_id"}}
               for proof in proofs]
    result = {key: value for key, value in analysis.items() if key not in tracked.proposal or key == field}
    if independent:
        result[field] = cleaned
        version = INDEPENDENT_FUNDING_AUDIT_VERSION
        selections = {"selections": [proof["selection"] for proof in cleaned]}
    else:
        [proof] = cleaned
        result[field] = proof
        version = SHARED_FUNDING_AUDIT_VERSION if proof["selection"].get("additional_tasks") else "1.0.0"
        selections = {"selection": proof["selection"]}
    return json.loads(canonical({"version": version, "authority": "NONE", "scope": "DECISION_ATTACHMENT",
                                 "as_of": tracked.as_of.isoformat(),
                                 "source_turns": source_turns, "request": tracked.request.model_dump(mode="json"),
                                 **selections, "result": result}))


def _replay_funding_inputs(roles, selection, resources, as_of):
    timing = evaluate_dated_consequence(roles, as_of, confirmed=True, funding=True)
    timing.update(funding_ledger_evidence(resources, as_of, selection.cash_event_id, roles["receipt"]))
    return {**timing, "selection": selection.model_dump(mode="json")}


def check_funding_schedule_audit(source, resource_state, decision_state):
    from .decision_conversation_api import StructuredLedgerScheduleInputs

    independent = isinstance(source, dict) and source.get("version") == INDEPENDENT_FUNDING_AUDIT_VERSION
    audit = (IndependentFundingScheduleAudit if independent else FundingScheduleAudit).model_validate(source)
    options = [item["id"] for item in decision_state["options"]]
    if ((audit.scope == "SCHEDULE_ONLY" and options != [FUNDING_SCHEDULE_OPTION])
            or (audit.scope == "DECISION_ATTACHMENT" and FUNDING_SCHEDULE_OPTION in options)):
        raise ValueError("Archived funding scope does not match its saved decision kind")
    resources = ResourceState.model_validate(resource_state)
    request = StructuredLedgerScheduleInputs.model_validate(audit.request)
    if independent:
        selections = audit.selections
        scopes = independent_funding_scopes(selections)
        if len(audit.source_turns) != 1:
            raise ValueError("Independent funding schedules require one complete archived source turn")
        if uncovered_funding_tasks({}, (task.id for task in request.tasks), scopes):
            raise ValueError("Archived funding task aliases overlap the confirmed plan")
    elif ((audit.version == SHARED_FUNDING_AUDIT_VERSION) != bool(audit.selection.additional_tasks)
            or audit.version == "1.0.0" and "additional_tasks" in audit.selection.model_fields_set):
        raise ValueError("Archived funding version does not match the selected task scope")
    else:
        selections = (audit.selection,)
        scopes = audit.selection.task_scopes()
    if (audit.as_of != resources.as_of or not request.confirmed
            or not all(request.has_prospective_funding_task(scope.task_id) for scope in scopes)):
        raise ValueError("Archived funding schedule does not match its confirmed plan and cash date")

    context = {"session_instance": "historical_funding", "authority_generation": 0}
    texts, turns = [], []
    previous = 0
    for turn in audit.source_turns:
        if turn.revision <= previous or sha256(turn.text.encode()).hexdigest() != turn.raw_sha256:
            raise ValueError("Invalid archived funding source sequence or digest")
        previous = turn.revision
        semantic = interpret(turn.text, compose=True)["semantic"]
        texts.append(turn.text)
        turns.append({**semantic, "raw_turn": {**context, "revision": turn.revision, "raw_sha256": turn.raw_sha256}})
    if any(previous != selection.source_revision for selection in selections):
        raise ValueError("Archived funding selection does not identify the last eligible source")
    if independent:
        groups = {group["deadline"]["payment"]["source"]: group for group in dated_funding_groups(turns[0], texts[0])}
        if any(item.payment not in groups for item in selections):
            raise ValueError("Archived funding rules, deadline and payment do not match their sources")
        proofs = tuple(_replay_funding_inputs(groups[item.payment], item, resources, audit.as_of) for item in selections)
        inputs = {"funding_dependencies": proofs}
    else:
        roles = dated_consequence(turns, texts, **context, funding=True)
        if (roles is None or roles["deadline"]["payment"]["source"] != audit.selection.payment
                or {role["revision"] for role in roles.values()} != {turn.revision for turn in audit.source_turns}):
            raise ValueError("Archived funding rules, deadline and payment do not match their sources")
        proofs = (_replay_funding_inputs(roles, audit.selection, resources, audit.as_of),)
        inputs = {"funding": proofs[0]}
    checked = request.evaluate(resources, diagnose_budget=True, today=audit.as_of, **inputs)
    evaluated = checked.get("funding_dependencies", ()) if independent else (checked.get("funding_dependency", {}),)
    if (checked["status"] == "UNKNOWN" or any(proof.get("status") == "UNKNOWN" for proof in evaluated)
            or canonical(checked) != canonical(audit.result)):
        raise ValueError("Archived funding schedule differs from its exact replay")
