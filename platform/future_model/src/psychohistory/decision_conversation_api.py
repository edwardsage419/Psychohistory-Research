"""Same-origin, versioned conversation routes. No execution or provider authority."""
from dataclasses import asdict, replace
from hashlib import sha256
import hmac
import json
from datetime import UTC, datetime
from decimal import Decimal
from typing import Annotated, Literal

from fastapi import APIRouter
from pydantic import Field, field_validator

from .decision_api import EpochToken
from .decision_candidates import CALENDAR_LEDGER_SCHEDULE, default_candidate_registry
from .decision_joint_schedule import (
    MAX_GOALS, MAX_HORIZON, MAX_MODES_PER_TASK, MAX_TASKS,
    ScheduleMode, ScheduleProblem, ScheduleSearchLimit, ScheduleTask, _ordered_tasks, _validate, solve_joint_schedule,
)
from .decision_knowledge import discover_knowledge, local_knowledge
from .decision_feedback import FeedbackFreezeInput, FeedbackObservation
from .decision_funding_audit import ArchivedFundingSelection, funding_task_ids
from .decision_funding_sensitivity import applied_receipt_minor
from .decision_resources import (
    MAX_CASH_AMOUNT, CashEvent, CivilDate, GoalDeadlineInput, JointResourceInput, RecurringBenefitInput, ResourceState,
    _cash_position, _matches_reflected_payment, _reflected_payments,
)
from .decision_policy import ConditionalPolicyInput
from .decision_parser_registry import compositional_registry
from .decision_cognition import VERSION as COGNITION_VERSION
from .decision_conversation import VERSION, ConversationHub
from .decision_public_facts import PublicFactService
from .decision_records import DecisionRecords
from .decision_schedule_components import ComponentScheduleSolver
from .decision_schedule_language import compile_schedule
from .decision_service import personal_data_root
from .decision_state import Identity, InputModel, Key, Original, Quantity, Text
from .decision_v05 import DecisionStateV05

PREFIX = "/api/v7/decisions"
CURRENT_PREFIX = "/api/v8/decisions"
RELEASE_PREFIX = "/api/v9/decisions"
RELEASE_VERSION = "0.9.0"
LEGACY_PREFIX = "/api/v6/decisions"


class EndInput(InputModel):
    session_id: Identity


class SessionInput(EndInput):
    session_instance: Identity | None = None
    revision: int = Field(ge=1, le=1_000_000, strict=True)


class StartInput(InputModel):
    question: Original
    session_id: Identity | None = None
    use_local_model: bool = Field(default=False, strict=True)


class CloseCurrentInput(SessionInput):
    session_instance: Identity


class DecisionQueryInput(CloseCurrentInput):
    scenario_text: Original | None = None


class StartCurrentInput(InputModel):
    question: Original
    cancel_nonce: Identity | None = None
    use_local_model: bool = Field(default=False, strict=True)


class CancelStartInput(InputModel):
    cancel_nonce: Identity


class TurnInput(SessionInput):
    text: Original
    use_local_model: bool = Field(default=False, strict=True)


class Correction(InputModel):
    claim_id: Identity
    supersedes: Identity
    replace_provisional: bool = Field(default=False, strict=True)


class ConfirmInput(SessionInput):
    claim_ids: list[Identity] = Field(default_factory=list, max_length=96)
    option_ids: list[Key] = Field(default_factory=list, max_length=24)
    accept_context: bool = Field(default=False, strict=True)
    corrections: list[Correction] = Field(default_factory=list, max_length=96)
    dismiss_claim_ids: list[Identity] = Field(default_factory=list, max_length=96)


class EvidenceChangeInput(CloseCurrentInput):
    claim_ids: list[Identity] = Field(min_length=1, max_length=96)
    confirmed: bool = Field(default=False, strict=True)


class ReorderOptionsInput(CloseCurrentInput):
    option_ids: list[Key] = Field(min_length=1, max_length=24)
    confirmed: bool = Field(default=False, strict=True)


class CashEventChangeInput(CloseCurrentInput):
    outside_tracked_schedule: bool = Field(default=False, strict=True)
    event: CashEvent
    corrects: Key | None = None
    confirmed: bool = Field(default=False, strict=True)


class AnalyzeInput(SessionInput):
    state: DecisionStateV05 | None = None
    confirmed: bool = Field(default=False, strict=True)


class SelectInput(SessionInput):
    option_id: Key
    confirmed: bool = Field(default=False, strict=True)


class PlanInput(SelectInput):
    trigger: Text


class SaveInput(SessionInput):
    epoch: EpochToken
    save_confirmed: bool = Field(default=False, strict=True)


class KnowledgeInput(InputModel):
    query: Original
    limit: int = Field(default=5, ge=1, le=20, strict=True)


class ResourceUpdate(SessionInput):
    resources: ResourceState | None = None
    confirmed: bool = Field(default=False, strict=True)


class ReuseInput(SessionInput):
    epoch: EpochToken
    decision_id: Identity
    reuse_epoch: EpochToken


class FeedbackToken(InputModel):
    token: EpochToken


class FeedbackInput(FeedbackToken):
    observation: FeedbackObservation


class JointResourcesRequest(CloseCurrentInput):
    request: JointResourceInput


class JointScheduleMode(InputModel):
    id: Key
    release: int = Field(strict=True, ge=0, le=MAX_HORIZON)
    deadline: int = Field(strict=True, ge=1, le=MAX_HORIZON)
    duration: int = Field(strict=True, ge=1, le=MAX_HORIZON)
    cost: int = Field(strict=True, ge=0, le=10**12)
    goals: int = Field(strict=True, ge=0, le=(1 << MAX_GOALS) - 1)


