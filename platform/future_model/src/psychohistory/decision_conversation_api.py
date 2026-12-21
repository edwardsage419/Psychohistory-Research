"""Same-origin, versioned conversation routes. No execution or provider authority."""
from dataclasses import asdict
from typing import Annotated

from fastapi import APIRouter
from pydantic import Field

from .decision_api import EpochToken
from .decision_candidates import default_candidate_registry
from .decision_joint_schedule import (
    MAX_GOALS, MAX_HORIZON, MAX_MODES_PER_TASK, MAX_TASKS,
    ScheduleMode, ScheduleProblem, ScheduleTask, solve_joint_schedule,
)
from .decision_knowledge import discover_knowledge, local_knowledge
from .decision_feedback import FeedbackFreezeInput, FeedbackObservation
from .decision_resources import CashEvent, GoalDeadlineInput, JointResourceInput, RecurringBenefitInput, ResourceState
from .decision_policy import ConditionalPolicyInput
from .decision_parser_registry import compositional_registry
from .decision_cognition import VERSION as COGNITION_VERSION
from .decision_conversation import VERSION, ConversationHub
from .decision_public_facts import PublicFactService
from .decision_records import DecisionRecords
from .decision_service import personal_data_root
from .decision_state import Identity, InputModel, Key, Original, Text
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


class JointScheduleRequest(InputModel):
    confirmed: bool = Field(default=False, strict=True)
    horizon: int = Field(strict=True, ge=1, le=MAX_HORIZON)
    budget: int = Field(strict=True, ge=0, le=10**12)
    required_goals: int = Field(strict=True, ge=0, le=(1 << MAX_GOALS) - 1)
    fixed_slots: list[Annotated[int, Field(strict=True, ge=0, le=MAX_HORIZON - 1)]] = Field(default_factory=list, max_length=MAX_HORIZON)
    tasks: list[JointScheduleTask] = Field(max_length=MAX_TASKS)

    def evaluate(self):
        if not self.confirmed:
            raise PermissionError("请先核对时间窗口、已占用时段、净预算及目标。")
        problem = ScheduleProblem(
            horizon=self.horizon, budget=self.budget, required_goals=self.required_goals,
            fixed_slots=tuple(self.fixed_slots),
            tasks=tuple(
                ScheduleTask(task.id, tuple(
                    ScheduleMode(mode.id, mode.release, mode.deadline, mode.duration, mode.cost, mode.goals)
                    for mode in task.modes
                ))
                for task in self.tasks
            ),
        )
        witness = solve_joint_schedule(problem)
        result = {"scope": "SUPPLIED_SCHEDULE", "authority": "NONE", "admission": "NOT_ADMITTED"}
        if witness is None:
            return {**result, "status": "INFEASIBLE",
                    "reason": "NO_SCHEDULE_MEETS_ALL_SUPPLIED_CONSTRAINTS", "witness": None}
        return {**result, "status": "FEASIBLE", "reason": None, "witness": asdict(witness)}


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


RELEASE_OPERATIONS = {**CURRENT_OPERATIONS, "withdraw_evidence": EvidenceChangeInput,
                      "carry_forward": EvidenceChangeInput, "reorder_options": ReorderOptionsInput,
                      "record_cash_event": CashEventChangeInput,
                      "conditional_policy": ConditionalPolicyRequest,
                      "joint_schedule": JointScheduleRequest}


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


def create_conversation_root(root):
    return ConversationHub(records=DecisionRecords(personal_data_root(root)),
                           release_candidate_parsers=compositional_registry())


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
