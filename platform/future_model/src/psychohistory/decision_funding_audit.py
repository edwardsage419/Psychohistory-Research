"""Replayable historical receipts for explicitly tracked funding schedules."""

from hashlib import sha256
import json
from typing import Literal
from unicodedata import normalize

from pydantic import Field, model_validator

from .contracts import canonical
from .decision_consequences import dated_consequence, evaluate_dated_consequence, funding_ledger_evidence
from .decision_joint_schedule import MAX_TASKS
from .decision_language import interpret
from .decision_resources import CivilDate, ResourceState
from .decision_state import InputModel, Key, Original, Text


FUNDING_SCHEDULE_OPTION = "tracked-funding-schedule"
SHARED_FUNDING_AUDIT_VERSION = "1.1.0"


def funding_task_key(name):
    return normalize("NFKC", name).strip().casefold()


def funding_task_ids(selection):
    return {selection["task_id"], *(task["task_id"] for task in selection.get("additional_tasks", ()))}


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


class FundingScheduleAudit(InputModel):
    version: Literal["1.0.0", "1.1.0"]
    authority: Literal["NONE"]
    scope: Literal["SCHEDULE_ONLY", "DECISION_ATTACHMENT"]
    as_of: CivilDate
    source_turns: list[FundingSourceTurn] = Field(min_length=1, max_length=3)
    request: dict
    selection: ArchivedFundingSelection
    result: dict


def build_funding_schedule_audit(tracked, semantic_turns, messages):
    if tracked is None or tracked.funding_dependency is None:
        return None
    analysis = tracked.latest["analysis"]
    funding = analysis["funding_dependency"]
    if analysis["status"] == "UNKNOWN" or funding["status"] == "UNKNOWN":
        return None
    used = {item["revision"] for item in funding["sources"].values()}
    source_turns = [{"revision": raw["revision"], "raw_sha256": raw["raw_sha256"], "text": text}
                    for semantic, text in zip(semantic_turns[-4:], messages[-4:], strict=True)
                    for raw in (semantic["raw_turn"],) if raw["revision"] in used]
    selection = {key: value for key, value in funding["selection"].items() if key != "candidate_id"}
    result = {key: value for key, value in analysis.items() if key not in tracked.proposal or key == "funding_dependency"}
    result["funding_dependency"] = {**funding, "selection": selection}
    version = SHARED_FUNDING_AUDIT_VERSION if selection.get("additional_tasks") else "1.0.0"
    return json.loads(canonical({"version": version, "authority": "NONE", "scope": "DECISION_ATTACHMENT",
                                 "as_of": tracked.as_of.isoformat(),
                                 "source_turns": source_turns, "request": tracked.request.model_dump(mode="json"),
                                 "selection": selection, "result": result}))


def check_funding_schedule_audit(source, resource_state, decision_state):
    from .decision_conversation_api import StructuredLedgerScheduleInputs

    audit = FundingScheduleAudit.model_validate(source)
    options = [item["id"] for item in decision_state["options"]]
    if ((audit.scope == "SCHEDULE_ONLY" and options != [FUNDING_SCHEDULE_OPTION])
            or (audit.scope == "DECISION_ATTACHMENT" and FUNDING_SCHEDULE_OPTION in options)):
        raise ValueError("Archived funding scope does not match its saved decision kind")
    resources = ResourceState.model_validate(resource_state)
    request = StructuredLedgerScheduleInputs.model_validate(audit.request)
    selection = audit.selection.model_dump(mode="json")
    if ((audit.version == SHARED_FUNDING_AUDIT_VERSION) != bool(audit.selection.additional_tasks)
            or audit.version == "1.0.0" and "additional_tasks" in audit.selection.model_fields_set):
        raise ValueError("Archived funding version does not match the selected task scope")
    if (audit.as_of != resources.as_of or not request.confirmed
            or not all(request.has_prospective_funding_task(task_id) for task_id in funding_task_ids(selection))):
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
    if previous != audit.selection.source_revision:
        raise ValueError("Archived funding selection does not identify the last eligible source")
    roles = dated_consequence(turns, texts, **context, funding=True)
    if (roles is None or roles["deadline"]["payment"]["source"] != audit.selection.payment
            or {role["revision"] for role in roles.values()} != {turn.revision for turn in audit.source_turns}):
        raise ValueError("Archived funding rules, deadline and payment do not match their sources")
    timing = evaluate_dated_consequence(roles, audit.as_of, confirmed=True, funding=True)
    timing.update(funding_ledger_evidence(resources, audit.as_of, audit.selection.cash_event_id, roles["receipt"]))
    checked = request.evaluate(resources, diagnose_budget=True, funding={**timing, "selection": selection}, today=audit.as_of)
    if (checked["status"] == "UNKNOWN" or checked.get("funding_dependency", {}).get("status") == "UNKNOWN"
            or canonical(checked) != canonical(audit.result)):
        raise ValueError("Archived funding schedule differs from its exact replay")