class JointScheduleTask(InputModel):
    id: Key
    modes: list[JointScheduleMode] = Field(min_length=1, max_length=MAX_MODES_PER_TASK)
    predecessors: list[Key] = Field(default_factory=list, max_length=MAX_TASKS - 1)


class JointScheduleInputs(InputModel):
    confirmed: bool = Field(default=False, strict=True)
    horizon: int = Field(strict=True, ge=1, le=MAX_HORIZON)
    required_goals: int = Field(strict=True, ge=0, le=(1 << MAX_GOALS) - 1)
    fixed_slots: list[Annotated[int, Field(strict=True, ge=0, le=MAX_HORIZON - 1)]] = Field(default_factory=list, max_length=MAX_HORIZON)
    tasks: list[JointScheduleTask] = Field(max_length=MAX_TASKS)
    solver: Literal["native", "component_frontier"] = Field(default="native", exclude_if=lambda value: value == "native")

    def _solve(self, budget, result, *, diagnose_budget=False, paid_tasks=(), completed_tasks=(), elapsed_days=0,
               component_solver=None, unavailable_tasks=()):
        problem = ScheduleProblem(
            horizon=self.horizon, budget=budget, required_goals=self.required_goals,
            fixed_slots=tuple(self.fixed_slots),
            tasks=tuple(
                ScheduleTask(task.id, tuple(
                    ScheduleMode(mode.id, mode.release, mode.deadline, mode.duration,
                                 0 if task.id in paid_tasks else mode.cost, mode.goals)
                    for mode in task.modes
                ), tuple(task.predecessors))
                for task in self.tasks
            ),
        )
        completed_goals = 0
        if completed_tasks or elapsed_days or unavailable_tasks:
            _validate(problem)
            _ordered_tasks(problem.tasks)
        if unavailable_tasks:
            # An empty window prevents this task and its dependents from running.
            problem = replace(problem, tasks=tuple(
                replace(task, modes=tuple(replace(mode, deadline=mode.release) for mode in task.modes))
                if task.task_id in unavailable_tasks else task for task in problem.tasks
            ))
        if completed_tasks:
            remaining = []
            for task in problem.tasks:
                if task.task_id in completed_tasks:
                    completed_goals |= task.modes[0].goals
                else:
                    remaining.append(replace(task, predecessors=tuple(
                        predecessor for predecessor in task.predecessors if predecessor not in completed_tasks
                    )))
            problem = replace(problem, tasks=tuple(remaining), required_goals=problem.required_goals & ~completed_goals)
        if elapsed_days:
            # Keep original absolute deadlines and occupancy. Expired modes
            # have an empty window, so they are still visible as dependencies.
            tasks = tuple(replace(task, modes=tuple(
                replace(mode, release=max(0, mode.release - elapsed_days),
                        deadline=max(0, mode.deadline - elapsed_days))
                for mode in task.modes
            )) for task in problem.tasks)
            problem = replace(problem, tasks=tasks, horizon=max(0, problem.horizon - elapsed_days),
                              fixed_slots=tuple(slot - elapsed_days for slot in problem.fixed_slots
                                                if slot >= elapsed_days))
        if self.solver == "component_frontier":
            component_solver = component_solver if component_solver is not None else ComponentScheduleSolver()
            solve = component_solver.solve
        else:
            component_solver = None
            solve = solve_joint_schedule
        try:
            witness = solve(problem)
        except ScheduleSearchLimit:
            return {**result, "status": "UNKNOWN", "reason": "SEARCH_LIMIT", "witness": None}
        if component_solver is not None:
            result = {**result, "optimizer": component_solver.optimizer}
        if witness is None:
            failure = {**result, "status": "INFEASIBLE",
                       "reason": "NO_SCHEDULE_MEETS_ALL_SUPPLIED_CONSTRAINTS", "witness": None}
            upper = sum(max(mode.cost for mode in task.modes) for task in problem.tasks)
            if diagnose_budget and upper > budget:
                try:
                    relaxed = solve(replace(problem, budget=upper))
                except ScheduleSearchLimit:
                    return {**failure, "budget_diagnosis": "SEARCH_LIMIT"}
                if relaxed is not None:
                    failure.update(reason="INSUFFICIENT_BUDGET",
                                   budget_adjustment_minor=relaxed.cost - budget)
                else:
                    failure["budget_diagnosis"] = "CONFLICT_EVEN_WITH_BUDGET_RELAXED"
            return failure
        if completed_goals:
            witness = replace(witness, covered_goals=witness.covered_goals | completed_goals)
        return {**result, "status": "FEASIBLE", "reason": None, "witness": asdict(witness)}


class JointScheduleRequest(JointScheduleInputs):
    budget: int = Field(strict=True, ge=0, le=10**12)

    def evaluate(self):
        if not self.confirmed:
            raise PermissionError("请先核对时间窗口、已占用时段、净预算及目标。")
        return self._solve(self.budget, {"scope": "SUPPLIED_SCHEDULE", "authority": "NONE",
                                         "admission": "NOT_ADMITTED"})


def _funding_cash_basis(gate, applied_ids, *, independent):
    receipt = gate.get("ledger_receipt")
    if receipt is None or receipt["event_id"] in applied_ids:
        return gate
    reason = "RECEIPT_OUTSIDE_CURRENT_CASH_BASIS"
    if independent and gate["status"] == "APPLIES":
        # A verified missed deadline still blocks its task without adding cash to this balance.
        return {**gate, "cash_basis": reason}
    return {**gate, "status": "UNKNOWN", "reason": reason}


class LedgerScheduleInputs(JointScheduleInputs):
    currency: str = Field(pattern=r"^[A-Z]{3}$")
    minor_unit_digits: int = Field(strict=True, ge=0, le=8)
    committed_minor: int = Field(strict=True, ge=0, le=10**12)

    task_payments: dict[Key, Key] = Field(default_factory=dict, max_length=MAX_TASKS)
    task_completed_on: dict[Key, CivilDate] = Field(default_factory=dict, max_length=MAX_TASKS)
    calendar_start: CivilDate | None = None

    def has_prospective_funding_task(self, task_id):
        return (task_id not in self.task_payments and task_id not in self.task_completed_on
                and any(task.id == task_id for task in self.tasks))

    def evaluate(self, resources, *, diagnose_budget=False, component_solver=None, funding=None, today=None,
                 assumed_receipt_minor=None, funding_dependencies=()):
        result = {"scope": "LEDGER_CASH_AND_SUPPLIED_SCHEDULE", "authority": "NONE",
                  "admission": "NOT_ADMITTED", "currency": self.currency}
        if not self.confirmed:
            return {**result, "status": "UNKNOWN", "reason": "SCHEDULE_SCOPE_CONFIRMATION_REQUIRED", "witness": None}
        if today is None:
            today = datetime.now(UTC).date()
        gates = (funding,) if funding is not None else funding_dependencies
        if funding is not None:
            result["funding_dependency"] = funding
        elif gates:
            result["funding_dependencies"] = list(gates)
        if any(not self.has_prospective_funding_task(task_id)
               for gate in gates for task_id in funding_task_ids(gate["selection"])):
            return {**result, "status": "UNKNOWN", "reason": "PROSPECTIVE_FUNDING_TASK_REQUIRED", "witness": None}
        if any(gate["reason"] == "AMBIGUOUS_RECEIPT_SOURCE" for gate in gates):
            return {**result, "status": "UNKNOWN", "reason": "AMBIGUOUS_RECEIPT_CASH_BASIS", "witness": None}
        cash, balance = _cash_position(resources, today)
        if balance is None:
            return {**result, "status": "UNKNOWN", "reason": cash["reason"], "witness": None}
        if cash["currency"] != self.currency or resources.reserve is None:
            reason = "CURRENCY_MISMATCH" if cash["currency"] != self.currency else "RESERVE_REQUIRED"
            return {**result, "status": "UNKNOWN", "reason": reason, "witness": None}
        headroom = (balance - resources.reserve).scaleb(self.minor_unit_digits)
        if headroom != headroom.to_integral_value():
            return {**result, "status": "UNKNOWN", "reason": "EXACT_MINOR_UNITS_REQUIRED", "witness": None}
        budget = int(headroom) - self.committed_minor
        result.update(budget_minor=budget, committed_minor=self.committed_minor,
                      minor_unit_digits=self.minor_unit_digits, applied_event_ids=cash["applied_event_ids"])
        if assumed_receipt_minor is not None:
            observed = applied_receipt_minor(resources, funding, result, self.minor_unit_digits)
            limit = MAX_CASH_AMOUNT * 10**self.minor_unit_digits
            if observed is None or type(assumed_receipt_minor) is not int or not 0 <= assumed_receipt_minor <= limit:
                return {**result, "status": "UNKNOWN", "reason": "EXACT_APPLIED_RECEIPT_REQUIRED", "witness": None}
            budget += assumed_receipt_minor - observed
            result.update(budget_minor=budget, assumed_receipt_minor=str(assumed_receipt_minor))
            if assumed_receipt_minor == 0:
                result["applied_event_ids"] = [event_id for event_id in cash["applied_event_ids"]
                                               if event_id != funding["ledger_receipt"]["event_id"]]
        qualified = tuple(_funding_cash_basis(gate, cash["applied_event_ids"], independent=funding is None) for gate in gates)
        if funding is not None:
            result["funding_dependency"] = qualified[0]
        elif qualified:
            result["funding_dependencies"] = list(qualified)
        if budget < 0:
            return {**result, "status": "INFEASIBLE", "reason": "BALANCE_BELOW_RESERVE_AND_COMMITMENTS", "witness": None}
        if self.task_payments:
            task_costs = {task.id: task.modes[0].cost for task in self.tasks
                          if len(task.modes) == 1 and task.modes[0].cost > 0}
            payments, refunded = _reflected_payments(resources.cash)
            applied_ids = set(cash["applied_event_ids"])
            if len(set(self.task_payments.values())) != len(self.task_payments):
                reason = "PAYMENT_LINKED_TWICE"
            elif not self.task_payments.keys() <= task_costs.keys():
                reason = "TASK_PAYMENT_SCOPE_REQUIRED"
            elif any(payment_id not in applied_ids or not _matches_reflected_payment(
                payments, refunded, payment_id, Decimal(task_costs[task_id]).scaleb(-self.minor_unit_digits), today,
            ) for task_id, payment_id in self.task_payments.items()):
                reason = "PAYMENT_RECONCILIATION_REQUIRED"
            else:
                reason = None
            if reason:
                return {**result, "status": "UNKNOWN", "reason": reason, "witness": None}
            result["reconciled_task_payments"] = self.task_payments
        if self.task_completed_on:
            tasks = {task.id: task for task in self.tasks}
            completed = self.task_completed_on
            if any(task_id not in tasks or when >= today or len(tasks[task_id].modes) != 1
                   or any(predecessor not in completed or completed[predecessor] >= when
                          for predecessor in tasks[task_id].predecessors)
                   for task_id, when in completed.items()):
                return {**result, "status": "UNKNOWN", "reason": "TASK_COMPLETION_SCOPE_REQUIRED", "witness": None}
            if any(tasks[task_id].modes[0].cost and task_id not in self.task_payments for task_id in completed):
                return {**result, "status": "UNKNOWN", "reason": "TASK_COMPLETION_RECONCILIATION_REQUIRED",
                        "witness": None}
            result["reconciled_task_completion"] = {task_id: when.isoformat() for task_id, when in completed.items()}
        elapsed_days = 0
        if self.calendar_start is not None:
            elapsed_days = (today - self.calendar_start).days
            if elapsed_days < 0:
                return {**result, "status": "UNKNOWN", "reason": "SCHEDULE_CALENDAR_NOT_STARTED", "witness": None}
            result.update(calendar_start=self.calendar_start.isoformat(), remaining_calendar_start=today.isoformat())
        solve_scope = {"paid_tasks": self.task_payments, "completed_tasks": self.task_completed_on,
                       "elapsed_days": elapsed_days, "component_solver": component_solver}
        unavailable = {task_id for gate in qualified if gate["status"] == "APPLIES" or assumed_receipt_minor == 0
                       for task_id in funding_task_ids(gate["selection"])}
        unresolved = {task_id for gate in qualified if gate["status"] == "UNKNOWN"
                      for task_id in funding_task_ids(gate["selection"])}
        if unresolved <= unavailable:
            return self._solve(budget, result, diagnose_budget=diagnose_budget,
                               unavailable_tasks=unavailable, **solve_scope)
        supported = self._solve(budget, result, unavailable_tasks=unavailable | unresolved, **solve_scope)
        if supported["status"] != "INFEASIBLE":
            return supported
        possible = self._solve(budget, result, unavailable_tasks=unavailable, **solve_scope)
        if possible["status"] == "FEASIBLE":
            return {**supported, "status": "UNKNOWN", "reason": "FUNDING_DEPENDENCY_REQUIRED"}
        return possible


class StructuredLedgerScheduleInputs(LedgerScheduleInputs):
    def evaluate(self, resources, *, diagnose_budget=False, component_solver=None, funding=None, today=None,
                 assumed_receipt_minor=None, funding_dependencies=()):
        return {**super().evaluate(resources, diagnose_budget=diagnose_budget, component_solver=component_solver,
                                   funding=funding, today=today, assumed_receipt_minor=assumed_receipt_minor,
                                   funding_dependencies=funding_dependencies),
                "research_candidate": CALENDAR_LEDGER_SCHEDULE.key}


class ScheduleFundingDependency(ArchivedFundingSelection):
    candidate_id: str = Field(pattern=r"^[a-f0-9]{24}$")


class LedgerJointScheduleRequest(CloseCurrentInput):
    request: StructuredLedgerScheduleInputs
    diagnose_budget: bool = Field(default=False, strict=True)
    funding_dependency: ScheduleFundingDependency | None = Field(default=None, exclude_if=lambda value: value is None)
    funding_dependencies: tuple[ScheduleFundingDependency, ...] = Field(default=(), min_length=2, max_length=MAX_TASKS,
                                                                          exclude_if=lambda value: not value)


class TrackLedgerScheduleRequest(CloseCurrentInput):
    request: StructuredLedgerScheduleInputs
    confirmed: bool = Field(default=False, strict=True)
    proposal_sha256: str | None = Field(default=None, pattern=r"^[a-f0-9]{64}$")
    funding_dependency: ScheduleFundingDependency | None = Field(default=None, exclude_if=lambda value: value is None)
    funding_dependencies: tuple[ScheduleFundingDependency, ...] = Field(default=(), min_length=2, max_length=MAX_TASKS,
                                                                          exclude_if=lambda value: not value)


class ResumeLedgerScheduleRequest(CloseCurrentInput):
    task_payments: dict[Key, Key] = Field(default_factory=dict, max_length=MAX_TASKS)
    task_completed_on: dict[Key, CivilDate] = Field(default_factory=dict, max_length=MAX_TASKS)
    confirmed: bool = Field(default=False, strict=True)
    proposal_sha256: str | None = Field(default=None, pattern=r"^[a-f0-9]{64}$")


class StopLedgerScheduleRequest(CloseCurrentInput):
    release_funding_tasks: list[Key] = Field(default_factory=list, max_length=MAX_TASKS, exclude_if=lambda value: not value)


class LedgerScheduleLanguage(InputModel):
    track: bool = Field(default=False, strict=True)
    text: Original
    confirmed: bool = Field(default=False, strict=True)
    proposal_sha256: str | None = Field(default=None, pattern=r"^[a-f0-9]{64}$")

    def prepare(self, *, session_instance, revision, authority_generation):
        fields, anchors, labels = compile_schedule(self.text)
        binding = (session_instance, revision, authority_generation, self.text, fields)
        if self.track:
            binding = (*binding, "TRACK_SAME_DAY_OUTSIDE_SCHEDULE_CASH")
        digest = sha256(json.dumps(binding, ensure_ascii=False, sort_keys=True).encode()).hexdigest()
        proposal = {"proposal_sha256": digest, "anchors": anchors, "task_labels": labels,
                    "schedule_clock": "RELATIVE_DAY", "task_cost_scope": "FUTURE_NOT_IN_LEDGER"}
        if self.track:
            proposal["tracking_scope"] = "SAME_DAY_OUTSIDE_SCHEDULE_CASH"
        if not self.confirmed:
            return {**proposal, "request": fields, "status": "NEEDS_CONFIRMATION",
                    "authority": "NONE", "admission": "NOT_ADMITTED"}, None
        if not self.proposal_sha256 or not hmac.compare_digest(self.proposal_sha256, digest):
            raise ValueError("排程回读已过期，请重新核对当前请求。")
        request = LedgerScheduleInputs.model_validate({**fields, "confirmed": True})
        return proposal, request


class LedgerScheduleLanguageRequest(CloseCurrentInput):
    track: bool = Field(default=False, strict=True)
    text: Original
    confirmed: bool = Field(default=False, strict=True)
    proposal_sha256: str | None = Field(default=None, pattern=r"^[a-f0-9]{64}$")


class RecallOpenQuantityRequest(CloseCurrentInput):
    epoch: EpochToken
    decision_id: Identity
    text: Original
    confirmed: bool = Field(default=False, strict=True)


class RecurringBenefitRequest(CloseCurrentInput):
    request: RecurringBenefitInput


class GoalDeadlineRequest(CloseCurrentInput):
    request: GoalDeadlineInput


class ConditionalPolicyRequest(CloseCurrentInput):
    request: ConditionalPolicyInput


class ResourceRecord(InputModel):
    epoch: EpochToken
    decision_id: Identity


class ResourceReplay(ResourceRecord):
    revision: int | None = Field(default=None, ge=1, le=1_000_000, strict=True)


class ResourceGrant(ResourceRecord):
    confirmed: bool = Field(default=False, strict=True)


class ResourceRevoke(ResourceRecord):
    reuse_epoch: EpochToken


class OwnerResourceRevoke(ResourceRecord):
    reuse_epoch: EpochToken | None = None
    confirmed: bool = Field(default=False, strict=True)


OPERATIONS = {
    "start": StartInput, "turn": TurnInput, "confirm": ConfirmInput, "analyze": AnalyzeInput,
    "select": SelectInput, "plan": PlanInput, "save": SaveInput, "end": EndInput,
    "update_resources": ResourceUpdate, "reuse_resources": ReuseInput,
}


CURRENT_OPERATIONS = {
    **OPERATIONS, "start": StartCurrentInput, "end": CloseCurrentInput, "discard": CloseCurrentInput,
    "cancel_start": CancelStartInput, "joint_resources": JointResourcesRequest,
    "recurring_benefit": RecurringBenefitRequest, "goal_deadline_frontier": GoalDeadlineRequest,
}


class SavedRouteRequest(CloseCurrentInput):
    epoch: EpochToken
    decision_id: Identity
    claim_id: Identity
    confirmed: bool = Field(default=False, strict=True)


class DestinationBoundConfirmation(CloseCurrentInput):
    candidate_id: str = Field(pattern=r"^[a-f0-9]{24}$")
    prior_claim_id: Identity | None = None
    confirmed: bool = Field(default=False, strict=True)


class ObservationSource(InputModel):
    candidate_id: str = Field(pattern=r"^[a-f0-9]{24}$")
    source_revision: int = Field(ge=1, strict=True)


class OutletRevisionConfirmation(CloseCurrentInput):
    source: ObservationSource
    prior_source: ObservationSource
    location: Text
    availability: Literal["FREE", "TOTAL"]
    confirmed: bool = Field(default=False, strict=True)


class TardinessObservationConfirmation(DestinationBoundConfirmation):
    source_revision: int = Field(ge=1, strict=True)
    prior_source: ObservationSource | None = None


class DestinationObservation(InputModel):
    destination: str = Field(pattern=r"^[\u4e00-\u9fff]{1,12}$")
    time_scope: Literal["", "工作日", "周末"] = ""
    all_options: bool = Field(default=False, strict=True)
    interval: Quantity


class ScopeNarrowingConfirmation(CloseCurrentInput):
    candidate_id: str = Field(pattern=r"^[a-f0-9]{24}$")
    prior_claim_id: Identity
    confirmed: bool = Field(default=False, strict=True)


class PhaseScopeNarrowingConfirmation(ScopeNarrowingConfirmation):
    confirm_prior_value: bool = Field(default=False, strict=True)


class RouteScopeRevisionConfirmation(DestinationBoundConfirmation):
    source_revision: int = Field(ge=1, strict=True)
    prior_source: ObservationSource | None = None


class OptionReplacementConfirmation(CloseCurrentInput):
    candidate_id: str = Field(pattern=r"^[a-f0-9]{24}$")
    prior_option_id: Key
    source_revision: int = Field(ge=1, strict=True)
    confirmed: bool = Field(default=False, strict=True)


class ObligationSourceConfirmation(CloseCurrentInput):
    candidate_id: str = Field(pattern=r"^[a-f0-9]{24}$")
    prior_obligation_id: str = Field(pattern=r"^[a-f0-9]{24}$")
    prior_source_revision: int = Field(ge=1, strict=True)
    source_revision: int = Field(ge=1, strict=True)
    confirmed: bool = Field(default=False, strict=True)


class DatedOvertimeEvidence(InputModel):
    date: CivilDate
    required: bool = Field(strict=True)
    source: Text


class ConditionalCancellationEvaluation(CloseCurrentInput):
    source_revision: int = Field(ge=1, strict=True)
    prior_source_revision: int = Field(ge=1, strict=True)
    action_id: str = Field(pattern=r"^[a-f0-9]{24}$")
    guard_id: str = Field(pattern=r"^[a-f0-9]{24}$")
    target_id: str = Field(pattern=r"^[a-f0-9]{24}$")
    occurrence_date: CivilDate
    evidence: list[DatedOvertimeEvidence] = Field(default_factory=list, max_length=12)
    confirmed: bool = Field(default=False, strict=True)


class ScopeNarrowingDismissal(CloseCurrentInput):
    candidate_id: str = Field(pattern=r"^[a-f0-9]{24}$")
    confirmed: bool = Field(default=False, strict=True)


class ScopeNarrowingRebind(CloseCurrentInput):
    scope_claim_id: Identity
    replacement_claim_id: Identity
    confirmed: bool = Field(default=False, strict=True)


class ScopePhaseConfirmation(CloseCurrentInput):
    scope_claim_id: Identity
    phase: str = Field(max_length=40, strict=True)
    confirmed: bool = Field(default=False, strict=True)


class ScopeNarrowingEvaluation(CloseCurrentInput):
    candidate_id: str = Field(pattern=r"^[a-f0-9]{24}$")
    phase: str = Field(max_length=40, strict=True)
    confirmed: bool = Field(default=False, strict=True)


class EligibilityConsequenceEvaluation(CloseCurrentInput):
    candidate_id: str = Field(pattern=r"^[a-f0-9]{24}$")
    source_revision: int = Field(ge=1, strict=True)
    confirmed: bool = Field(default=False, strict=True)


class FundingConsequenceEvaluation(EligibilityConsequenceEvaluation):
    cash_event_id: Key | None = None


class DestinationBoundEvaluation(CloseCurrentInput):
    bound_claim_id: Identity
    option_id: Key
    observation: DestinationObservation
    observation_claim_id: Identity | None = None
    confirmed: bool = Field(default=False, strict=True)


class NamedUnitObservation(Quantity):
    target: Text

    @field_validator("lower", "upper", mode="before")
    @classmethod
    def exact_bounds(cls, value):
        if isinstance(value, float):
            raise ValueError("请用十进制字符串或整数传递准确的区间边界。")
        return value


class NamedUnitSelection(InputModel):
    original_anchor_id: str = Field(pattern=r"^[a-f0-9]{24}$")
    original_revision: int = Field(ge=1, strict=True)
    declaration_anchor_id: str = Field(pattern=r"^[a-f0-9]{24}$")
    declaration_revision: int = Field(ge=1, strict=True)

    def source_revisions(self):
        return self.original_revision, self.declaration_revision


class NamedUnitBoundEvaluation(CloseCurrentInput, NamedUnitSelection):
    observation: NamedUnitObservation
    confirmed: bool = Field(default=False, strict=True)


class NamedUnitBoundComparison(CloseCurrentInput):
    prior: NamedUnitSelection
    current: NamedUnitSelection
    observation: NamedUnitObservation
    confirmed: bool = Field(default=False, strict=True)


class DestinationObservationRecord(CloseCurrentInput):
    option_id: Key
    observation: DestinationObservation
    prior_claim_id: Identity | None = None
    confirmed: bool = Field(default=False, strict=True)


class ReserveLocalCash(CloseCurrentInput):
    label: str = Field(min_length=1, max_length=120)
    amount_minor: int = Field(strict=True, gt=0, le=10**12)
    currency: Literal["CNY", "USD", "EUR"]
    expires: str | None = Field(default=None, max_length=40)
    readback_sha256: str | None = Field(default=None, pattern=r"^[a-f0-9]{64}$")
    confirmed: bool = Field(default=False, strict=True)


class LocalRecordLookup(InputModel):
    epoch: EpochToken
    decision_id: Identity


class ReleaseLocalCash(LocalRecordLookup):
    reservation_id: Identity
    confirmed: bool = Field(default=False, strict=True)


class AuditDecisionQuery(LocalRecordLookup):
    revision: int = Field(ge=1, le=1_000_000, strict=True)


class EntityEvent(InputModel):
    epoch: EpochToken
    revision: int = Field(strict=True, ge=0, le=1000)
    operation: Literal["review","read","bind","alias","link","unlink","correct","withdraw","predict","baseline","act","observe","complete","export","delete","attach","detach"]
    kind: str = Field(default="task",max_length=20)
    plan_id: Identity | None = None
    plan_revision: int | None = Field(default=None,strict=True,ge=1)
    occurred: str | None = Field(default=None,max_length=40)
    ref: str = Field(max_length=64)
    value: str | int | None = None
    confirmed: bool = Field(strict=True)


class ComparePlanHistory(AuditDecisionQuery):
    other_id: Identity
    other_revision: int = Field(ge=1, le=1_000_000, strict=True)
    confirmed: bool = Field(strict=True)


RELEASE_OPERATIONS = {**CURRENT_OPERATIONS, "withdraw_evidence": EvidenceChangeInput,
                      "confirm_option_replacement": OptionReplacementConfirmation,
                      "confirm_obligation_softening": ObligationSourceConfirmation,
                      "confirm_joint_currency": ObligationSourceConfirmation,
                      "confirm_destination_bound": DestinationBoundConfirmation,
                      "confirm_route_scope_revision": RouteScopeRevisionConfirmation,
                      "confirm_tardiness_observation": TardinessObservationConfirmation,
                      "confirm_outlet_revision": OutletRevisionConfirmation,
                      "evaluate_destination_bound": DestinationBoundEvaluation,
                      "evaluate_named_unit_bound": NamedUnitBoundEvaluation,
                      "compare_named_unit_bounds": NamedUnitBoundComparison,
                      "evaluate_conditional_cancellation": ConditionalCancellationEvaluation,
                      "evaluate_scope_narrowing": ScopeNarrowingEvaluation,
                      "evaluate_eligibility_consequence": EligibilityConsequenceEvaluation,
                      "evaluate_funding_consequence": FundingConsequenceEvaluation,
                      "confirm_scope_narrowing": PhaseScopeNarrowingConfirmation,
                      "dismiss_scope_narrowing": ScopeNarrowingDismissal,
                      "confirm_scope_phase": ScopePhaseConfirmation,
                      "rebind_scope_narrowing": ScopeNarrowingRebind,
                      "record_destination_observation": DestinationObservationRecord,
                      "carry_forward": EvidenceChangeInput, "reorder_options": ReorderOptionsInput,
                      "record_cash_event": CashEventChangeInput,
                      "conditional_policy": ConditionalPolicyRequest,
                       "joint_schedule": JointScheduleRequest, "ledger_joint_schedule": LedgerJointScheduleRequest,
                      "ledger_schedule_language": LedgerScheduleLanguageRequest,
                      "decision_query": DecisionQueryInput,
                      "audit_decision_query": AuditDecisionQuery,
                      "compare_plan_history": ComparePlanHistory, "entity_event": EntityEvent,
                      "reserve_local_cash": ReserveLocalCash,
                      "list_local_cash": LocalRecordLookup,
                      "release_local_cash": ReleaseLocalCash,
                      "track_ledger_schedule": TrackLedgerScheduleRequest,
                      "funding_schedule_sensitivity": CloseCurrentInput,
                      "resume_ledger_schedule": ResumeLedgerScheduleRequest,
                      "stop_schedule_tracking": StopLedgerScheduleRequest,
                      "recall_open_quantity": RecallOpenQuantityRequest,
                      "recall_saved_route": SavedRouteRequest,
                      "recall_saved_route_language": RecallOpenQuantityRequest,
                      "withdraw_saved_route": SavedRouteRequest}


def operation_schemas(*, current=False, release=False):
    if release:
        return RELEASE_OPERATIONS
    return CURRENT_OPERATIONS if current else OPERATIONS


def invoke(hub, operation, request, *, current=False, release=False):
    current = current or release
    schema = operation_schemas(current=current, release=release)[operation]
    validated = schema.model_validate(request)
    if isinstance(validated, JointScheduleRequest):
        return validated.evaluate()
    arguments = {
        key: getattr(validated, key) for key in schema.model_fields
    }
    if isinstance(validated, SessionInput) and current != (validated.session_instance is not None):
        raise ValueError("请求必须使用对应版本的会话身份。")
    if isinstance(validated, StartCurrentInput):
        arguments["current"] = True
        if release:
            arguments["release"] = True
    if isinstance(validated, LedgerScheduleLanguageRequest):
        language = LedgerScheduleLanguage(text=validated.text, confirmed=validated.confirmed,
                                          proposal_sha256=validated.proposal_sha256, track=validated.track)
        return hub.ledger_schedule_language(validated.session_id, validated.revision, language,
                                            session_instance=validated.session_instance)
    return getattr(hub, operation)(**arguments)


def current_capabilities(hub, *, release=False):
    return {**hub.capabilities(), "platform_version": RELEASE_VERSION if release else VERSION,
            **({"cognition_version": COGNITION_VERSION} if release else {}),
            "conversation_contract": {"protocol": VERSION, "session_instance": "REQUIRED",
                                      "first_request": "CANCELLATION_NONCE_ONLY",
                                      "result_authority": ["FULL_ANALYSIS", "DESCRIPTIVE_ONLY"],
                                      "joint_resources": "DESCRIPTIVE_ONLY",
                                      "recurring_benefit": "NOT_ADMITTED",
                                      "goal_deadline_frontier": "NOT_ADMITTED",
                                      **({"conditional_policy": "NOT_ADMITTED",
                                          "historical_review": "DESCRIPTIVE_ONLY",
                                          "joint_schedule": "NOT_ADMITTED",
                                          "ledger_joint_schedule": "NOT_ADMITTED",
                                          "ledger_schedule_language": "READBACK_REQUIRED",
                                          "decision_query": "HYPOTHETICAL_READ_ONLY",
                                          "tracked_query": "SAME_DAY_READ_ONLY",
                                          "local_cash_reservation": "READBACK_AND_ATOMIC_CONFIRMATION_REQUIRED",
                                          "compositional_conditions": "DESCRIPTIVE_ONLY",
                                          "shared_time_language": "DESCRIPTIVE_ONLY",
                                          "contextual_evidence_revision": "CONFIRMATION_REQUIRED",
                                          "cash_event_correction": "CONFIRMATION_REQUIRED"} if release else {}),
                                      "feedback": "ISOLATED_DEVELOPMENT_ONLY"},
            "active_method_manifest": {
                "contract": "1.0.0",
                "methods": [{"id": method.model_id, "version": method.version, "source": method.source_baseline}
                            for method in hub.hub.registry.methods()],
            },
            "language_adapters": (hub.release_candidate_parsers if release else hub.candidate_parsers).describe()}


def create_conversation_root(root, *, candidate_model=None, candidate_sha256=None):
    registry = compositional_registry()
    if (candidate_model is None) != (candidate_sha256 is None):
        raise ValueError("Supply both the local candidate model path and its SHA-256")
    if candidate_model is not None:
        from .decision_learned_language import register_candidate
        from .decision_structured_language import StructuredModel, load_candidate, register_structured

        from .decision_sequence_fusion import SequenceFusionModel, register_fusion
        from .decision_sequence_language import SequenceModel, register_sequence

        model = load_candidate(candidate_model, candidate_sha256)
        if isinstance(model, StructuredModel):
            register_structured(registry, model)
        elif isinstance(model, SequenceModel):
            register_sequence(registry, model)
        elif isinstance(model, SequenceFusionModel):
            register_fusion(registry, model)
        else:
            register_candidate(registry, model)
    return ConversationHub(records=DecisionRecords(personal_data_root(root)), release_candidate_parsers=registry)


class PublicReferenceRequest(InputModel):
    source_id: Key


class PublicRefreshRequest(PublicReferenceRequest):
    allow_network: bool = Field(default=False, strict=True)


class PublicWithdrawalRequest(PublicReferenceRequest):
    confirmed: bool = Field(default=False, strict=True)


def public_facts_router(root):
    personal = personal_data_root(root)
    public_facts = PublicFactService(personal.with_name(f"{personal.name}-public-facts-v09.sqlite"))
    api = APIRouter(prefix=f"{RELEASE_PREFIX}/public-facts")

    @api.get("")
    def status():
        return public_facts.status()

    @api.post("/cached")
    def cached(data: PublicReferenceRequest):
        return public_facts.cached(data.source_id)

    @api.post("/refresh")
    def refresh(data: PublicRefreshRequest):
        return public_facts.refresh(data.source_id, allow_network=data.allow_network)

    @api.post("/withdraw")
    def withdraw(data: PublicWithdrawalRequest):
        return public_facts.withdraw(data.source_id, confirmed=data.confirmed)

    return api


def router(hub, *, legacy=False, current=False, release=False):
    current = current or release
    if release:
        prefix, version_label = RELEASE_PREFIX, "v9"
    elif current:
        prefix, version_label = CURRENT_PREFIX, "v8"
    elif legacy:
        prefix, version_label = LEGACY_PREFIX, "v6"
    else:
        prefix, version_label = PREFIX, "v7"
    api = APIRouter(prefix=prefix)

    @api.get("/status")
    def status():
        result = hub.status(current=current, release=release)
        return {**result, "platform_version": RELEASE_VERSION,
                "knowledge_network": PublicFactService.status()} if release else result

    @api.get("/capabilities")
    def capabilities():
        return current_capabilities(hub, release=release) if current else hub.capabilities()

    @api.get("/models")
    def models():
        return hub.hub.registry.describe()

    if not legacy:
        @api.post("/knowledge")
        def knowledge(data: KnowledgeInput):
            return local_knowledge().search(data.query, data.limit)

        @api.post("/knowledge/discover")
        def knowledge_discovery(data: KnowledgeInput):
            return discover_knowledge(data.query, limit=data.limit)

        @api.get("/knowledge/report")
        def knowledge_report():
            return local_knowledge().report()

        @api.get("/research-candidates")
        def research_candidates():
            return {"authority": "NONE", "candidates": default_candidate_registry().describe()}

        @api.post("/resource-grant")
        def grant(data: ResourceGrant):
            return hub.invalidate_record(hub.records.grant_resource_reuse, data.epoch, data.decision_id,
                                         confirmed=data.confirmed)

        if release:
            @api.post("/resource-revoke")
            def owner_revoke(data: OwnerResourceRevoke):
                return hub.invalidate_record(hub.records.revoke_resource_reuse, data.epoch, data.decision_id,
                                             data.reuse_epoch, confirmed=data.confirmed)
        else:
            @api.post("/resource-revoke")
            def revoke(data: ResourceRevoke):
                return hub.invalidate_record(hub.records.revoke_resource_reuse, data.epoch, data.decision_id,
                                             data.reuse_epoch)

        @api.post("/resource-replay")
        def replay(data: ResourceReplay):
            return hub.records.resource_replay(data.epoch, data.decision_id, revision=data.revision)

    if current:
        @api.post("/feedback/freeze")
        def feedback_freeze(data: FeedbackFreezeInput):
            if release:
                data = data.model_copy(update={"require_qualification": True})
            return hub.feedback.freeze(data)

        @api.post("/feedback/observe")
        def feedback_observe(data: FeedbackInput):
            return hub.feedback.observe(data.token, data.observation)

        @api.post("/feedback/evaluate")
        def feedback_evaluate(data: FeedbackToken):
            return hub.feedback.evaluate(data.token)

        @api.post("/feedback/rollback")
        def feedback_rollback(data: FeedbackToken):
            return hub.feedback.rollback(data.token)

        if release:
            @api.post("/feedback/audit")
            def feedback_audit(data: FeedbackToken):
                return hub.feedback.audit(data.token)

    def endpoint(operation, schema):
        def handle(data: schema):
            return invoke(hub, operation, data, current=current, release=release)
        return handle

    for operation, schema in operation_schemas(current=current, release=release).items():
        path = "cancel-start" if operation == "cancel_start" else operation
        api.add_api_route(f"/{path}", endpoint(operation, schema), methods=["POST"],
                          name=f"{version_label}_{operation}")
    return api
