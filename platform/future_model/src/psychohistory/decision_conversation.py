"""Temporary, revision-bound conversations over the v0.5 decision engine."""
from collections import Counter, OrderedDict
from contextlib import nullcontext
from copy import deepcopy
from dataclasses import dataclass, field, replace
from datetime import UTC, date, datetime
from hashlib import sha256
from hmac import compare_digest
import json
from pathlib import Path
import re
from threading import RLock
from typing import TYPE_CHECKING
from time import monotonic
from uuid import uuid4
from unicodedata import normalize

from .contracts import canonical
from .decision_conditional_cancellation import conditional_cancellation_candidate, evaluate_dated_cancellation
from .decision_continuity import (
    bind_edits, bind_option_pairs, bind_resource_edits, budget_report, conflicting_edits, prepare_budget_edits,
    mixed_budget_report, reference_pair_at, reviewed_edits, scope_narrowing_candidate,
    scope_deactivation_candidate, scope_narrowing_prior,
)
from .decision_conversation_math import BOUNDS, MEASURES, TYPED, build_state, descriptive_analysis, evidence_number
from .decision_counted_windows import bind_counted_windows, weekly_followup_candidate
from .decision_currency_clarification import joint_currency_candidate
from .decision_clause_units import compare_named_intervals, evaluate_named_interval, named_unit_followup
from .decision_evidence import (
    MAX_CLAIMS, EvidenceEntry, EvidenceLedger, PurposeConsent, confirm_claim, draft_claims, use_historical_claim, withdraw_claims,
)
from .decision_history import CalendarMonthSource, CalendarReference, draft_historical, historical_rules, resolve_historical
from .decision_hub import capture_method_contexts
from .decision_cognition import METRICS, VERSION as COGNITION_VERSION, link_edits
from .decision_knowledge import discover_knowledge, local_knowledge
from .decision_knowledge_planning import calculation_evidence
from .decision_knowledge_updates import knowledge_network_status
from .decision_language import _specific_option_aliases, interpret
from .decision_collective_allocation import challenged_collective_demands
from .decision_consequences import (
    dated_consequence, dated_funding_groups, evaluate_dated_consequence, funding_ledger_evidence, later_consequence_attribution,
    receipt_cash_events,
)
from .decision_logic import compile_conditions, evaluate_conditions
from .decision_feasibility import check_constraint
from .decision_funding_audit import (
    FUNDING_SCHEDULE_OPTION, build_funding_schedule_audit, funding_scope_matches, funding_task_ids, funding_task_key,
    independent_funding_scopes, uncovered_funding_tasks,
)
from .decision_funding_sensitivity import analyze_funding_sensitivity
from .decision_obligation_revision import (
    HALF_DAY_GOAL_FIELD, HALF_DAY_GOAL_SCOPE, HALF_DAY_GOAL_SUBJECT, obligation_softening_candidate,
    softening_request_phrases,
)
from .decision_state import MAX_CONSTRAINTS, Constraint, Option, Quantity
from .decision_open_quantity import open_quantity_command, recall_target, route_recall_target
from .decision_option_revision import option_replacement_candidate, proposed_option_origin
from .decision_phase_audit import phase_provenance
from .decision_policy import current_policy_scope, evaluate_conditional_policy
from .decision_resource_language import detach_resource_claims, draft_resource_claims, evaluate_resource_language
from .decision_resource_pools import (
    RESOURCE_POOL_PREFIX, bind_resource_pool_retractions, current_resource_horizon, project_resource_pools,
    resource_pool_blocker, resource_pool_drafts,
)
from .decision_resources import (
    ACTUAL, CashState, ResourceState, _cash_position, evaluate_goal_deadlines, evaluate_joint_resources,
    evaluate_recurring_benefit, evaluate_resources,
)
from .decision_semantics import SEMANTIC_VERSION, blocking_obligations, occurrence, reported_complement_spans, source_anchor
from .decision_parser_registry import ParserRegistry, RawTurn
from .decision_query import query_entry, VERSION as QUERY_VERSION, archive_query, replay as replay_decision_query
from .decision_schedule_components import ComponentScheduleSolver
from .decision_feedback import FeedbackLab
from .decision_outlet_counts import (
    OUTLET_INVENTORY_FIELDS, outlet_count_semantics, outlet_field_scope, outlet_source, same_outlet_location,
)
from .decision_refunds import refund_semantics
from .decision_route_scope import (
    _source_matches, complete_original_route_source, later_walk_edit_attribution, route_revision_context,
    route_source_allows_confirmation, standalone_route_edit, walk_report_reference_spans,
)
from .decision_tardiness import (
    RELATIVE_TARDINESS_MONTHS, TARDINESS_FIELD, complete_tardiness_source, tardiness_confirmation_candidates,
    tardiness_semantics, tardiness_subject,
)
from .decision_vendor_quotes import vendor_quote_semantics
from .decision_walk_conditions import apply_walk_revision_conditions
from .decision_records import MAX_LEGACY_SESSION_IDS, open_quantity_receipts
from .decision_scenarios import PREFIX as SCENARIO_POINTS_PREFIX, confirmed_scenarios, draft_scenario_claims
from .decision_v05 import DecisionHubV05, DecisionStateV05

if TYPE_CHECKING:
    from .decision_conversation_api import LedgerScheduleInputs, ScheduleFundingDependency

VERSION = "0.8.0"
LEGACY_VERSION = "0.7.0"
MAX_CANCELLATIONS = 512
PARSER_VERSION = SEMANTIC_VERSION
MAX_SESSIONS = 48
SESSION_TTL = 45 * 60
MAX_TURNS = 20
_ROUTE_PAIR_CONFIRMATION = "confirm_route_scope_revision"
_OUTLET_PAIR_CONFIRMATION = "confirm_outlet_revision"
_TARDINESS_PAIR_CONFIRMATION = "confirm_tardiness_observation"
COUPLED = re.compile(r"(?:共用|共享|合计|合在一起|加在一起).{0,12}(?:预算|上限|总额|容量)|(?:共同上限|联合约束)")
DEFAULT_OPTIONS = {
    "career": ("留在现有岗位", "考虑新的岗位"),
    "housing": ("继续租住", "考虑买房"),
    "learning": ("现在投入学习", "先保留时间和资金"),
    "budget": ("现在支出", "暂时保留预算"),
    "life": ("保留现有安排", "先做一个可撤回的小调整"),
    "moving": ("留在目前地点", "考虑搬到新地点"),
    "risk": ("现在决定", "先核实关键信息"),
}
FRAMING = {
    "career": ("先看两份安排是否都符合你的底线，再比较各自的长期取舍。",
               "到岗地点和时间会影响日常负担。", "收入、成长机会和失去现状后的代价可以分开看。",
               "当前选择里，有什么条件是你一定不能接受的？"),
    "housing": ("先用同一段居住时间比较，再决定该核对哪些真实费用。",
                "租住保留搬迁灵活性。", "买房还要考虑购入、持续持有和退出的成本。",
                "你大概需要在这个地方住多久？"),
    "learning": ("先看这次投入能否换来你实际想获得的能力。",
                 "现在学习能更早开始，但会占用时间和资金。", "等待可以保留资源，也可能错过机会。",
                 "这次投入最希望帮你实现什么？"),
    "budget": ("先分开必须保留的钱和可以调整的未来支出。",
               "立即投入会减少可用资金。", "保留预算有灵活性，等待也可能有代价。",
               "你最多愿意投入多少资金？"),
    "life": ("可以先比较维持现状和一个容易撤回的小调整。",
             "维持现状也会产生后果。", "小幅试行便于观察变化和回退。",
             "现在的生活中，你最想先改变哪一件事？"),
    "moving": ("先确认哪些地点和通勤安排实际能接受。",
               "留在原地可避免搬迁成本。", "搬迁可能带来新机会，也会改变可支配时间和生活条件。",
               "有哪些地点限制是必须遵守的？"),
    "risk": ("已有文字能帮助整理情景，现实发生概率仍需有依据。",
             "先比较不同情景发生时各方案的后果。", "进一步核实可能影响是否值得等待。",
             "哪一种结果最难接受？"),
}
GENERAL = ("先找出具体的选择和最不能接受的结果，再比较。",
           "维持现状有自己的成本和收益。", "改变前可以核对代价和是否容易回退。",
           "你现在实际在考虑哪一个选择？")
QUESTIONS = {
    "cost": "这个方案未来还要花多少钱？已经花掉且拿不回来的部分请单列。",
    "income": "这个方案每月能拿到多少收入？请用同一口径比较。",
    "hours": "这个方案每周需要工作多少小时？",
    "onsite": "这个方案每周实际需要到岗几天？",
    "move_required": "这个方案是否一定需要搬家？",
}


_PAYMENT_REVIEW_PAUSES = {"LINKED_PAYMENT_REVIEW_REQUIRED", "PAYMENT_RECONCILIATION_REQUIRED"}
_TEMPORARY_ANALYSIS_WITHDRAWAL = re.compile(
    r"(?:我)?撤回(?:这次|本次)?临时分析(?:的)?(?:许可|授权)"
    r"(?:[，,。；;]\s*(?:之前的|本次)对话(?:不要|不得)再用于计算)?[。！!]?$"
)
_TEMPORARY_ANALYSIS_ENDED = "临时分析已停止。开始新决策时请重新提供需要使用的资料。"
_DIALOGUE_CONFIRMATIONS = {"confirm_claim", "confirm_correction", "confirm_withdrawal"}


def _inquiry_revision(turn):
    if any(frame.get("inquiry_modal") for frame in turn.get("frames", ())):
        return turn["raw_turn"]["revision"]
    return turn.get("inquiry_context_revision")


@dataclass
class TrackedSchedule:
    request: "LedgerScheduleInputs"
    proposal: dict
    as_of: date
    authority_generation: int
    latest: dict
    component_solver: ComponentScheduleSolver | None = None
    funding_dependencies: tuple["ScheduleFundingDependency", ...] = ()

    def recompute(self, resources, *, funding_proofs=(), today=None):
        if self.request.solver == "component_frontier" and self.component_solver is None:
            self.component_solver = ComponentScheduleSolver()
        result = self.request.evaluate(resources, diagnose_budget=True, component_solver=self.component_solver,
                                       today=today, **_funding_evaluation_inputs(funding_proofs))
        self.latest = {
            "status": "TRACKING", "authority": "NONE", "analysis": {**self.proposal, **result},
            "method_candidate": "tracked_ledger_schedule@1.0.0",
            "dependency_sha256": _sha({"proposal": self.proposal["proposal_sha256"],
                                       "resources": resources.model_dump(mode="json"), "result": result}),
        }


def _funding_evaluation_inputs(proofs):
    if len(proofs) == 1:
        return {"funding": proofs[0]}
    return {"funding_dependencies": proofs} if proofs else {}


def _tracking_reason(analysis):
    if analysis.get("reason") != "AMBIGUOUS_RECEIPT_CASH_BASIS":
        single = analysis.get("funding_dependency")
        proofs = (single,) if single else analysis.get("funding_dependencies", ())
        if unknown := next((item for item in proofs if item["status"] == "UNKNOWN"), None):
            return unknown["reason"]
    return analysis["reason"] if analysis["status"] == "UNKNOWN" else None


@dataclass(frozen=True)
class SourcePairReview:
    ledger_size: int
    entries: tuple[EvidenceEntry, EvidenceEntry]

    @property
    def claim_ids(self):
        return tuple(entry.claim_id for entry in self.entries)

    def pending_entries(self, ledger):
        if len(ledger.entries) == self.ledger_size:
            return self.entries
        if len(ledger.entries) == self.ledger_size + 1:
            prior = ledger.entries[-1]
            if prior.claim_id == self.entries[0].claim_id and prior.confirmed_at and not prior.withdrawn_at:
                return self.entries[1:]
        return ()


@dataclass
class Conversation:
    session_id: str
    base: DecisionStateV05
    domain: str
    protocol: str = LEGACY_VERSION
    release: bool = False
    instance: str = field(default_factory=lambda: uuid4().hex)
    authority_generation: int = 0
    cancel_nonce: str | None = None
    ledger: EvidenceLedger = field(default_factory=EvidenceLedger)
    source_pair_reviews: dict[tuple[str, int], SourcePairReview] = field(default_factory=dict)
    measurement_challenges: dict[tuple[str, str], list[int]] = field(default_factory=dict)
    options: dict[str, dict] = field(default_factory=dict)
    retired_option_ids: set[str] = field(default_factory=set)
    retired_option_labels: set[str] = field(default_factory=set)
    dialogue: list[dict] = field(default_factory=list)
    dismissed: set[str] = field(default_factory=set)
    revision: int = 1
    saved_revision: int = 0
    context_confirmed: bool = False
    temporary_analysis_withdrawn: bool = False
    scope_phase: tuple[str, str] | None = None
    dismissed_scope_candidates: dict[str, int] = field(default_factory=dict)
    overrides: DecisionStateV05 | None = None
    state: DecisionStateV05 | None = None
    analysis: dict | None = None
    focus: str | None = None
    local_receipt: dict = field(default_factory=dict)
    semantic_turns: list[dict] = field(default_factory=list)
    blockers: list[dict] = field(default_factory=list)
    knowledge: dict | None = None
    resources: ResourceState | None = None
    resource_result: dict | None = None
    tracked_schedule: TrackedSchedule | None = None
    schedule_pause: str | None = None
    schedule_resume_draft: dict | None = None
    schedule_funding_tasks: dict[str, set[str]] = field(default_factory=dict)
    retained_cash: tuple[date, CashState] | None = None
    reuse_authority: tuple[str, str, str] | None = None
    historical_results: list[dict] = field(default_factory=list)
    cutoff: str = field(default_factory=lambda: datetime.now(UTC).isoformat())
    selected_option_id: str | None = None
    selected_plan: dict | None = None
    changes: list[str] = field(default_factory=list)
    previous_gate: dict = field(default_factory=dict)
    touched: float = field(default_factory=monotonic)

    @property
    def coupled(self):
        messages = [item["text"] for item in self.dialogue if item["role"] == "user"]
        return any(COUPLED.search(text) for text in messages)

    def option_retired(self, option_id, label):
        return option_id in self.retired_option_ids or normalize("NFC", label).strip() in self.retired_option_labels

    def can_register_option(self, option_id, label):
        if self.option_retired(option_id, label):
            return False
        if not self.retired_option_labels or option_id in self.options:
            return True
        aliases = _specific_option_aliases((label,))
        return not any(self.option_retired(None, alias) for alias in aliases)


def _edit_attributions(turns):
    return (turn[key] for turn in turns for key in ("budget_edit_attribution", "walk_edit_attribution") if key in turn)


def _option_replacement_readback(row, text, raw):
    def origin(label):
        user_texts = (item["text"] for item in row.dialogue if item["role"] == "user")
        return proposed_option_origin(label, row.semantic_turns, user_texts, raw)

    candidate = option_replacement_candidate(text, row.options.values(), raw["raw_sha256"], resolve_origin=origin)
    if candidate and candidate.get("prior_origin"):
        candidate["candidate_id"] = _sha({"raw_turn": raw, "proposal": candidate})[:24]
    return candidate


def _expire_option_replacement(row):
    if not row.release or not row.semantic_turns:
        return
    latest = row.semantic_turns[-1]
    review = latest.get("option_replacement_review")
    if not review or latest.get("option_replacement") or latest.get("option_replacement_review_expired"):
        return
    raw = latest["raw_turn"]
    text = next(item["text"] for item in reversed(row.dialogue) if item["role"] == "user")
    checked = _option_replacement_readback(row, text, raw)
    if (raw["authority_generation"] != row.authority_generation or checked is None
            or {**checked, "source_revision": raw["revision"]} != review
            or not row.can_register_option(option_id(review["new"]["source"]), review["new"]["source"])):
        latest["option_replacement_review_expired"] = True


def _scope_evidence(candidate, raw):
    binding = {
        "candidate_id": candidate["id"], "prior_claim_id": candidate["prior_claim_id"],
        "prior_source_revision": candidate["prior_source_revision"], "excluded": candidate["excluded"]["source"],
    }
    origin_status = candidate.get("prior_status")
    if origin_status:
        binding["origin_status"] = origin_status
    metadata = {"channel": "user_self_report", "source_identity": "current_user", "scope_narrowing": binding}
    if origin_status == "USER_CONFIRMED":
        metadata["source_proof"] = {"anchor": candidate["target"], "raw_sha256": raw["raw_sha256"],
                                    "revision": raw["revision"]}
    return {
        "kind": "fact", "role": "scope_narrowing", "field": f"scope_narrowing:{candidate['field']}",
        "subject": "", "value": candidate["included"]["source"], "unit": "", "source": candidate["target"]["source"],
        "metadata": metadata,
    }


def _provisional_scope_edits(claims):
    return [item for item in claims if item["status"] == "PROVISIONAL" and item["kind"] == "scope_narrowing"
            and (item.get("metadata") or {}).get("scope_narrowing", {}).get("origin_status")]


def _provisional_revision_pairs(claims):
    pending = {item["id"]: item for item in claims if item["status"] == "PROVISIONAL"}
    pairs = []
    for draft in pending.values():
        binding = (draft.get("metadata") or {}).get("revision_binding")
        prior = pending.get(binding["prior_claim_id"]) if binding else None
        if prior and prior["confirmed_at"] is None and prior["kind"] in {"constraint", "strict_constraint", "measurement"}:
            pairs.append((draft, prior))
    return pairs


def _competing_provisional_revisions(row, claims):
    if not row.release:
        return []
    old_proposals = {item["id"] for item in claims if item["confirmed_at"] is None}
    linked = {item["id"] for item in claims if (binding := (item.get("metadata") or {}).get("revision_binding"))
              and binding["prior_claim_id"] in old_proposals}
    if not linked:
        return []
    ambiguous = {}
    for turn in row.semantic_turns:
        for edit in turn.get("edits", ()):
            targets = edit.get("possible_claims", ())
            if edit["status"] == "AMBIGUOUS_TARGET" and linked.intersection(targets):
                ambiguous[(turn["raw_turn"]["revision"], edit["target"]["source"])] = targets
    return [(item, ambiguous[(item["source_revision"], item["source"])]) for item in claims
            if item["status"] == "PROVISIONAL" and item["kind"] == "revision"
            and (item.get("source_revision"), item["source"]) in ambiguous]


def _current_dialogue_sources(row, *revisions):
    """Replay requested user sources against this session's raw-turn contract."""
    messages = [item["text"] for item in row.dialogue if item["role"] == "user"]
    if len(messages) != len(row.semantic_turns) or len(set(revisions)) != len(revisions):
        return None
    selected, previous = {}, 0
    for index, (text, turn) in enumerate(zip(messages, row.semantic_turns, strict=True)):
        raw = turn.get("raw_turn", {})
        revision = raw.get("revision")
        if type(revision) is not int or revision <= previous:
            return None
        previous = revision
        if revision not in revisions:
            continue
        if (not isinstance(text, str) or type(raw.get("turn_index")) is not int
                or type(raw.get("authority_generation")) is not int
                or RawTurn(text, row.instance, revision, index, row.authority_generation).describe() != raw):
            return None
        selected[revision] = (turn, text)
    return tuple(selected[key] for key in revisions) if len(selected) == len(revisions) else None


def _replay_named_unit_review(sources, original_anchor_id, declaration_anchor_id):
    (previous, original), (current, declaration) = sources
    preview = current.get("named_unit_review")
    if preview is None or (preview["original"]["anchor"]["id"], preview["declaration"]["anchor"]["id"]) != (
            original_anchor_id, declaration_anchor_id):
        raise ValueError("具名数值和单位声明的原文无法核对。")
    replayed = named_unit_followup(declaration, current["raw_turn"], original, previous["raw_turn"])
    if replayed != preview:
        raise ValueError("具名数值和单位声明的原文无法核对。")
    return replayed


def _verified_proposal_replacements(row, claims):
    pairs = _provisional_revision_pairs(claims) if row.release else []
    if not pairs:
        return {}
    revisions = [turn.get("raw_turn", {}).get("revision") for turn in row.semantic_turns]
    if any(type(r) is not int for r in revisions):
        raise ValueError("替换来源修订无效。")
    verified = _current_dialogue_sources(row, *revisions)
    if verified is None:
        raise ValueError("替换来源顺序、原文或授权代次无法核对。")
    turns = dict(zip(revisions, verified, strict=True))
    discarded = {(item.get("source_revision"), item["source"]) for item in claims if item["status"] == "DISMISSED"}
    scoped_priors = {item["metadata"]["scope_narrowing"]["prior_claim_id"] for item in _provisional_scope_edits(claims)}
    result = {}
    for draft, prior in pairs:
        identities = {draft["id"], prior["id"]}
        live = {item["id"] for item in claims if (item["field"], item["subject"]) == (prior["field"], prior["subject"])
                and item["status"] not in {"SUPERSEDED", "WITHDRAWN", "OBSOLETE", "DISMISSED"}}
        old_turn = turns.get(prior.get("source_revision"))
        revision = draft.get("source_revision")
        new_turn = turns.get(revision)
        if live != identities or prior["id"] in scoped_priors or not old_turn or not new_turn:
            continue
        if old_turn[1].count(prior["source"]) != 1:
            continue
        revisions = []
        for source_revision, (turn, text) in turns.items():
            if source_revision < revision:
                continue
            digest = turn["raw_turn"]["raw_sha256"]
            for edit in turn.get("edits", ()):
                if (edit.get("requires") == "review_original" and edit["prior_claim_ids"] == [prior["id"]]
                        and edit["prior_source_revision"] == prior["source_revision"]
                        and (source_revision == revision or edit.get("repeated_proposal_id") == draft["id"])
                        and edit["target"]["source"] == draft["source"] and _source_matches(text, edit["target"], digest)):
                    revisions.append(source_revision)
        if revisions.count(revision) != 1:
            continue
        latest_review = max(revisions)
        if revisions.count(latest_review) != 1:
            continue
        later_turns = [(later, turn) for later, (turn, _) in turns.items() if later > latest_review]
        later_references = any(
            identities.intersection((*edit.get("possible_claims", ()), *edit.get("prior_claim_ids", ())))
            and (later, edit["target"]["source"]) not in discarded
            and edit.get("repeated_proposal_id") != draft["id"]
            for later, turn in later_turns for edit in turn.get("edits", ())
        )
        field = prior["field"]
        concept = BOUNDS[field][0] if field in BOUNDS else field
        uncertain = any(
            (frame["concept"], frame["subject"]) == (concept, prior["subject"]) and frame["epistemic"] == "UNKNOWN"
            and not frame.get("actor") and not frame.get("guard") and frame["scope"] in {"", "revision"}
            for _, turn in later_turns for frame in turn.get("frames", ())
        )
        restated_prior = any(
            candidate.get("source") == prior["source"] and candidate.get("field") == field
            for _, turn in later_turns for candidate in turn.get("claim_candidates", ())
        )
        if later_references or uncertain or restated_prior:
            continue
        result[(draft["id"], prior["id"])] = latest_review
    return result


def _phase_projectable(claim):
    return claim["kind"] == "scope_narrowing" and (
        claim["field"] == "scope_narrowing:cost_max"
        or (claim.get("metadata") or {}).get("scope_narrowing", {}).get("origin_status")
    )


def _scope_base_claim(scope, claims, *, allow_provisional=False):
    field = scope["field"].removeprefix("scope_narrowing:")
    binding = scope["metadata"]["scope_narrowing"]
    prior = scope_narrowing_prior(field, claims, allow_revision=True, allow_provisional=allow_provisional)
    if (prior and prior["id"] == binding["prior_claim_id"]
            and prior["source_revision"] == binding["prior_source_revision"]):
        return prior
    return None


def _scope_rebind_target(scope, claims):
    """Follow confirmed replacements back to the exact original scope evidence."""
    field = scope["field"].removeprefix("scope_narrowing:")
    current = scope_narrowing_prior(field, claims, allow_revision=True)
    binding = scope["metadata"]["scope_narrowing"]
    typed_scope = bool(binding.get("origin_status"))
    if current is None or not current["supersedes"] or (not typed_scope and current["kind"] != "revision"):
        return None
    predecessors = {item["id"]: item for item in claims
                    if item["status"] == "SUPERSEDED" and item["field"] == field
                    and item["kind"] in {"constraint", "strict_constraint", "revision"} and not item["subject"].strip()
                    and item["unit"] == current["unit"]
                    and (not typed_scope or item.get("operator") == current.get("operator"))}
    ancestor = predecessors.pop(current["supersedes"], None)
    while ancestor is not None and ancestor["id"] != binding["prior_claim_id"]:
        ancestor = predecessors.pop(ancestor["supersedes"], None)
    if ancestor and ancestor.get("source_revision") == binding["prior_source_revision"]:
        return current
    return None


def public_claims(row, *, pending_attributions=(), include_reviews=True):
    trace = row.ledger.trace()
    statuses = {key: group["status"] for group in trace["groups"] for key in group["active_claim_ids"]}
    previous = {i: group["active_claim_ids"] for group in trace["groups"] for i in group["provisional_claim_ids"]}
    entries = trace["entries"]
    pair_statuses = {}
    if include_reviews and row.source_pair_reviews:
        latest_revision = row.semantic_turns[-1]["raw_turn"]["revision"]
        committed = {entry["claim_id"] for entry in entries}
        for (_, revision), review in row.source_pair_reviews.items():
            if review.entries[1].claim_id in committed:
                continue
            pending = review.pending_entries(row.ledger) if revision == latest_revision else ()
            for entry in pending or review.entries:
                if entry.claim_id in committed:
                    continue
                entries.append({**entry.model_dump(mode="json", exclude={"operator_proof"}), "status": "PROVISIONAL"})
                pair_statuses[entry.claim_id] = "REVIEW_REQUIRED" if pending else "OBSOLETE"
    retired = row.dismissed | {entry["claim_id"] for entry in entries
                               if entry["status"] in {"SUPERSEDED", "WITHDRAWN", "OBSOLETE"}}
    attributed = {}
    reviews = set()
    dismissed_scope_revisions = {
        (f"scope_narrowing:{candidate['field']}", row.dismissed_scope_candidates[candidate["id"]])
        for turn in row.semantic_turns for candidate in turn.get("scope_narrowing_candidates", ())
        if candidate.get("prior_status") == "USER_CONFIRMED" and candidate["id"] in row.dismissed_scope_candidates
    }
    for attribution in (*_edit_attributions(row.semantic_turns), *pending_attributions):
        if attribution.get("disposition") == "REVIEW":
            reviews.add(attribution["draft_id"])
        elif attribution.get("clears_measurement_challenge", True):
            attributed.setdefault(attribution["evidence_id"], set()).add(attribution["target_revision"])
    latest_walk_edit = max((entry.get("source_revision") or 0 for entry in entries
                            if entry["claim"]["field"] == "duration_walk_max" and entry["claim"]["role"] == "revision"
                            and entry["claim"]["unit"] == "minute" and not entry["claim"]["subject"]),
                           default=0) if reviews else 0
    active_option_labels = ({normalize("NFC", option["label"]).strip(): key for key, option in row.options.items()}
                            if row.retired_option_ids else {})
    claims = []
    for entry in entries:
        claim_id = entry["claim_id"]
        record = entry["claim"].copy()
        record["evidence_kind"] = record["kind"]
        record["kind"] = record.pop("role") or record["kind"]
        state = "DISMISSED" if claim_id in row.dismissed else entry["status"]
        if state == "USER_CONFIRMED" and statuses.get(claim_id) in {"CONFLICT", "INCOMPARABLE", "UNKNOWN"}:
            state = statuses[claim_id]
        challenges = [revision for revision in row.measurement_challenges.get((record["field"], record["subject"]), ())
                      if (record["field"], revision) not in dismissed_scope_revisions]
        source_revision = entry.get("source_revision") or 0
        # Attribution removes a specific challenge from the original, without reviving obsolete drafts.
        challenge = challenges[-1] if challenges else 0
        if state == "USER_CONFIRMED" and any(
            revision > source_revision and revision not in attributed.get(claim_id, ()) for revision in challenges
        ):
            state = "UNKNOWN"
        prior_ids = previous.get(claim_id, [])
        metadata = record.get("metadata") or {}
        scope_binding = metadata.get("scope_narrowing") or {}
        if not scope_binding.get("origin_status"):
            scope_binding = None
        binding = metadata.get("revision_binding") or scope_binding
        if binding and state == "PROVISIONAL":
            prior = binding["prior_claim_id"]
            if prior in retired or challenge > source_revision:
                state, prior_ids = "OBSOLETE", []
            else:
                prior_ids = [prior]
        elif scope_binding and state == "USER_CONFIRMED":
            prior_ids = [scope_binding["prior_claim_id"]]
        elif entry.get("replaces_proposal"):
            prior_ids = [entry["replaces_proposal"]]
        elif (state == "PROVISIONAL" and record["kind"] == "open_quantity"
              and challenge > source_revision):
            state, prior_ids = "OBSOLETE", []
        if state == "PROVISIONAL" and claim_id in pair_statuses:
            state = pair_statuses[claim_id]
            if state == "OBSOLETE":
                prior_ids = []
        if claim_id in reviews and state in {"PROVISIONAL", "OBSOLETE"}:
            if state == "PROVISIONAL":
                state, prior_ids = ("OBSOLETE" if latest_walk_edit > source_revision else "UNKNOWN"), []
            record["walk_attribution_review"] = True
        if row.retired_option_ids and state not in {"WITHDRAWN", "SUPERSEDED", "DISMISSED"}:
            field = record["field"]
            if field.startswith("route_walk_observed:"):
                retired = field.split(":", 2)[1] in row.retired_option_ids
            elif field in MEASURES or field in TYPED or field.startswith((SCENARIO_POINTS_PREFIX, "resource_pool:")):
                label = record["subject"]
                owner = active_option_labels.get(normalize("NFC", label).strip())
                retired = bool(label) and not row.can_register_option(owner, label)
            else:
                retired = False
            if retired:
                state, prior_ids = "OBSOLETE", []
                record["retired_option_evidence"] = True
        claims.append({"id": claim_id, **record, "status": state, "prior_ids": prior_ids,
                       "supersedes": entry["supersedes"], "recorded_at": entry["recorded_at"],
                       "confirmed_at": entry["confirmed_at"],
                       **{key: entry[key] for key in ("source_revision", "withdrawn_at", "withdrawn_revision", "historical_uses",
                                                     "replaces_proposal", "proposal_replacement_revision")
                          if key in entry}})
    for scope in claims:
        binding = (scope.get("metadata") or {}).get("scope_narrowing") or {}
        status = scope["status"]
        origin_status = binding.get("origin_status")
        if not origin_status or status not in {"PROVISIONAL", "USER_CONFIRMED"}:
            continue
        expected_prior = origin_status if status == "PROVISIONAL" else status
        prior = _scope_base_claim(scope, claims, allow_provisional=expected_prior == "PROVISIONAL")
        scope["scope_confirmation_available"] = bool(prior and prior["status"] == expected_prior)
        if status == "USER_CONFIRMED" and prior is None and (target := _scope_rebind_target(scope, claims)):
            scope["scope_rebind_claim_id"] = target["id"]
    return claims


def _pending_source_pair(row, operation, claims):
    revision = row.semantic_turns[-1]["raw_turn"]["revision"]
    pair = row.source_pair_reviews.get((operation, revision))
    if pair is None:
        return None
    pending = {item["id"] for item in claims if item["status"] == "REVIEW_REQUIRED"}
    return pair if all(claim_id in pending for claim_id in pair.claim_ids) else None


def _budget_attribution_sources(turn, claims, report):
    revision = turn["raw_turn"]["revision"]
    priors = {item["id"]: item for item in claims if item["field"] == "cost_max" and item["confirmed_at"]}
    for edit in turn.get("edits", ()):
        operation = edit.get("requires")
        if edit["status"] == "CONFLICTING_EDITS":
            operation = {"replace": "confirm_correction", "retract": "withdraw_evidence"}.get(edit["operation"])
        if operation not in {"confirm_correction", "withdraw_evidence"} or report.operation not in {None, operation}:
            continue
        ids = edit.get("prior_claim_ids", ())
        if len(ids) != 1 or (prior := priors.get(ids[0])) is None:
            continue
        draft = None
        if edit.get("requires") == "confirm_correction":
            drafts = [
                item for item in claims if item["field"] == "cost_max" and item.get("source_revision") == revision
                and item["source"] == edit["target"]["source"]
                and ((item.get("metadata") or {}).get("revision_binding") or {}).get("prior_claim_id") == prior["id"]
            ]
            if len(drafts) == 1:
                [draft] = drafts
                if report.amount is not None and (draft["unit"] != "yuan" or evidence_number(draft) != report.amount):
                    continue
        yield turn, edit, prior, draft


def pending_budget_attribution(row, report, claims):
    if not report.third_party:
        return None
    recent_turns = row.semantic_turns[-2:] if report.operation else row.semantic_turns[-1:]
    sources = [
        source for turn in recent_turns
        if turn["raw_turn"]["session_instance"] == row.instance
        and turn["raw_turn"]["authority_generation"] == row.authority_generation
        for source in _budget_attribution_sources(turn, claims, report)
    ]
    if len(sources) != 1:
        return None
    [(turn, edit, prior, draft)] = sources
    latest = recent_turns[-1]
    revision = turn["raw_turn"]["revision"]
    latest_text = next(item["text"] for item in reversed(row.dialogue) if item["role"] == "user")
    target = edit["target"]
    if report.operation is None and (len(latest["edits"]) != 1 or revision != row.revision
                                     or latest_text.strip().rstrip("。！!").strip() != target["source"]):
        return None
    if turn is not latest and ("预算" in latest_text or any(frame["concept"] == "cost" for frame in latest["frames"])):
        return None
    prior_id = prior["id"]
    operation = edit.get("requires")
    if operation == "withdraw_evidence":
        if revision != row.revision or row.focus != f"confirm_withdrawal:{prior_id}":
            return None
    elif not draft or draft["status"] != "PROVISIONAL" or draft["prior_ids"] != [prior_id]:
        return None
    key = (prior["field"], prior["subject"])
    independent_challenge = turn.get("open_quantity_target") == key or any(
        frame.get("challenges_measurement") and (frame["concept"], frame["subject"]) == key
        and frame["span"] != target["span"] for frame in turn.get("frames", ())
    ) or any(other is not edit and prior_id in other.get("challenged_claim_ids", ()) for other in turn["edits"])
    return {"actor": report.actor, "target": target, "target_revision": revision, "operation": operation,
            "evidence_id": prior_id, "draft_id": draft["id"] if draft else None, "authority": "NONE",
            "clears_measurement_challenge": not independent_challenge}


def active_claims(claims):
    return [item for item in claims if item["status"] in {"USER_CONFIRMED", "EXTERNALLY_VERIFIED"}
            and item["kind"] != "previous"
            and (item["kind"] != "conditional" or item["field"] == "move_if_onsite_max")]


def _independent_allocation_previews(row, active):
    if not row.previous_gate:
        return []
    bound_revisions = [item.get("source_revision") or 0 for item in active
                       if (item["field"] in BOUNDS and evidence_number(item) is not None)
                       or item["kind"] in {"resource_capacity", "route_bound"}]
    spans = []
    for turn in row.semantic_turns:
        revision = turn.get("raw_turn", {}).get("revision")
        plan = turn.get("collective_plans")
        for reading in (*turn.get("collective_allocations", ()), *((plan,) if plan else ())):
            if "separate_request" in reading["sources"] and any(prior < revision for prior in bound_revisions):
                spans.append((revision, reading["sources"]["supply"]["span"]))
    return spans


def _has_joint_cap(claims):
    return any(claim["field"] == "rent_parking_max" and not claim["subject"]
               and claim["status"] not in {"DISMISSED", "SUPERSEDED", "WITHDRAWN", "OBSOLETE"}
               for claim in claims)


def blocking_constraints(claims):
    """Unresolved hard obligations cannot disappear from the projection."""
    replaced = {c["replaces_proposal"] for c in claims if c.get("replaces_proposal") and c["confirmed_at"]}
    relevant = [c for c in claims if c["field"] in set(BOUNDS) | {"move_if_onsite_max"}
                and c["kind"] not in {"previous", "estimate"}
                and c["status"] not in {"DISMISSED", "SUPERSEDED", "WITHDRAWN"}
                and c.get("id") not in replaced
                and not (c["status"] == "OBSOLETE" and c.get("walk_attribution_review"))]
    confirmed = {"USER_CONFIRMED", "EXTERNALLY_VERIFIED"}
    exceptions = [c for c in relevant if c["field"] == "move_if_onsite_max"]
    exception = exceptions[0] if len(exceptions) == 1 else None
    # Only the existing explicitly supported relocation exception is executable.
    def companion(c, field, value):
        return (exception is not None and c["kind"] == "conditional" and c["field"] == field
                and not c["subject"].strip() and c["confirmed_at"] is not None
                and c["status"] in confirmed | {"UNKNOWN"}
                and bool(exception["source"].strip()) and c["source"].endswith(exception["source"])
                and evidence_number(c) == value)
    valid_exception = bool(exception and exception["kind"] == "conditional"
                           and exception["status"] in confirmed and not exception["subject"].strip()
                           and evidence_number(exception) is not None
                           and any(c["field"] == "move_allowed" and c["kind"] != "conditional"
                                   and c["status"] in confirmed and not c["subject"].strip()
                                   and evidence_number(c) == 0 for c in relevant)
                           and any(companion(c, "onsite_max", evidence_number(exception)) for c in relevant)
                           and any(companion(c, "move_allowed", 1) for c in relevant))
    blocked = []
    for c in relevant:
        if c["field"] == "move_if_onsite_max":
            if not valid_exception:
                blocked.append(c)
        elif c["kind"] == "conditional":
            if not (valid_exception and (companion(c, "onsite_max", evidence_number(exception))
                                        or companion(c, "move_allowed", 1))):
                blocked.append(c)
        elif (c["status"] not in confirmed or c["subject"].strip() or evidence_number(c) is None):
            blocked.append(c)
    return blocked


def option_id(label):
    return "o-" + sha256(normalize("NFC", label.strip()).encode()).hexdigest()[:18]


class ConversationHub:
    def __init__(self, *, hub=None, parser=interpret, records=None, candidate_parsers=None, release_candidate_parsers=None,
                 fact_cache=None, clock=None):
        self.hub = hub or DecisionHubV05()
        self._parse = parser
        self.records = records
        self.candidate_parsers = candidate_parsers if candidate_parsers is not None else ParserRegistry()
        self.release_candidate_parsers = (release_candidate_parsers if release_candidate_parsers is not None
                                          else self.candidate_parsers)
        self.fact_cache = fact_cache
        self._clock = clock if clock is not None else lambda: datetime.now(UTC)
        self.feedback = FeedbackLab(clock=self._clock)
        self._lock = RLock()
        self._sessions = OrderedDict()
        self._generation = 0
        self._pending = {}
        self._legacy_ids = set()
        self._cancelled = {}
        self._reject_client_starts_until = 0

    def status(self, *, current=False, release=False):
        return {"conversation_version": VERSION if current else LEGACY_VERSION, "engine_version": self.hub.hub_version,
                "local_model": {"enabled": False, "status": "LOCAL_AI_DISABLED"},
                "cognition": {"version": COGNITION_VERSION if release else PARSER_VERSION,
                              "coverage": "SCOPED_COMPOSITION_AND_REVISION" if release else "BOUNDED_RULES",
                              "network": "OFFLINE", "open_language": "NOT_ESTABLISHED"},
                "purpose_consent": PurposeConsent().status(), "external_verification": "NOT_CONNECTED",
                "knowledge_network": knowledge_network_status(),
                "cross_end": self.capabilities(), "execution_available": False}

    @staticmethod
    def capabilities():
        path = Path(__file__).resolve().parents[3] / "mobile" / "src" / "platform-capabilities.json"
        if not path.is_file():
            return {"platform_version": LEGACY_VERSION, "cross_end_contract": "UNAVAILABLE"}
        return json.loads(path.read_text(encoding="utf-8"))

    def _read_language(self, text, *, release, **context):
        if release and self._parse is interpret:
            return interpret(text, compose=True, **context)
        return self._parse(text, **context)

    def _expire(self):
        now = monotonic()
        for key in list(self._sessions):
            if now - self._sessions[key].touched >= SESSION_TTL:
                self._sessions.pop(key)
        for sid in list(self._cancelled):
            if self._cancelled[sid] <= now:
                del self._cancelled[sid]

    def _read(self, sid, revision, session_instance=None, *, check_reuse=True, allow_withdrawn=False,
              withdraw_instance=False, allow_query=False):
        self._expire()
        row = self._sessions.get(sid)
        if row is None or (row.protocol == VERSION and row.instance != session_instance):
            raise KeyError("Session expired")
        if row.protocol == LEGACY_VERSION and session_instance is not None:
            raise KeyError("Session protocol mismatch")
        if self._is_query(row) and not allow_query:
            raise PermissionError("试算仅供核对、复算和保存为历史记录。")
        if row.temporary_analysis_withdrawn and not allow_withdrawn:
            raise ValueError(_TEMPORARY_ANALYSIS_ENDED)
        if row.revision != revision and not (withdraw_instance and row.release and 1 <= revision < row.revision):
            raise ValueError("此会话已更新，请用当前版本继续。")
        if check_reuse and row.reuse_authority is not None:
            self.records.resource_for_reuse(*row.reuse_authority)
        return row

    @staticmethod
    def _pause_schedule(row, reason, *, retain_on_rollover=False):
        tracked = row.tracked_schedule
        if tracked is None:
            return
        row.schedule_resume_draft = None
        today = datetime.now(UTC).date()
        rollover = (retain_on_rollover or reason == "DATE_OR_AUTHORITY_CHANGED") and tracked.as_of < today
        payment_review = reason in _PAYMENT_REVIEW_PAUSES and tracked.as_of == today
        if ((rollover or payment_review) and not tracked.funding_dependencies
                and tracked.authority_generation == row.authority_generation
                and row.reuse_authority is None
                and tracked.proposal.get("schedule_origin") == "STRUCTURED"
                and tracked.request.calendar_start is not None):
            row.schedule_resume_draft = {**tracked.request.model_dump(mode="json"), "confirmed": False}
        row.tracked_schedule = None
        row.schedule_pause = reason

    def _update(self, row):
        if row.reuse_authority is not None:
            self.records.resource_for_reuse(*row.reuse_authority)
        tracked = row.tracked_schedule
        if tracked and (tracked.as_of != self._schedule_as_of(tracked.funding_dependencies)
                        or tracked.authority_generation != row.authority_generation):
            self._pause_schedule(row, "DATE_OR_AUTHORITY_CHANGED")
        elif tracked and any(row.semantic_turns[-1]["raw_turn"]["revision"] != dependency.source_revision
                             for dependency in tracked.funding_dependencies):
            self._pause_schedule(row, "CURRENT_FUNDING_SOURCE_REQUIRED")
        if row.analysis is not None and self._pool_analysis_expired(row):
            row.selected_option_id = None
            row.selected_plan = None
            self._compute(row)
        _expire_option_replacement(row)
        row.touched = monotonic()
        result = self._view(row)
        self._sessions[row.session_id] = row
        self._sessions.move_to_end(row.session_id)
        while len(self._sessions) > MAX_SESSIONS:
            self._sessions.popitem(last=False)
        return deepcopy(result)

    def start(self, question, *, use_local_model=False, session_id=None, cancel_nonce=None, current=False,
              release=False):
        current = current or release
        protocol = VERSION if current else LEGACY_VERSION
        nonce = cancel_nonce if current else session_id
        # v8 always uses a server address. Legacy clients require a one-time
        # echo of their supplied identifier for the live-session handshake.
        sid = uuid4().hex if current or session_id is None else session_id
        reservation = (protocol, nonce or sid)
        with self._lock:
            self._expire()
            if reservation in self._cancelled or (nonce is not None and monotonic() < self._reject_client_starts_until):
                raise KeyError("Session invalidated")
            if reservation in self._pending or len(self._pending) >= MAX_SESSIONS:
                raise ValueError("此对话标识已在使用或暂时无法开始新对话。")
            if not current and session_id is not None:
                if self.records is not None:
                    self.records.reserve_legacy_session(session_id)
                else:
                    if session_id in self._legacy_ids:
                        raise KeyError("Session invalidated")
                    if len(self._legacy_ids) >= MAX_LEGACY_SESSION_IDS:
                        raise ValueError("旧版会话标识容量已满，请使用 v0.8。")
                    self._legacy_ids.add(session_id)
            generation = self._generation
            self._pending[reservation] = generation
        try:
            base = DecisionStateV05.model_validate(self.hub.start(question)["state"])
            reading = self._read_language(question, release=release)
            row = Conversation(sid, base, reading["domain"], protocol=protocol, release=release,
                               authority_generation=generation, cancel_nonce=nonce)
            self._ingest(row, question, reading, use_local_model)
            row.knowledge = discover_knowledge(question, semantic=row.semantic_turns[-1] if row.release else None)
            with self._lock:
                if generation != self._generation or reservation in self._cancelled:
                    raise KeyError("Session invalidated")
                return self._update(row)
        finally:
            with self._lock:
                self._pending.pop(reservation, None)

    def _ingest(self, row, raw_text, reading, legacy_model_requested, *, mixed_report=None):
        text = mixed_report.remainder if mixed_report else raw_text
        source_day = self._clock().astimezone(UTC).date() if row.release else None
        row.local_receipt = {
            "status": "LEGACY_REQUEST_RETIRED" if legacy_model_requested else "LOCAL_AI_DISABLED",
            "notice": "旧模型参数已退役。本轮使用自主离线解析。" if legacy_model_requested else None,
        }
        if row.release and (self._is_query(row) or not row.semantic_turns and query_entry(raw_text)):
            index = len(row.semantic_turns)
            raw = RawTurn(raw_text, row.instance, row.revision + bool(index), index, row.authority_generation)
            row.semantic_turns.append({"query_profile": True, "version": QUERY_VERSION, "coverage": "HYPOTHETICAL",
                                       "raw_turn": raw.describe(), "frames": [],
                                       "relations": [], "references": [], "obligations": [], "candidates": [],
                                       "unknowns": [], "edits": []})
            row.dialogue.append({"role": "user", "text": raw_text})
            return
        turn = reading.get("semantic", {
            "version": PARSER_VERSION, "coverage": "BOUNDED_RULES",
            "obligations": [], "candidates": [], "unknowns": [],
        })
        prior_claims = public_claims(row) if row.release else []
        pending_attributions = []
        if row.protocol == VERSION:
            index = len(row.semantic_turns)
            raw_turn = RawTurn(raw_text, row.instance, row.revision + bool(index), index, row.authority_generation)
            raw = raw_turn.describe()
            if row.release and index and self._parse is interpret:
                prior_texts = [item["text"] for item in row.dialogue if item["role"] == "user"]
                walk_attribution = later_walk_edit_attribution(
                    raw_text, {**turn, "raw_turn": raw}, row.semantic_turns, prior_texts, prior_claims,
                    previous_revision=row.revision,
                )
                references = set(walk_report_reference_spans(raw_text))
                if walk_attribution:
                    span = walk_attribution["report"]["span"]
                    if mixed_report and mixed_report.anchor["span"] == span:
                        mixed_report = None
                    references.add((span["start"], span["end"]))
                if references:
                    for start, end in sorted(references):
                        text = text[:start] + " " * (end - start) + text[end:]
                    reading = self._read_language(text, release=True, focus=None,
                                                  known_options=(item["label"] for item in row.options.values()),
                                                  raw_sha256=raw["raw_sha256"])
                    turn = reading["semantic"]
                if walk_attribution:
                    turn["walk_edit_attribution"] = walk_attribution
                    if walk_attribution["disposition"] == "RETIRE":
                        row.dismissed.add(walk_attribution["draft_id"])
                    pending_attributions.append(walk_attribution)
                    prior_claims = public_claims(row, pending_attributions=pending_attributions)
            registry = self.release_candidate_parsers if row.release else self.candidate_parsers
            turn = {**turn, "raw_turn": raw, "alternative_parses": registry.propose(raw_turn)}
        if row.release and ("退" in text or "修" in text):
            previous = None
            if row.semantic_turns:
                previous_text = next(item["text"] for item in reversed(row.dialogue) if item["role"] == "user")
                previous = previous_text, row.semantic_turns[-1]["raw_turn"]
            if "退" in text:
                turn.update(refund_semantics(text, turn["raw_turn"], previous=previous))
            if "修" in text:
                turn.update(vendor_quote_semantics(text, turn["raw_turn"], previous=previous))
        if row.release and "插座" in text:
            previous_turn = row.semantic_turns[-1] if row.semantic_turns else None
            turn.update(outlet_count_semantics(raw_text, turn, previous=previous_turn))
        if row.release and "迟到" in text:
            previous_turn = row.semantic_turns[-1] if row.semantic_turns else None
            active = {item["id"] for item in active_claims(prior_claims) if item["field"] == TARDINESS_FIELD}
            readings = tardiness_semantics(text, turn["raw_turn"], source_day, previous=previous_turn, active_claim_ids=active)
            if readings:
                turn.update(readings, calendar_reference=CalendarReference(day=source_day.isoformat(),
                                                                            source_revision=raw_turn.revision).model_dump())
        if row.release and row.semantic_turns and row.semantic_turns[-1].get("hard_consequences"):
            previous_text = next(item["text"] for item in reversed(row.dialogue) if item["role"] == "user")
            attribution = later_consequence_attribution(raw_text, turn, previous_text, row.semantic_turns[-1])
            if attribution:
                turn.update(consequence_attribution=attribution, obligations=[], unknowns=[], claim_candidates=[], clarification=None)
                row.cutoff = datetime.now(UTC).isoformat()
                row.semantic_turns.append(turn)
                row.dialogue.append({"role": "user", "text": raw_text})
                return
        if row.release and row.semantic_turns and (disposition := scope_deactivation_candidate(
            raw_text, raw["raw_sha256"], prior_claims, row.semantic_turns[-1]["raw_turn"]["revision"],
        )):
            targets, review = disposition
            turn.update(obligations=[], unknowns=[], claim_candidates=[], clarification=None)
            for prior in targets:
                if prior["confirmed_at"]:
                    row.measurement_challenges.setdefault((prior["field"], prior["subject"]), []).append(raw["revision"])
                else:
                    binding = prior["metadata"]["scope_narrowing"]
                    row.dismissed_scope_candidates[binding["candidate_id"]] = prior["source_revision"]
                    row.dismissed.add(prior["id"])
            if "prior" in review:
                target = review["target"]
                obligation = occurrence(target["source"], target["span"]["start"], field="scope_deactivation",
                                        subject="", hard=True, reason="VERIFY_CONDITION")
                turn.update(scope_deactivation_review=review, obligations=[obligation], unknowns=[obligation])
            row.cutoff = datetime.now(UTC).isoformat()
            row.semantic_turns.append(turn)
            row.dialogue.append({"role": "user", "text": raw_text})
            return
        if row.release and row.semantic_turns:
            report = mixed_report.report if mixed_report else budget_report(text, turn["raw_sha256"])
        else:
            report = None
        if report:
            if attribution := pending_budget_attribution(row, report, prior_claims):
                if draft_id := attribution["draft_id"]:
                    row.dismissed.add(draft_id)
                turn["budget_edit_attribution"] = attribution
                if mixed_report:
                    attribution["report"] = mixed_report.anchor
                    pending_attributions.append(attribution)
                    prior_claims = public_claims(row, pending_attributions=pending_attributions)
            if mixed_report is None:
                # An isolated attribution supplies no measurement or independent edit.
                for key in ("frames", "candidates", "claim_candidates", "relations", "edits", "references",
                            "obligations", "unknowns"):
                    turn[key] = []
                turn["clarification"] = None
                bind_option_pairs(text, turn, row.semantic_turns, row.options.values())
                row.cutoff = datetime.now(UTC).isoformat()
                row.semantic_turns.append(turn)
                row.dialogue.append({"role": "user", "text": raw_text})
                return
        scope_draft = None
        if prior_claims and (scope_candidate := scope_narrowing_candidate(
                raw_text, prior_claims, turn["raw_sha256"], allow_provisional=row.release)
                or scope_narrowing_candidate(text, prior_claims, turn["raw_sha256"])):
            scope_candidate["id"] = _sha({
                "session_instance": row.instance, "source_revision": raw_turn.revision,
                "scope": scope_candidate,
            })[:24]
            turn["scope_narrowing_candidates"] = [scope_candidate]
            if scope_candidate.get("prior_status"):
                target, included = scope_candidate["target"], scope_candidate["included"]
                if row.release and _source_matches(raw_text, target, raw["raw_sha256"]):
                    scope_draft = _scope_evidence(scope_candidate, raw)
                    start, end = target["span"]["start"], included["span"]["end"]
                    turn["obligations"].append(occurrence(
                        raw_text[start:end], start, field=scope_draft["field"], subject="",
                        hard=True, condition=included["source"], reason="VERIFY_CONDITION",
                    ))
        route_hold = None
        route_origins = set()
        conditioned_walk_sources = set()
        if row.release and turn.get("edits") and "frames" in turn:
            inactive = {(claim.get("source_revision"), claim["source"], claim["field"])
                        for claim in prior_claims
                        if claim["status"] in {"SUPERSEDED", "WITHDRAWN", "DISMISSED", "OBSOLETE"}}
            route_origins = self._active_route_review_origins(prior_claims, row.semantic_turns)
            if "步行上限" in text:
                conditioned_walk_sources = apply_walk_revision_conditions(raw_text, turn)
                prior_texts = [item["text"] for item in row.dialogue if item["role"] == "user"]
                review, route_hold = route_revision_context(raw_text, turn, row.semantic_turns, prior_texts, inactive,
                                                           confirmed_route_scope=bool(route_origins))
                if review:
                    turn["route_scope_review"] = review
                if route_hold and "attribution" in route_hold:
                    for frame in turn["frames"]:
                        if frame["span"] == route_hold["target"]["span"]:
                            frame["epistemic"] = "REPORTED" if route_hold["reason"] == "ATTRIBUTED_REVISION" else "UNKNOWN"
                            frame.pop("challenges_measurement", None)
            link_edits(turn, row.semantic_turns, inactive - route_origins)
        budget_edits = prepare_budget_edits(text, turn) if row.release else {}
        protected_budget_sources = {text[start:end] for start, end in budget_edits}
        challenge_keys = {(frame["concept"], frame["subject"]) for frame in turn.get("frames", ())
                          if frame.get("challenges_measurement")}
        row.cutoff = datetime.now(UTC).isoformat()
        if row.release and row.semantic_turns:
            prior_texts = [item["text"] for item in row.dialogue if item["role"] == "user"]
            if ("币种" in raw_text and len(row.ledger.entries) < MAX_CLAIMS and not _has_joint_cap(prior_claims)
                    and (currency := joint_currency_candidate(
                raw_text, raw, prior_texts, row.semantic_turns, row.blockers,
            ))):
                turn["joint_currency_review"] = currency
                for key in ("obligations", "unknowns"):
                    turn[key] = [item for item in turn.get(key, ()) if item["reason"] != "VERIFY_JOINT"]
                if not turn["obligations"]:
                    turn["clarification"] = None
                bind_option_pairs(raw_text, turn, row.semantic_turns, row.options.values())
                row.semantic_turns.append(turn)
                row.dialogue.append({"role": "user", "text": raw_text})
                return
            if unit_review := named_unit_followup(raw_text, raw, prior_texts[-1], row.semantic_turns[-1]["raw_turn"]):
                turn["named_unit_review"] = unit_review
            weekly_followup = weekly_followup_candidate(raw_text, raw, prior_texts, row.semantic_turns, prior_claims)
            if weekly_followup:
                if weekly_followup["prior"]["claim_status"] == "PROVISIONAL":
                    row.dismissed.add(weekly_followup["prior"]["claim_id"])
                    turn["weekly_limit_disposition"] = weekly_followup
                else:
                    qualification = weekly_followup["qualification"]
                    turn["weekly_limit_withdrawal_review"] = weekly_followup
                    turn["obligations"] = [occurrence(qualification["source"], qualification["span"]["start"],
                        field="weekly_limit_withdrawal", subject="", hard=True, reason="VERIFY_REVISION")]
                bind_option_pairs(raw_text, turn, row.semantic_turns, row.options.values())
                row.semantic_turns.append(turn)
                row.dialogue.append({"role": "user", "text": raw_text})
                return
            if softening := obligation_softening_candidate(raw_text, raw, row.semantic_turns, prior_texts, row.blockers):
                if len(row.ledger.entries) < MAX_CLAIMS or self._confirmed_half_day_goal(prior_claims):
                    turn["obligation_softening_review"] = softening
                bind_option_pairs(raw_text, turn, row.semantic_turns, row.options.values())
                row.semantic_turns.append(turn)
                row.dialogue.append({"role": "user", "text": raw_text})
                return
        if (row.release and row.semantic_turns
                and not any(obligation["hard"] for obligation in turn["obligations"])
                and (replacement := _option_replacement_readback(row, raw_text, raw))
                and row.can_register_option(option_id(replacement["new"]["source"]), replacement["new"]["source"])):
            turn["option_replacement_review"] = {**replacement, "source_revision": raw["revision"]}
            bind_option_pairs(raw_text, turn, row.semantic_turns, row.options.values())
            row.semantic_turns.append(turn)
            row.dialogue.append({"role": "user", "text": raw_text})
            return
        names = reading["options"]
        if not names and not row.options:
            names = DEFAULT_OPTIONS.get(row.domain, ())
        for label in names:
            if isinstance(label, str) and 0 < len(label.strip()) <= 100 and len(row.options) < 24:
                label = label.strip()
                for prefix in ("选「", "选择「", "选『", "选择『"):
                    if label.startswith(prefix):
                        label = label[len(prefix):]
                        break
                label = label.strip("「」『』“”")
                if not label:
                    continue
                key = option_id(label)
                if row.can_register_option(key, label):
                    row.options.setdefault(key, {"id": key, "label": label, "status": "PROVISIONAL"})
        raw = []
        source_metadata = {"source_identity": "current_user", "channel": "user_self_report",
                           "version": turn["version"]}
        softening_phrases = softening_request_phrases(raw_text) if row.release else ()
        for item in reading["claims"]:
            if item["field"] == "goal" and any(phrase in item["source"] for phrase in softening_phrases):
                continue
            if (item["kind"] == "revision" and item["field"] == "duration_walk_max"
                    and item["source"] in conditioned_walk_sources):
                continue
            if (item.get("source") and item["source"] in text and item["source"] not in protected_budget_sources
                    and all(len(str(v)) <= 400 for v in item.values())):
                role = item["kind"]
                kind = "estimate" if role == "estimate" else "assumption" if role in {"conditional", "scenario_score"} else "fact"
                raw.append({**item, "kind": kind, "role": role, "metadata": source_metadata})
                subject = item["subject"].strip()
                if subject and len(subject) <= 100 and len(row.options) < 24:
                    key = option_id(subject)
                    if row.can_register_option(key, subject):
                        row.options.setdefault(key, {"id": key, "label": subject, "status": "PROVISIONAL"})
        if row.release:
            bind_option_pairs(text, turn, row.semantic_turns, row.options.values())
            previous_resource = None
            if row.semantic_turns and row.semantic_turns[-1].get("resource_source_day"):
                prior_text = next(message["text"] for message in reversed(row.dialogue) if message["role"] == "user")
                previous_resource = prior_text, row.semantic_turns[-1]
            earlier_pool, current_pool = resource_pool_drafts(
                raw_text, turn, row.options.values(), prior_claims, source_day, source_metadata, previous_resource,
            )
            capacity = next((item["field"] for item in current_pool if item["role"] == "resource_capacity"), None)
            challenge_keys.update(challenged_collective_demands(raw_text, turn, prior_claims, capacity))
            if earlier_pool:
                row.ledger = draft_claims(row.ledger, earlier_pool, dismissed=row.dismissed,
                                          source_revision=row.semantic_turns[-1]["raw_turn"]["revision"])
            raw.extend(current_pool)
            for proposal, binding in bind_edits(text, turn, prior_claims, budget_edits):
                raw = [item for item in raw if item["role"] != "revision" or any(
                    item[key] != proposal[key] for key in ("source", "field", "subject")
                )]
                raw.append({**proposal, "kind": "fact", "role": "revision",
                            "metadata": {**source_metadata, "revision_binding": binding}})
            review = turn.get("route_scope_review")
            held = review["current"] if review else route_hold
            if held:
                target, duration = held["target"], held["duration"]
                attributed = route_hold is not None and "attribution" in route_hold
                scoped = [item for item in raw if not (
                    item["field"] == "duration_walk_max" and item["role"] == "revision" and not item["subject"]
                    and item["source"] == target["source"] and item["value"] == duration["lower"]
                    and item["unit"] == duration["unit"] and (attributed or not item["metadata"].get("revision_binding"))
                )]
                if len(scoped) != len(raw):
                    raw = scoped
                    if review:
                        review["generic_draft_withheld"] = True
                    else:
                        turn["route_revision_hold"] = route_hold
                    for edit in turn["edits"]:
                        if edit["target"] == target:
                            edit.update(status="UNRESOLVED_TARGET", needs_target=not attributed)
            if route_origins:
                withheld = [item for item in raw if item["field"] == "duration_walk_max" and item["role"] == "revision"
                            and not item["subject"] and not item["metadata"].get("revision_binding")]
                if withheld:
                    raw = [item for item in raw if item not in withheld]
                    sources = {item["source"] for item in withheld}
                    for edit in turn.get("edits", ()):
                        if edit["target"]["source"] in sources:
                            edit.update(status="UNRESOLVED_TARGET", needs_target=True)
            resolve_pair = (lambda offset: reference_pair_at(turn, offset)) if row.retired_option_ids else None
            drafts = draft_historical(text, row.options.values(), source_day, raw_turn.revision, resolve_pair=resolve_pair,
                                      reported_spans=reported_complement_spans(turn), **historical_scope(row))
            turn["scoped_budget_spans"] = [
                {"start": binding.start, "end": binding.end}
                for item in drafts if item["role"] == "historical_budget"
                for binding in (item["metadata"]["history"],)
            ]
            scoped_sources = {item["source"] for item in drafts}
            raw = [item for item in raw if item["source"] not in scoped_sources]
            if drafts and "calendar_reference" not in turn:
                turn["calendar_reference"] = CalendarReference(day=source_day.isoformat(),
                                                               source_revision=raw_turn.revision).model_dump()
            for item in drafts:
                item["metadata"] = {**source_metadata, **item["metadata"], "calendar_reference": turn["calendar_reference"]}
            raw.extend(drafts)
            resource_drafts = draft_resource_claims(text, metadata=source_metadata, prior_claims=prior_claims, semantic=turn)
            raw = detach_resource_claims(raw, turn, resource_drafts)
            raw.extend(bind_resource_edits(turn, prior_claims, resource_drafts))
            recent_target = row.semantic_turns[-1].get("open_quantity_target") if row.semantic_turns else None
            open_claims = open_quantity_command(text, turn, prior_claims, recent_target=recent_target,
                                                description_source=raw_text)
            if open_claims is not None:
                raw = [{**claim, "metadata": {**source_metadata, **claim.get("metadata", {})}}
                       for claim in open_claims]
                if target := turn.get("open_quantity_target"):
                    challenge_keys.add(target)
            if scope_draft:
                raw.append(scope_draft)
                challenge_keys.add((scope_draft["field"], ""))
            edits = turn.get("edits", ())
            bind_resource_pool_retractions(raw_text, turn, prior_claims, source_day)
            conflicting_sources = conflicting_edits(edits)
            if conflicting_sources:
                raw = [item for item in raw if item["role"] != "revision" or item["source"] not in conflicting_sources]
            challenged = {cid for edit in edits for cid in edit.get("challenged_claim_ids", ())}
            challenge_keys.update((claim["field"], claim["subject"]) for claim in prior_claims
                                  if claim["id"] in challenged)
            if any(relation["kind"] == "condition" for relation in turn.get("relations", ())):
                turn["condition_rules"] = compile_conditions(turn, row.options.values(), text=text, reference_pair=turn["reference_pair"])
                if "加班" in raw_text and "答疑" in raw_text:
                    prior_texts = (item["text"] for item in row.dialogue if item["role"] == "user")
                    if cancellation := conditional_cancellation_candidate(raw_text, turn, row.semantic_turns, prior_texts):
                        turn["conditional_cancellation_review"] = {**cancellation, "source_revision": raw_turn.revision}
        if row.release:
            bind_counted_windows(raw_text, turn)
            for key in challenge_keys:
                row.measurement_challenges.setdefault(key, []).append(raw_turn.revision)
        obsolete = {item["id"] for item in prior_claims if item["status"] == "OBSOLETE" or (
            item["status"] == "PROVISIONAL" and (item["field"], item["subject"]) in challenge_keys
            and (item["kind"] in {"open_quantity", "scope_narrowing"} or (item.get("metadata") or {}).get("revision_binding")))}
        obsolete.update(attribution["draft_id"] for attribution in _edit_attributions(row.semantic_turns)
                        if attribution.get("disposition") == "REVIEW")
        row.ledger = draft_claims(row.ledger, raw, origin="USER", dismissed=row.dismissed | obsolete,
                                  source_revision=raw_turn.revision if row.release else None)
        row.ledger = draft_scenario_claims(row.ledger, text, (item["label"] for item in row.options.values()),
                                          metadata=source_metadata, dismissed=row.dismissed, intervals=row.release)
        row.semantic_turns.append(turn)
        row.dialogue.append({"role": "user", "text": raw_text})
        if row.release and {"route_scope_review", "outlet_count_revision", "historical_tardiness_revision"} & turn.keys():
            self._stage_source_pair_reviews(row)

    def _withdraw_temporary_analysis(self, row, text):
        revision = row.revision + 1
        raw = RawTurn(text, row.instance, revision, 0, row.authority_generation).describe()
        target = source_anchor(text.strip(), len(text) - len(text.lstrip()), raw["raw_sha256"])
        ended = Conversation(
            row.session_id, DecisionStateV05(decision_id=uuid4().hex, revision=1, question=_TEMPORARY_ANALYSIS_ENDED),
            "", protocol=row.protocol, release=True, instance=row.instance, authority_generation=row.authority_generation,
            cancel_nonce=row.cancel_nonce, revision=revision, temporary_analysis_withdrawn=True,
            dialogue=[{"role": "user", "text": text}], local_receipt={"status": "LOCAL_AI_DISABLED", "notice": None},
            semantic_turns=[{"version": PARSER_VERSION, "coverage": "CONTROL_ONLY", "raw_turn": raw,
                             "frames": [], "relations": [], "references": [], "obligations": [], "candidates": [], "unknowns": [],
                             "edits": [{"operation": "retract", "status": "CONTROL_APPLIED", "target": target}]}],
        )
        self._sessions[row.session_id] = ended
        return self._update(ended)

    def turn(self, session_id, revision, text, *, use_local_model=False, session_instance=None):
        withdrawal = _TEMPORARY_ANALYSIS_WITHDRAWAL.fullmatch(text.strip()) is not None
        query_withdrawal = text.strip().rstrip("。！!") in {"停止试算", "撤回试算"}
        with self._lock:
            row = self._read(session_id, revision, session_instance, check_reuse=False, allow_withdrawn=withdrawal,
                             withdraw_instance=withdrawal, allow_query=True)
            if row.release and (withdrawal or query_withdrawal and self._is_query(row)):
                if row.temporary_analysis_withdrawn:
                    return self._update(row)
                return self._withdraw_temporary_analysis(row, text)
            if row.reuse_authority is not None:
                self.records.resource_for_reuse(*row.reuse_authority)
            snapshot = deepcopy(row)
        if sum(item["role"] == "user" for item in snapshot.dialogue) >= MAX_TURNS:
            raise ValueError("会话已达到轮次上限，请开始新会话。")
        focus = snapshot.focus
        operation, _, target = (focus or "").partition(":")
        if operation not in _DIALOGUE_CONFIRMATIONS:
            target = None
        previous_turn = snapshot.semantic_turns[-1]
        context_was_confirmed = snapshot.context_confirmed
        was_confirmed = context_was_confirmed or previous_turn.get("resume_context_after_edit", False)
        answer = text.strip().strip("。！!")
        short_yes = answer in {"对", "是", "正确", "没错", "对的"}
        reject_correction = operation == "confirm_correction" and answer in {"不对", "不是", "不正确"}
        mixed_report = None
        language_context = {}
        if snapshot.release and self._parse is interpret:
            digest = sha256(text.encode("utf-8")).hexdigest()
            if mixed_report := mixed_budget_report(text, digest):
                language_context["raw_sha256"] = digest
        reading = self._read_language(mixed_report.remainder if mixed_report else text, release=snapshot.release,
                                      focus=None if target or mixed_report else focus,
                                      known_options=(item["label"] for item in snapshot.options.values()),
                                      **language_context)
        with self._lock:
            self._read(session_id, revision, session_instance, allow_query=True)
            # New substantive input may contain a new obligation even when parsing misses it.
            # A short answer to the exact pending claim is the only narrow exception.
            if not (target and short_yes):
                snapshot.context_confirmed = False
            snapshot.scope_phase = None
            self._ingest(snapshot, text, reading, use_local_model, mixed_report=mixed_report)
            current_turn = snapshot.semantic_turns[-1]
            if snapshot.release and (inquiry_revision := _inquiry_revision(previous_turn)):
                current_turn["inquiry_context_revision"] = inquiry_revision
            if context_was_confirmed and current_turn.get("joint_currency_review"):
                current_turn["resume_context_after_currency_confirmation"] = True
            if was_confirmed and len(current_turn.get("edits", ())) == 1:
                [edit] = current_turn["edits"]
                if (edit.get("requires") in {"confirm_correction", "withdraw_evidence"}
                        and text.strip().rstrip("。！!").strip() == edit["target"]["source"]):
                    current_turn["resume_context_after_edit"] = True
            snapshot.revision += 1
            snapshot.analysis = None
            previous_knowledge = snapshot.knowledge
            snapshot.knowledge = discover_knowledge(
                text, semantic=current_turn if snapshot.release else None)
            if snapshot.release and not snapshot.knowledge["methods"] and previous_knowledge and target and short_yes:
                snapshot.knowledge = previous_knowledge
            snapshot.selected_option_id = None
            snapshot.selected_plan = None
            snapshot.changes = []
            if target and (short_yes or reject_correction):
                item = next(c for c in public_claims(snapshot) if c["id"] == target)
                binding = (item.get("metadata") or {}).get("revision_binding")
                if reject_correction:
                    if item["status"] == "PROVISIONAL" and binding:
                        snapshot.dismissed.add(target)
                elif operation == "confirm_withdrawal":
                    snapshot.ledger = withdraw_claims(snapshot.ledger, [target], revision=snapshot.revision)
                    snapshot.context_confirmed = previous_turn.get("resume_context_after_edit", False)
                    self._compute(snapshot)
                elif item["status"] == "PROVISIONAL" and operation == "confirm_correction" and binding:
                    snapshot.ledger = confirm_claim(snapshot.ledger, target, mode="correct",
                                                    supersedes=binding["prior_claim_id"])
                    snapshot.context_confirmed = previous_turn.get("resume_context_after_edit", False)
                    self._compute(snapshot)
                elif (item["status"] == "PROVISIONAL" and item["kind"] != "historical_condition"
                      and not (item["kind"] == "revision" and item["prior_ids"])):
                    snapshot.ledger = confirm_claim(snapshot.ledger, target)
                    self._compute(snapshot)
            return self._update(snapshot)

    def confirm(self, session_id, revision, claim_ids=(), option_ids=(), accept_context=False,
                corrections=(), dismiss_claim_ids=(), *, session_instance=None):
        with self._lock:
            row = deepcopy(self._read(session_id, revision, session_instance))
            claims = {item["id"]: item for item in public_claims(row)}
            corrections = tuple(corrections)
            proposed_replacements = {item.claim_id: item.supersedes for item in corrections
                                     if getattr(item, "replace_provisional", False)}
            corrections = {item.claim_id: item.supersedes for item in corrections}
            targets = set(claim_ids) | set(corrections) | set(dismiss_claim_ids)
            if not targets <= claims.keys() or not set(option_ids) <= row.options.keys():
                raise ValueError("仅可核对本会话中显示的项目。")
            accepted = list(dict.fromkeys((*claim_ids, *corrections)))
            if set(accepted) & set(dismiss_claim_ids):
                raise ValueError("同一项不能同时确认和略过。")
            if proposed_replacements:
                available = _verified_proposal_replacements(row, claims.values())
                if (not proposed_replacements.items() <= available.keys()
                        or set(proposed_replacements.values()) & set(dismiss_claim_ids)):
                    raise ValueError("请选择来源一致且仍待核对的原草案和新数值。")
            pending_pairs = _provisional_revision_pairs(claims.values()) if row.release else []
            if any(prior["id"] in accepted and draft["id"] not in dismiss_claim_ids for draft, prior in pending_pairs):
                raise ValueError("请核对更正后的数值，或先略过该更正以保留原草案。")
            for item, possible in _competing_provisional_revisions(row, claims.values()):
                if item["id"] in accepted or (item["id"] not in dismiss_claim_ids and set(possible).intersection(accepted)):
                    raise ValueError("请明确这条更正指向哪个原数值，再确认新值。")
            for proposal in _provisional_scope_edits(claims.values()):
                binding = proposal["metadata"]["scope_narrowing"]
                if proposal["id"] in accepted:
                    raise ValueError("请通过阶段更正同时核对原数值与适用阶段。")
                if proposal["id"] in dismiss_claim_ids or binding["prior_claim_id"] in dismiss_claim_ids:
                    row.dismissed_scope_candidates[binding["candidate_id"]] = proposal["source_revision"]
                elif binding["prior_claim_id"] in accepted:
                    raise ValueError("请通过阶段更正同时核对原数值与适用阶段。")
            for key in dismiss_claim_ids:
                if claims[key]["status"] != "PROVISIONAL":
                    raise ValueError("仅可略过待核对的项目。")
                row.dismissed.add(key)
            for key in accepted:
                item = claims[key]
                if item["status"] != "PROVISIONAL":
                    raise ValueError("仅可确认待核对的项目。")
                if item["kind"] == "revision" and item["prior_ids"] and key not in corrections:
                    raise ValueError("更改已确认的条件时，请选择要替换的原条件。")
                if key in proposed_replacements:
                    row.ledger = confirm_claim(row.ledger, key, mode="replace_proposal",
                                               replaces_proposal=proposed_replacements[key],
                                               proposal_replacement_revision=available[(key, proposed_replacements[key])])
                elif key in corrections:
                    row.ledger = confirm_claim(row.ledger, key, mode="correct", supersedes=corrections[key])
                else:
                    row.ledger = confirm_claim(row.ledger, key)
            for key in option_ids:
                row.options[key]["status"] = "CONFIRMED"
            # Discarding a proposed interpretation is not itself withdrawal of a real limit.
            if any(claims[key]["field"] in set(BOUNDS) | {"move_if_onsite_max"}
                   for key in dismiss_claim_ids):
                row.context_confirmed = False
            row.context_confirmed = row.context_confirmed or accept_context
            row.revision += 1
            if row.release:
                self._record_historical_uses(row, [key for key in accepted if claims[key]["kind"] == "historical_condition"],
                                             require_evidence=False)
            row.selected_option_id = None
            row.selected_plan = None
            self._compute(row)
            return self._update(row)

    def analyze(self, session_id, revision, *, state=None, confirmed=False, session_instance=None):
        with self._lock:
            row = deepcopy(self._read(session_id, revision, session_instance))
            if state is not None:
                if not confirmed:
                    raise ValueError("请确认高级输入的来源及含义。")
                if (state.question != row.base.question or state.decision_id != row.base.decision_id):
                    raise ValueError("高级输入须属于当前会话。")
                labels = {normalize("NFC", opt["label"]).strip(): key for key, opt in row.options.items()}
                for option in state.options:
                    name = normalize("NFC", option.label).strip()
                    if not row.can_register_option(option.id, name):
                        raise ValueError("请从新决策重新核对本次已换下的方案及其依据。")
                    existing = row.options.get(option.id)
                    if (name in labels and labels[name] != option.id) or (existing and existing["label"] != option.label):
                        raise ValueError("已有方案的名称和标识须保持一致。")
                    labels[name] = option.id
                    row.options.setdefault(option.id, {"id": option.id, "label": option.label, "status": "CONFIRMED"})
                    row.options[option.id]["status"] = "CONFIRMED"
                row.context_confirmed = True
                if row.release:
                    sources = {claim["field"]: claim["value"][:400] for claim in active_claims(public_claims(row))
                               if not claim["subject"] and claim["field"] in {"goal", "deadline"}}
                    prior = row.overrides or row.base
                    echoes = {field: getattr(prior, field) for claim, field in (("goal", "intent"), ("deadline", "deadline"))
                              if claim in sources and getattr(state, field) == sources[claim]}
                    state = state.model_copy(update=echoes)
                row.overrides = state
            row.revision += 1
            row.selected_option_id = None
            row.selected_plan = None
            self._compute(row)
            return self._update(row)

    @staticmethod
    def _confirmed_half_day_goal(claims):
        return next((item for item in active_claims(claims) if item["field"] == HALF_DAY_GOAL_FIELD
                     and item["subject"] == HALF_DAY_GOAL_SUBJECT and item["value"] == "半天"
                     and (item.get("metadata") or {}).get("scope") == HALF_DAY_GOAL_SCOPE), None)

    def confirm_joint_currency(self, session_id, revision, candidate_id, source_revision,
                               prior_obligation_id, prior_source_revision, *, confirmed, session_instance):
        if confirmed is not True:
            raise PermissionError("请明确核对原合计上限及补充的币种。")
        with self._lock:
            row = deepcopy(self._read(session_id, revision, session_instance))
            if not row.release:
                raise ValueError("请在当前版本会话中核对币种。")
            turn = row.semantic_turns[-1]
            preview = turn.get("joint_currency_review")
            raw = turn["raw_turn"]
            if (not preview or turn.get("joint_currency_confirmation")
                    or (preview["currency_anchor"]["id"], raw["revision"], preview["prior"]["id"],
                        preview["prior"]["revision"]) != (candidate_id, source_revision, prior_obligation_id,
                                                          prior_source_revision)):
                raise ValueError("请选择本轮币种补充及它对应的原合计上限。")
            sources = _current_dialogue_sources(row, prior_source_revision, source_revision)
            if sources is None:
                raise ValueError("无法同时核对合计上限与币种的原文来源。")
            (prior_turn, _), (_, text) = sources
            previous_texts = [item["text"] for item in row.dialogue if item["role"] == "user"][:-1]
            if joint_currency_candidate(text, raw, previous_texts, row.semantic_turns[:-1], row.blockers) != preview:
                raise ValueError("无法同时核对合计上限与币种的原文来源。")
            if _has_joint_cap(public_claims(row)):
                raise ValueError("已有同范围合计上限，请先核对该依据。")
            original = prior_turn["raw_turn"]
            prior = preview["prior"]
            qualification = {
                "prior_obligation_id": prior_obligation_id,
                "original": {"revision": prior_source_revision, "raw_sha256": original["raw_sha256"],
                             "anchor": prior["anchor"]},
                "qualification": {"revision": source_revision, "raw_sha256": raw["raw_sha256"],
                                  "anchor": preview["currency_anchor"]},
                "amount": prior["value_anchor"], "period": prior["period_anchor"],
            }
            old_count = len(row.ledger.entries)
            row.ledger = draft_claims(row.ledger, [{
                "kind": "fact", "role": "strict_constraint" if prior["operator"] == "<" else "constraint",
                "field": "rent_parking_max", "subject": "", "value": prior["value"], "unit": "yuan/month",
                "source": prior["anchor"]["source"], "operator": prior["operator"],
                "metadata": {"source_identity": "current_user", "channel": "user_self_report",
                             "version": turn["version"], "numeric_qualification": qualification},
            }], dismissed=row.dismissed, source_revision=source_revision)
            if len(row.ledger.entries) != old_count + 1:
                raise ValueError("此币种补充已经核对。")
            claim_id = row.ledger.entries[-1].claim_id
            claim = next(item for item in public_claims(row) if item["id"] == claim_id)
            if evidence_number(claim) is None:
                raise ValueError("无法按原文金额、周期和币种建立合计上限。")
            row.ledger = confirm_claim(row.ledger, claim_id)
            turn["joint_currency_confirmation"] = {"claim_id": claim_id, "confirmed_revision": row.revision + 1}
            if row.revision == source_revision and turn.get("resume_context_after_currency_confirmation"):
                row.context_confirmed = True
            return self._revise_and_compute(row)

    def confirm_obligation_softening(self, session_id, revision, candidate_id, source_revision,
                                     prior_obligation_id, prior_source_revision, *, confirmed, session_instance):
        if confirmed is not True:
            raise PermissionError("请明确核对要改为目标的原硬条件。")
        with self._lock:
            row = deepcopy(self._read(session_id, revision, session_instance))
            if not row.release:
                raise ValueError("请在当前版本会话中核对这项更正。")
            turn = row.semantic_turns[-1]
            preview = turn.get("obligation_softening_review")
            raw = turn["raw_turn"]
            if (not preview or turn.get("softened_obligation") or raw["revision"] != source_revision
                    or (preview["target"]["id"], preview["prior"]["id"], preview["prior"]["revision"])
                    != (candidate_id, prior_obligation_id, prior_source_revision)):
                raise ValueError("请选择本轮更正及原硬条件的准确来源。")
            texts = [item["text"] for item in row.dialogue if item["role"] == "user"]
            if (raw["session_instance"] != row.instance or raw["authority_generation"] != row.authority_generation
                    or obligation_softening_candidate(texts[-1], raw, row.semantic_turns[:-1], texts[:-1], row.blockers) != preview):
                raise ValueError("无法确认该硬条件的原文来源。")
            if previous := self._confirmed_half_day_goal(public_claims(row)):
                claim_id = previous["id"]
            else:
                old_count = len(row.ledger.entries)
                row.ledger = draft_claims(row.ledger, [{
                    "kind": "fact", "role": "preference", "field": HALF_DAY_GOAL_FIELD, "subject": HALF_DAY_GOAL_SUBJECT,
                    "value": preview["target"]["source"], "unit": "", "source": texts[-1].strip(),
                    "metadata": {"source_identity": "current_user", "channel": "user_self_report",
                                 "scope": HALF_DAY_GOAL_SCOPE, "version": turn["version"]},
                }], dismissed=row.dismissed, source_revision=source_revision)
                if len(row.ledger.entries) != old_count + 1:
                    raise ValueError("这项定性目标已经确认。")
                claim_id = row.ledger.entries[-1].claim_id
                row.ledger = confirm_claim(row.ledger, claim_id)
            turn["softened_obligation"] = {"prior": preview["prior"], "preference_claim_id": claim_id}
            row.context_confirmed = False
            return self._revise_and_compute(row)

    def confirm_option_replacement(self, session_id, revision, candidate_id, source_revision, prior_option_id,
                                   *, confirmed, session_instance):
        if confirmed is not True:
            raise PermissionError("请明确核对要换下的原方案和新方案。")
        with self._lock:
            row = deepcopy(self._read(session_id, revision, session_instance))
            if not row.release:
                raise ValueError("请在当前版本会话中核对方案替换。")
            turn = row.semantic_turns[-1]
            preview = turn.get("option_replacement_review")
            raw = turn["raw_turn"]
            if (not preview or turn.get("option_replacement") or turn.get("option_replacement_review_expired")
                    or raw["revision"] != source_revision or preview["source_revision"] != source_revision
                    or preview.get("candidate_id", preview["new"]["id"]) != candidate_id):
                raise ValueError("请选择当前替换回执及其来源修订。")
            if preview["prior_id"] != prior_option_id:
                raise ValueError("请选择回执指向的原方案。")
            sources = _current_dialogue_sources(row, source_revision)
            if sources is None:
                raise ValueError("无法核对这次替换的原方案及原文来源。")
            [(_, text)] = sources
            checked = _option_replacement_readback(row, text, raw)
            if checked is None or {**checked, "source_revision": source_revision} != preview:
                raise ValueError("无法核对这次替换的原方案及原文来源。")
            label = checked["new"]["source"]
            key = option_id(label)
            if key in row.options or not row.can_register_option(key, label):
                raise ValueError("请使用尚未登记的新方案。")
            original_label = row.options[prior_option_id]["label"]
            row.retired_option_ids.add(prior_option_id)
            aliases = _specific_option_aliases(option["label"] for option in row.options.values())
            row.retired_option_labels.update(normalize("NFC", alias).strip() for alias, owner in aliases.items()
                                             if owner == original_label)
            replacement = {"id": key, "label": label, "status": row.options[prior_option_id]["status"]}
            row.options = {(key if old == prior_option_id else old): (replacement if old == prior_option_id else option)
                           for old, option in row.options.items()}
            if row.resources is not None:
                retained = [item for item in row.resources.options if item.option_id != prior_option_id]
                row.resources = row.resources.model_copy(update={"options": retained})
            if row.overrides is not None:
                row.overrides = self._retire_advanced_option_inputs(row.overrides, prior_option_id)
            self._pause_schedule(row, "OPTION_SET_CHANGED")
            row.schedule_resume_draft = None
            row.context_confirmed = False
            turn["reference_pair"] = None
            turn["option_replacement"] = {"prior_option_id": prior_option_id, "replacement_option_id": key,
                                          "source_revision": source_revision, "confirmed_revision": row.revision + 1}
            return self._revise_and_compute(row)

    @staticmethod
    def _retire_advanced_option_inputs(state, retired):
        updates = {}
        if timing := state.timing:
            option_links = {field: None for field in ("status_quo_option_id", "fallback_option_id")
                            if getattr(timing, field) == retired}
            actions = {key: value for key, value in timing.actions.items() if key != retired}
            updates["timing"] = timing.model_copy(update={**option_links, "actions": actions})
        if information := state.information:
            actions = {key: rule.model_copy(update={"option_ids": [option for option in rule.option_ids if option != retired]})
                       for key, rule in information.actions_by_signal.items()}
            fixed = {key: option for key, option in information.fixed_policy.items() if option != retired}
            updates["information"] = information.model_copy(update={
                "actions_by_signal": actions, "fixed_policy": fixed, "unrestricted_actions": False,
            })
        return state.model_copy(update=updates)

    def confirm_destination_bound(self, session_id, revision, candidate_id, *, confirmed, session_instance,
                                  prior_claim_id=None):
        if confirmed is not True:
            raise PermissionError("请明确确认目的地及步行上限的适用范围。")
        with self._lock:
            row = deepcopy(self._read(session_id, revision, session_instance))
            candidate = self._destination_bound_candidate(row, candidate_id)
            return self._confirm_route_bound(row, *candidate, prior_claim_id)

    def _destination_bound_candidate(self, row, candidate_id):
        if not row.release:
            raise ValueError("请在当前版本会话中确认路线依据。")
        current = row.semantic_turns[-1]
        frames = [frame for frame in current["frames"] if frame["id"] == candidate_id and "destination_bound" in frame]
        edits = [edit for edit in current.get("destination_edit_candidates", ())
                 if edit["destination"]["id"] == candidate_id]
        if len(frames) + len(edits) != 1:
            raise ValueError("请选择当前轮唯一的路线候选。")
        if edits:
            [edit] = edits
            originals = [frame for turn in row.semantic_turns
                         if turn["raw_turn"]["revision"] == edit["prior_source_revision"]
                         for frame in turn["frames"] if frame["id"] == edit["prior_frame_id"]]
            [original] = originals
            bound = original["destination_bound"]
            source = edit["target"]["source"]
            duration = edit["duration"]
            role = "revision"
            if not self._route_source(row, edit["prior_source_revision"], original):
                raise ValueError("请核对原始步行上限及适用范围。")
            origins = self._active_route_review_origins(public_claims(row), row.semantic_turns)
            if any((revision, text) == (edit["prior_source_revision"], original["source"])
                   for revision, text, _ in origins):
                message = next(item["text"] for item in reversed(row.dialogue) if item["role"] == "user")
                if not standalone_route_edit(message, source):
                    raise ValueError("请单独说明要更正的步行上限及适用范围。")
        else:
            [original] = frames
            bound = original["destination_bound"]
            source, duration, role = original["source"], bound["duration"], "route_bound"
        anchor = edits[0]["target"] if edits else original
        if not self._route_source(row, current["raw_turn"]["revision"], anchor):
            raise ValueError("请核对步行上限的时间、条件及适用范围。")
        return bound, duration, source, role

    @staticmethod
    def _route_source(row, revision, anchor):
        sources = _current_dialogue_sources(row, revision)
        if sources is None:
            return False
        [(turn, text)] = sources
        return route_source_allows_confirmation(text, anchor, turn["raw_turn"]["raw_sha256"])

    @staticmethod
    def _route_bound_scope(bound):
        timing = bound.get("time_scope", {}).get("source", "")
        scope = bound.get("scope", {}).get("source", "")
        return timing, scope, f"route_walk_max:{timing}:{scope}", bound["destination"]["source"]

    @staticmethod
    def _route_bound_prior(claims, field, subject, role, source_revision, prior_source):
        active = [claim for claim in active_claims(claims)
                  if (claim["field"], claim["subject"]) == (field, subject)]
        if role != "revision":
            if active:
                raise ValueError("已有同范围路线依据，请使用明确修订。")
            return None
        if len(active) != 1:
            raise ValueError("请选择同一目的地和范围内仍有效的原始路线依据。")
        [original] = active
        if not original["source_revision"] or original["source_revision"] >= source_revision:
            raise ValueError("请选择更早的原始路线依据。")
        if prior_source is not None and (
            original["status"] != "USER_CONFIRMED" or original["kind"] != "route_bound"
            or (original["source_revision"], original["source"], original["value"], original["unit"]) != prior_source
        ):
            raise ValueError("请选择回执指向的原始路线依据。")
        return original

    def _confirm_route_bound(self, row, bound, duration, source, role, prior_claim_id, *, prior_source=None):
        current = row.semantic_turns[-1]
        source_revision = current["raw_turn"]["revision"]
        _, _, field, subject = self._route_bound_scope(bound)
        original = self._route_bound_prior(public_claims(row), field, subject, role, source_revision, prior_source)
        correction = role == "revision"
        if correction:
            if original["id"] != prior_claim_id:
                raise ValueError("请选择同一目的地和范围内仍有效的原始路线依据。")
        elif prior_claim_id is not None:
            raise ValueError("已有同范围路线依据，请使用明确修订。")
        claim_id = self._draft_route_bound(row, field, subject, duration["lower"], source, source_revision,
                                           role, prior_claim_id)
        row.ledger = (confirm_claim(row.ledger, claim_id, mode="correct", supersedes=prior_claim_id)
                      if correction else confirm_claim(row.ledger, claim_id))
        return self._revise_and_compute(row)

    @staticmethod
    def _draft_route_bound(row, field, subject, value, source, source_revision, role, prior_claim_id=None, *,
                           proof=None, dismissed=()):
        metadata = {"source_identity": "current_user", "channel": "user_self_report",
                    "scope": "source-confirmed-inclusive-upper", "version": row.semantic_turns[-1]["version"]}
        if prior_claim_id is not None:
            metadata["revision_binding"] = {"prior_claim_id": prior_claim_id}
        if proof is not None:
            metadata["source_proof"] = proof
        old_count = len(row.ledger.entries)
        row.ledger = draft_claims(row.ledger, [{
            "kind": "fact", "role": role, "field": field, "subject": subject,
            "value": value, "unit": "minute", "source": source, "metadata": metadata,
        }], source_revision=source_revision, dismissed=dismissed)
        if len(row.ledger.entries) != old_count + 1:
            raise ValueError("路线依据已经提交。")
        return row.ledger.entries[-1].claim_id

    def confirm_route_scope_revision(self, session_id, revision, candidate_id, source_revision, prior_claim_id=None,
                                     *, confirmed, session_instance, prior_source=None):
        if confirmed is not True:
            raise PermissionError("请明确核对原路线的目的地、适用范围及新的步行上限。")
        if (prior_claim_id is None) == (prior_source is None):
            raise ValueError("请选择一个原始路线依据或原文草案。")
        with self._lock:
            row = deepcopy(self._read(session_id, revision, session_instance))
            bound, duration, source, original = self._route_scope_revision_candidate(row, candidate_id, source_revision)
            if prior_source is not None:
                claims = public_claims(row)
                preview = self._unconfirmed_route_source(row, claims, bound, original)
                if (preview is None or (prior_source.candidate_id, prior_source.source_revision)
                        != (preview["candidate_id"], preview["source_revision"])):
                    raise ValueError("请选择更正回执指向的原始路线草案。")
                pair = _pending_source_pair(row, _ROUTE_PAIR_CONFIRMATION, claims)
                self._commit_source_pair(row, pair, source_revision)
                return self._revise_and_compute(row)
            return self._confirm_route_bound(row, bound, duration, source, "revision", prior_claim_id, prior_source=original)

    def _unconfirmed_route_source(self, row, claims, bound, original, *, staging=False):
        _, _, field, subject = self._route_bound_scope(bound)
        revision, source, value, _ = original
        inactive = {"SUPERSEDED", "WITHDRAWN", "DISMISSED", "OBSOLETE"}
        pair = None if staging else _pending_source_pair(row, _ROUTE_PAIR_CONFIRMATION, claims)
        pair_ids = pair.claim_ids if pair else ()
        if (not staging and pair is None
                or any(claim["id"] not in pair_ids and (claim["field"], claim["subject"]) == (field, subject)
                       and (claim["status"] not in inactive or (claim["source_revision"], claim["source"]) == (revision, source))
                       for claim in claims)):
            return None
        anchor = row.semantic_turns[-1]["route_scope_review"]["prior_source"]
        if not self._route_source(row, revision, anchor):
            return None
        return {"candidate_id": anchor["id"], "source_revision": revision, "value": value, "source": source}

    def _route_scope_revision_candidate(self, row, candidate_id, source_revision):
        turn = row.semantic_turns[-1]
        review = turn.get("route_scope_review")
        if (not row.release or not review or review["outcome"] != "PRIOR_ROUTE_SCOPE_REVIEW"
                or review["source_revision"] != source_revision
                or review["current"]["target"]["id"] != candidate_id):
            raise ValueError("请选择当前路线更正回执及其来源修订。")
        bound, change = review["prior"], review["current"]
        raw = turn["raw_turn"]
        sources = _current_dialogue_sources(row, review["prior_revision"], source_revision)
        if sources is None:
            raise ValueError("无法核对这条路线更正的原文来源。")
        (prior_turn, prior_text), (current, message) = sources
        source = change["target"]["source"]
        if not standalone_route_edit(message, source):
            raise ValueError("请单独说明要更正的步行上限及适用范围。")
        anchors = (change["target"], change["marker"], change["duration"]["anchor"], change["time_scope"])
        if (current is not turn or bound["operator"] != change["operator"] or change["operator"] != "<="
                or not all(_source_matches(message, anchor, raw["raw_sha256"]) for anchor in anchors if anchor)):
            raise ValueError("无法核对这条路线更正的原文来源。")
        if any(claim["field"] == "duration_walk_max" and claim["source_revision"] == source_revision
               and claim["source"] == change["target"]["source"] for claim in public_claims(row)):
            raise ValueError("同一表达已有通用步行依据，请明确填写要更正的路线。")
        prior_anchor = review["prior_source"]
        if not (_source_matches(prior_text, prior_anchor, prior_turn["raw_turn"]["raw_sha256"])
                and complete_original_route_source(prior_text, prior_anchor)):
            raise ValueError("请核对原始路线的完整原文及适用范围。")
        original = (review["prior_revision"], review["prior_source"]["source"], bound["duration"]["lower"], "minute")
        return bound, change["duration"], source, original

    def _pending_route_confirmations(self, row, claims):
        if not row.release:
            return []
        pair = _pending_source_pair(row, _ROUTE_PAIR_CONFIRMATION, claims)
        pair_ids = pair.claim_ids if pair else ()
        free_slots = len(row.ledger.entries) < MAX_CLAIMS
        if not pair and not free_slots:
            return []
        current = row.semantic_turns[-1]
        source_revision = current["raw_turn"]["revision"]
        destination_candidates = [frame["id"] for frame in current["frames"] if "destination_bound" in frame]
        destination_candidates.extend(edit["destination"]["id"] for edit in current.get("destination_edit_candidates", ()))
        candidates = [("confirm_destination_bound", candidate_id) for candidate_id in destination_candidates] if free_slots else []
        if (review := current.get("route_scope_review")) and review["outcome"] == "PRIOR_ROUTE_SCOPE_REVIEW":
            candidates.append((_ROUTE_PAIR_CONFIRMATION, review["current"]["target"]["id"]))
        previews = {}
        for operation, candidate_id in candidates:
            try:
                prior_source = None
                replacement = None
                if operation == "confirm_destination_bound":
                    bound, duration, source, role = self._destination_bound_candidate(row, candidate_id)
                else:
                    bound, duration, source, prior_source = self._route_scope_revision_candidate(row, candidate_id, source_revision)
                    replacement = self._unconfirmed_route_source(row, claims, bound, prior_source)
                    role = "revision"
                timing, scope, field, destination = self._route_bound_scope(bound)
                prior = None if replacement else self._route_bound_prior(
                    claims, field, destination, role, source_revision, prior_source,
                )
            except ValueError:
                continue
            if any(claim["id"] not in pair_ids and (claim["field"], claim["subject"], claim["source_revision"], claim["source"]) ==
                   (field, destination, source_revision, source) for claim in claims):
                continue
            identity = (operation, field, destination, duration["lower"], source)
            if identity in previews:
                previews[identity] = None
                continue
            previews[identity] = {"operation": operation, "candidate_id": candidate_id, "source_revision": source_revision,
                                  "destination": destination, "time_scope": timing, "scope": scope,
                                  "value": duration["lower"], "source": source,
                                  "prior": {key: prior[key] for key in ("id", "value", "source")} if prior else None,
                                  **({"prior_source": replacement} if replacement else {})}
        return [preview for preview in previews.values() if preview is not None]

    @staticmethod
    def _destination_observation_key(option_id, observation):
        scope = "任何一套都" if observation.all_options else ""
        return f"route_walk_observed:{option_id}:{observation.time_scope}:{scope}", observation.destination

    def _stage_source_pair_reviews(self, row):
        turn = row.semantic_turns[-1]
        revision = turn["raw_turn"]["revision"]
        size = len(row.ledger.entries)
        if size > MAX_CLAIMS - 2:
            return
        claims = public_claims(row)
        dismissed = row.dismissed | {item["id"] for item in claims if item["status"] == "OBSOLETE"}
        staging = replace(row)
        if (review := turn.get("route_scope_review")) and review["outcome"] == "PRIOR_ROUTE_SCOPE_REVIEW":
            try:
                bound, duration, source, original = self._route_scope_revision_candidate(
                    row, review["current"]["target"]["id"], revision,
                )
            except ValueError:
                return
            if self._unconfirmed_route_source(row, claims, bound, original, staging=True) is None:
                return
            _, _, field, subject = self._route_bound_scope(bound)
            old_revision, old_source, old_value, _ = original
            if max(len(old_source), len(source)) > 400:
                return
            old = next(item["raw_turn"] for item in row.semantic_turns if item["raw_turn"]["revision"] == old_revision)
            old_proof = {"revision": old_revision, "raw_sha256": old["raw_sha256"], "anchor": review["prior_source"]}
            new_proof = {"revision": revision, "raw_sha256": turn["raw_turn"]["raw_sha256"],
                         "anchor": review["current"]["target"]}
            prior_id = self._draft_route_bound(staging, field, subject, old_value, old_source, old_revision, "route_bound",
                                               proof=old_proof, dismissed=dismissed)
            self._draft_route_bound(staging, field, subject, duration["lower"], source, revision,
                                    "revision", prior_id, proof=new_proof, dismissed=dismissed)
            operation = _ROUTE_PAIR_CONFIRMATION
        elif qualified := self._outlet_revision_sources(row, claims, staging=True):
            preview, sources = qualified
            if any(len(source["anchor"]["source"]) > 400 for source in sources):
                return
            self._draft_outlet_pair(staging, preview, sources, dismissed)
            operation = _OUTLET_PAIR_CONFIRMATION
        elif self._stage_tardiness_sources(staging, turn):
            operation = _TARDINESS_PAIR_CONFIRMATION
        else:
            return
        prior, current = staging.ledger.entries[size:]
        row.source_pair_reviews[operation, revision] = SourcePairReview(size, (prior, current))

    @staticmethod
    def _verify_staged_sources(row, entries):
        proofs = []
        for entry in entries:
            metadata = entry.claim.metadata
            proof = (metadata.source_proof or metadata.observation_source) if metadata else None
            if (proof is None or proof.revision != entry.source_revision or proof.anchor.source != entry.claim.source
                    or metadata.observation_source not in (None, proof)):
                raise ValueError("无法核对待确认记录的原文来源。")
            proofs.append(proof)
        sources = _current_dialogue_sources(row, *(proof.revision for proof in proofs))
        if sources is None or any(
                proof.raw_sha256 != turn["raw_turn"]["raw_sha256"]
                or not _source_matches(text, proof.anchor.model_dump(), proof.raw_sha256)
                for proof, (turn, text) in zip(proofs, sources, strict=True)):
            raise ValueError("无法核对待确认记录的原文来源。")

    def _commit_source_pair(self, row, pair, source_revision, *, confirmed_prior=False):
        self._verify_staged_sources(row, pair.entries)
        prior_id, current_id = pair.claim_ids
        pending = pair.entries[1:] if confirmed_prior else pair.entries
        row.ledger = EvidenceLedger(entries=(*row.ledger.entries, *pending))
        if confirmed_prior:
            row.ledger = confirm_claim(row.ledger, current_id, mode="correct", supersedes=prior_id)
        else:
            row.ledger = confirm_claim(row.ledger, current_id, mode="replace_proposal", replaces_proposal=prior_id,
                                       proposal_replacement_revision=source_revision)
        return current_id

    @staticmethod
    def _outlet_revision_sources(row, claims, *, staging=False):
        if not row.release or len(row.semantic_turns) < 2:
            return None
        pair = None if staging else _pending_source_pair(row, _OUTLET_PAIR_CONFIRMATION, claims)
        if not staging and pair is None:
            return None
        pair_ids = pair.claim_ids if pair else ()
        previous, latest = row.semantic_turns[-2:]
        receipt = latest.get("outlet_count_revision")
        if receipt is None:
            return None
        prior, current = receipt["prior"], receipt["current"]
        location, availability = prior["location"], prior["availability"]
        if not location or availability not in OUTLET_INVENTORY_FIELDS:
            return None
        if any(current[key] not in (None, prior[key]) for key in ("location", "availability")):
            return None
        others = [item for item in claims if item["id"] not in pair_ids]
        if any(same_outlet_location(item["subject"], location)
               and item["status"] not in {"SUPERSEDED", "WITHDRAWN", "OBSOLETE", "DISMISSED"}
               and outlet_field_scope(item["field"]) in {availability, "UNCLASSIFIED"} for item in others):
            return None
        sources = _current_dialogue_sources(row, receipt["prior_revision"], receipt["source_revision"])
        if sources is None:
            return None
        (prior_source, original), (current_source, update) = sources
        if prior_source is not previous or current_source is not latest:
            return None
        if any(((item.get("metadata") or {}).get("observation_source") or {}).get("revision") == receipt["source_revision"]
               for item in others):
            return None
        labels = {item["label"] for item in row.options.values()}
        old_source = outlet_source(original, previous, prior, option_labels=labels)
        new_source = outlet_source(update, latest, current, correction=True, notice=receipt["revision_notice"])
        if old_source is None or new_source is None:
            return None
        return {
            "location": location, "availability": availability,
            "prior_source": {"candidate_id": prior["anchor"]["id"], "source_revision": old_source["revision"],
                             "source": old_source["anchor"]["source"], "value": prior["value"]},
            "source": {"candidate_id": current["anchor"]["id"], "source_revision": new_source["revision"],
                       "source": new_source["anchor"]["source"], "value": current["value"]},
        }, (old_source, new_source)

    def confirm_outlet_revision(self, session_id, revision, source, prior_source, location, availability, *,
                                confirmed, session_instance):
        if confirmed is not True:
            raise PermissionError("请明确核对位置、可用性和更正后的数量。")
        with self._lock:
            row = deepcopy(self._read(session_id, revision, session_instance))
            claims = public_claims(row)
            qualified = self._outlet_revision_sources(row, claims)
            if qualified is None:
                raise ValueError("找不到可明确更正的两条插座记录。")
            preview, _ = qualified
            if ((location, availability) != (preview["location"], preview["availability"])
                    or any((choice.candidate_id, choice.source_revision) != (stored["candidate_id"], stored["source_revision"])
                           for choice, stored in ((prior_source, preview["prior_source"]), (source, preview["source"])))):
                raise ValueError("请选择当前两条原文及其共同位置和可用范围。")
            pair = _pending_source_pair(row, _OUTLET_PAIR_CONFIRMATION, claims)
            self._commit_source_pair(row, pair, source.source_revision)
            return self._revise_and_compute(row)

    @staticmethod
    def _draft_outlet_pair(row, preview, sources, dismissed):
        field = OUTLET_INVENTORY_FIELDS[preview["availability"]]
        prior_id = None
        for receipt, origin in zip((preview["prior_source"], preview["source"]), sources, strict=True):
            metadata = {"channel": "user_self_report", "source_identity": "current_user", "observation_source": origin}
            if prior_id is not None:
                metadata["revision_binding"] = {"prior_claim_id": prior_id}
            count = len(row.ledger.entries)
            row.ledger = draft_claims(row.ledger, [{
                "kind": "fact", "role": "open_quantity" if prior_id is None else "revision", "field": field,
                "subject": preview["location"], "value": receipt["value"], "unit": "item", "source": receipt["source"],
                "metadata": metadata,
            }], dismissed=dismissed, source_revision=receipt["source_revision"])
            if len(row.ledger.entries) != count + 1:
                raise ValueError("这条观察已经提交。")
            current_id = row.ledger.entries[-1].claim_id
            if prior_id is None:
                prior_id = current_id

    @staticmethod
    def _tardiness_source(row, observation, notice):
        sources = _current_dialogue_sources(row, observation["source_revision"])
        if sources is not None:
            [(turn, text)] = sources
            digest = turn["raw_turn"]["raw_sha256"]
            anchors = tuple(anchor for anchor in (
                notice, observation["period"], observation["selected_mode"], observation["amount"], observation["observation"],
            ) if anchor)
            if not all(_source_matches(text, anchor, digest) for anchor in anchors):
                raise ValueError("无法核对这条迟到记录的原文来源。")
            start = min(anchor["span"]["start"] for anchor in anchors)
            end = observation["observation"]["span"]["end"]
            if 0 < end - start <= 400 and complete_tardiness_source(
                text, start, end, turn, original=observation if notice is None else None,
            ):
                return text[start:end], digest, turn.get("calendar_reference"), start
        raise ValueError("无法核对这条迟到记录的原文来源。")

    @staticmethod
    def _tardiness_original(claims, subject, candidate_id, source_revision, prior, *, allow_preliminary=False):
        scoped = [item for item in claims if (item["field"], item["subject"]) == (TARDINESS_FIELD, subject)]
        live = [item for item in scoped if item["confirmed_at"] and item["status"] not in {"SUPERSEDED", "WITHDRAWN"}]
        if any(item["source_revision"] == source_revision
               and ((item.get("metadata") or {}).get("tardiness") or {}).get("candidate_id") == candidate_id
               for item in scoped):
            raise ValueError("这条原文已经使用，请重新陈述新的历史观察或更正。")
        if any(item["status"] == "PROVISIONAL" for item in scoped):
            raise ValueError("请先处理同月份和通勤方式的待核对记录。")
        if prior is None:
            if live:
                raise ValueError("请核对同一范围已有的原记录并明确更正。")
            return None
        prior_id = prior["observation"]["id"]
        prior_revision = prior["source_revision"]
        if allow_preliminary and not live and "scope_source_revision" not in prior and not any(
            item["source_revision"] == prior_revision
            and ((item.get("metadata") or {}).get("tardiness") or {}).get("candidate_id") == prior_id
            for item in scoped
        ):
            return None
        if len(live) != 1 or live[0]["status"] != "USER_CONFIRMED":
            raise ValueError("请选择同月份和通勤方式中仍有效的已核对原记录。")
        [original] = live
        source = (original.get("metadata") or {}).get("tardiness")
        if not source or source["candidate_id"] != prior_id or original["source_revision"] != prior_revision:
            raise ValueError("请选择回执指向的原记录。")
        return original

    def _draft_tardiness(self, row, observation, scope, notice, basis, prior_claim_id=None, *, with_source_proof=False):
        source, digest, calendar, source_start = self._tardiness_source(row, observation, notice)
        metadata = {"channel": "user_self_report", "source_identity": "current_user",
                    "version": row.semantic_turns[-1]["version"],
                    "tardiness": {"candidate_id": observation["observation"]["id"], "source_sha256": digest,
                                  "basis_candidate_id": basis["basis_candidate_id"],
                                  "basis_source_revision": basis["basis_source_revision"],
                                  "month": scope["month"], "mode": scope["mode"]}}
        if with_source_proof:
            metadata["source_proof"] = {"revision": observation["source_revision"], "raw_sha256": digest,
                                        "anchor": source_anchor(source, source_start, digest)}
        if calendar is not None:
            metadata["calendar_reference"] = calendar
            period = observation.get("period")
            if period and period["source"] in RELATIVE_TARDINESS_MONTHS:
                metadata["tardiness"]["month_source"] = CalendarMonthSource(
                    source=period["source"], start=period["span"]["start"] - source_start,
                    end=period["span"]["end"] - source_start,
                )
        if prior_claim_id:
            metadata["revision_binding"] = {"prior_claim_id": prior_claim_id}
        old_count = len(row.ledger.entries)
        row.ledger = draft_claims(row.ledger, [{
            "kind": "fact", "role": "revision" if prior_claim_id else "open_quantity", "field": TARDINESS_FIELD,
            "subject": tardiness_subject(scope["month"], scope["mode"]), "value": observation["value"],
            "unit": "day", "source": source, "metadata": metadata,
        }], dismissed=row.dismissed, source_revision=observation["source_revision"])
        if len(row.ledger.entries) != old_count + 1:
            raise ValueError("这条历史观察已经提交。")
        return row.ledger.entries[-1].claim_id

    def _stage_tardiness_sources(self, staging, turn):
        candidates = [(key, observation, prior, notice) for key, (observation, prior, notice) in
                      tardiness_confirmation_candidates(turn).items() if prior]
        if len(candidates) != 1:
            return False
        [((candidate_id, revision), observation, prior, notice)] = candidates
        subject = tardiness_subject(prior["month"], prior["mode"])
        claims = public_claims(staging, include_reviews=False)
        try:
            if self._tardiness_original(claims, subject, candidate_id, revision, prior, allow_preliminary=True):
                return False
            basis = {"basis_candidate_id": prior["observation"]["id"], "basis_source_revision": prior["source_revision"]}
            prior_id = self._draft_tardiness(staging, prior, prior, None, basis, with_source_proof=True)
            self._draft_tardiness(staging, observation, prior, notice, basis, prior_id, with_source_proof=True)
        except ValueError:
            return False
        return True

    @staticmethod
    def _tardiness_choices(row, turn):
        candidates = tardiness_confirmation_candidates(turn)
        review = row.source_pair_reviews.get((_TARDINESS_PAIR_CONFIRMATION, turn["raw_turn"]["revision"]))
        if review is None:
            return candidates
        pending = review.pending_entries(row.ledger)
        expired = {(entry.claim.metadata.tardiness.candidate_id, entry.source_revision)
                   for entry in review.entries if entry not in pending}
        return {key: candidate for key, candidate in candidates.items() if key not in expired}

    def _pending_tardiness_confirmations(self, row, claims):
        if not row.release or len(row.ledger.entries) >= MAX_CLAIMS:
            return []
        committed = {entry.claim_id for entry in row.ledger.entries}
        claims = [item for item in claims if item["id"] in committed]
        candidates = self._tardiness_choices(row, row.semantic_turns[-1])
        previews = []
        for (candidate_id, source_revision), (observation, prior, notice) in candidates.items():
            scope = prior or observation
            preliminary = {}
            try:
                original = self._tardiness_original(claims, tardiness_subject(scope["month"], scope["mode"]),
                                                    candidate_id, source_revision, prior, allow_preliminary=True)
                source, _, _, _ = self._tardiness_source(row, observation, notice)
                if prior and original is None:
                    if len(row.ledger.entries) > MAX_CLAIMS - 2:
                        continue
                    earlier_source, _, _, _ = self._tardiness_source(row, prior, None)
                    preliminary["prior_source"] = {"candidate_id": prior["observation"]["id"],
                                                   "source_revision": prior["source_revision"],
                                                   "value": prior["value"], "source": earlier_source}
            except ValueError:
                continue
            previews.append({"candidate_id": candidate_id, "source_revision": source_revision,
                             "month": scope["month"], "mode": scope["mode"], "value": observation["value"], "source": source,
                             "prior": {key: original[key] for key in ("id", "value", "source")} if original else None,
                             **preliminary})
        return previews

    def confirm_tardiness_observation(self, session_id, revision, candidate_id, source_revision, *,
                                      confirmed, session_instance, prior_claim_id=None, prior_source=None):
        if confirmed is not True:
            raise PermissionError("请明确确认迟到天数、通勤方式及记录月份。")
        with self._lock:
            row = deepcopy(self._read(session_id, revision, session_instance))
            if not row.release:
                raise ValueError("请在当前版本会话中确认历史观察。")
            turn = row.semantic_turns[-1]
            candidates = self._tardiness_choices(row, turn)
            if (candidate_id, source_revision) not in candidates:
                raise ValueError("请选择当前回执中的迟到天数及其来源修订。")
            observation, prior, notice = candidates[(candidate_id, source_revision)]
            scope = prior or observation
            subject = tardiness_subject(scope["month"], scope["mode"])
            original = self._tardiness_original(public_claims(row, include_reviews=False), subject, candidate_id, source_revision, prior,
                                                allow_preliminary=prior_source is not None)
            if prior_claim_id != (original["id"] if original else None):
                raise ValueError("请选择回执指向的原记录。")
            basis = original["metadata"]["tardiness"] if original else {
                "basis_candidate_id": candidate_id, "basis_source_revision": source_revision,
            }
            review_key = _TARDINESS_PAIR_CONFIRMATION, turn["raw_turn"]["revision"]
            staged = row.source_pair_reviews.get(review_key)
            pair = _pending_source_pair(row, _TARDINESS_PAIR_CONFIRMATION, public_claims(row)) if staged else None
            if prior_source is not None:
                if (original or prior is None
                        or (prior_source.candidate_id, prior_source.source_revision) !=
                        (prior["observation"]["id"], prior["source_revision"])):
                    raise ValueError("请选择同月同方式的原始待核对记录。")
                basis = {"basis_candidate_id": prior_source.candidate_id,
                         "basis_source_revision": prior_source.source_revision}
            if pair and prior_source is not None:
                claim_id = self._commit_source_pair(row, pair, source_revision)
            elif (staged and original and original["id"] == staged.entries[0].claim_id
                  and staged.pending_entries(row.ledger) == staged.entries[1:]):
                claim_id = self._commit_source_pair(row, staged, source_revision, confirmed_prior=True)
            elif pair and prior is None and (pair.entries[0].claim.metadata.tardiness.candidate_id,
                                              pair.entries[0].source_revision) == (candidate_id, source_revision):
                entry = pair.entries[0]
                self._verify_staged_sources(row, (entry,))
                row.ledger = EvidenceLedger(entries=(*row.ledger.entries, entry))
                claim_id = entry.claim_id
                row.ledger = confirm_claim(row.ledger, claim_id)
            else:
                if prior_source is not None:
                    prior_claim_id = self._draft_tardiness(row, prior, scope, None, basis)
                claim_id = self._draft_tardiness(row, observation, scope, notice, basis, prior_claim_id)
                if original:
                    row.ledger = confirm_claim(row.ledger, claim_id, mode="correct", supersedes=prior_claim_id)
                elif prior:
                    row.ledger = confirm_claim(row.ledger, claim_id, mode="replace_proposal", replaces_proposal=prior_claim_id,
                                               proposal_replacement_revision=source_revision)
                else:
                    row.ledger = confirm_claim(row.ledger, claim_id)
            if prior:
                selected = {**observation, "month": scope["month"], "mode": scope["mode"],
                            "period": observation["period"] or scope["period"],
                            "selected_mode": observation["selected_mode"] or scope["selected_mode"],
                            "scope_source_revision": (source_revision if observation["period"] else
                                                      scope.get("scope_source_revision", scope["source_revision"]))}
                turn["confirmed_tardiness_correction"] = {"claim_id": claim_id, "observation": selected}
            return self._revise_and_compute(row)

    @staticmethod
    def _destination_observation_value(interval):
        if (interval.kind != "fact" or interval.horizon is not None or interval.unit.strip() != "minute"
                or interval.lower is None or interval.upper is None or interval.lower < 0
                or not interval.source.strip()):
            return None
        return "..".join(format(number.normalize(), "f") for number in (interval.lower, interval.upper))

    def record_destination_observation(self, session_id, revision, option_id, observation, *,
                                       confirmed, session_instance, prior_claim_id=None):
        if confirmed is not True:
            raise PermissionError("请明确确认路线实测区间及来源。")
        with self._lock:
            row = deepcopy(self._read(session_id, revision, session_instance))
            if not row.release or row.options.get(option_id, {}).get("status") != "CONFIRMED":
                raise ValueError("请选择当前已核对的方案。")
            field, destination = self._destination_observation_key(option_id, observation)
            value = self._destination_observation_value(observation.interval)
            if value is None:
                raise ValueError("请提供有来源的分钟区间。")
            active = [item for item in active_claims(public_claims(row))
                      if (item["field"], item["subject"]) == (field, destination)]
            if [item["id"] for item in active] != ([prior_claim_id] if prior_claim_id else []):
                raise ValueError("请明确选择同方案和路线的有效原观测。")
            metadata = {"channel": "user_self_report", "source_identity": "current_user"}
            if prior_claim_id:
                metadata["revision_binding"] = {"prior_claim_id": prior_claim_id}
            old_count = len(row.ledger.entries)
            row.ledger = draft_claims(row.ledger, [{
                "kind": "fact", "role": "revision" if prior_claim_id else "route_observation",
                "field": field, "subject": destination, "value": value, "unit": "minute",
                "source": observation.interval.source, "metadata": metadata,
            }], source_revision=row.revision + 1)
            if len(row.ledger.entries) != old_count + 1:
                raise ValueError("路线观测已经提交。")
            claim_id = row.ledger.entries[-1].claim_id
            row.ledger = (confirm_claim(row.ledger, claim_id, mode="correct", supersedes=prior_claim_id)
                          if prior_claim_id else confirm_claim(row.ledger, claim_id))
            return self._revise_and_compute(row)

    @staticmethod
    def _current_scope_candidate(row, candidate_id):
        return next((item for item in row.semantic_turns[-1].get("scope_narrowing_candidates", ())
                     if item["id"] == candidate_id and candidate_id not in row.dismissed_scope_candidates), None)

    def confirm_scope_narrowing(self, session_id, revision, candidate_id, prior_claim_id, *,
                                confirmed, session_instance, confirm_prior_value=False):
        if confirmed is not True:
            raise PermissionError("请明确确认更正所指的原约束及适用阶段。")
        with self._lock:
            row = deepcopy(self._read(session_id, revision, session_instance))
            if not row.release:
                raise ValueError("请在当前版本会话中确认阶段更正。")
            claims = public_claims(row)
            drafts = [item for item in _provisional_scope_edits(claims)
                      if item["metadata"]["scope_narrowing"]["candidate_id"] == candidate_id]
            turn = row.semantic_turns[-1]
            source = None
            candidate = self._current_scope_candidate(row, candidate_id)
            if len(drafts) == 1:
                [draft] = drafts
                messages = (item["text"] for item in row.dialogue if item["role"] == "user")
                origin = next(((earlier, text) for earlier, text in zip(row.semantic_turns, messages)
                               if earlier["raw_turn"]["revision"] == draft["source_revision"]), None)
                if origin:
                    turn, source = origin
                    candidate = next((entry for entry in turn.get("scope_narrowing_candidates", ())
                                      if entry["id"] == candidate_id
                                      and candidate_id not in row.dismissed_scope_candidates), None)
            if candidate is None or candidate["prior_claim_id"] != prior_claim_id:
                raise ValueError("请选择本轮阶段更正及其对应的原约束。")
            origin_status = candidate.get("prior_status")
            provisional = origin_status == "PROVISIONAL"
            prior = scope_narrowing_prior(candidate["field"], claims, allow_provisional=provisional,
                                          allow_revision=origin_status == "USER_CONFIRMED")
            if (prior is None or prior["id"] != prior_claim_id
                    or prior["source_revision"] != candidate["prior_source_revision"]
                    or prior["status"] != ("PROVISIONAL" if provisional else "USER_CONFIRMED")):
                raise ValueError("原约束已失效，请重新核对。")
            field = f"scope_narrowing:{candidate['field']}"
            old_scopes = [item for item in claims if item["field"] == field and item["confirmed_at"]
                          and item["status"] not in {"DISMISSED", "WITHDRAWN", "SUPERSEDED", "OBSOLETE"}]
            replacement = None
            if origin_status == "USER_CONFIRMED" and len(old_scopes) == 1:
                [old] = old_scopes
                binding = old["metadata"]["scope_narrowing"]
                if (binding.get("origin_status") == origin_status and binding["prior_claim_id"] == prior_claim_id
                        and old["source_revision"] < turn["raw_turn"]["revision"]):
                    replacement = old["id"]
            if old_scopes and replacement is None:
                raise ValueError("该约束已有确认的阶段更正，请先处理当前依据。")
            raw = turn["raw_turn"]
            if origin_status:
                if provisional and confirm_prior_value is not True:
                    raise PermissionError("请同时明确核对原数值和本次适用阶段。")
                if source is None:
                    raise ValueError("请选择仍有效的阶段更正及其原文。")
                digest = sha256(source.encode("utf-8")).hexdigest()
                checked = scope_narrowing_candidate(source, claims, digest, allow_provisional=True)
                if (raw["raw_sha256"] != digest or raw["session_instance"] != row.instance
                        or raw["authority_generation"] != row.authority_generation or checked is None
                        or {**checked, "id": candidate_id} != candidate):
                    raise ValueError("阶段更正及原数值的来源已变化，请重新核对。")
                [draft] = drafts
                if provisional:
                    row.ledger = confirm_claim(row.ledger, prior_claim_id)
                scope_id = draft["id"]
            else:
                old_count = len(row.ledger.entries)
                row.ledger = draft_claims(row.ledger, [_scope_evidence(candidate, raw)], source_revision=raw["revision"])
                if len(row.ledger.entries) != old_count + 1:
                    raise ValueError("该阶段更正已经提交。")
                scope_id = row.ledger.entries[-1].claim_id
            row.ledger = (confirm_claim(row.ledger, scope_id, mode="correct", supersedes=replacement)
                          if replacement else confirm_claim(row.ledger, scope_id))
            return self._revise_and_compute(row)

    @staticmethod
    def _pending_budget_scope_candidates(row, claims):
        if not row.release:
            return
        settled = set(row.dismissed_scope_candidates)
        settled.update((claim.get("metadata") or {}).get("scope_narrowing", {}).get("candidate_id")
                       for claim in claims if claim["confirmed_at"] is not None)
        for turn in row.semantic_turns:
            for candidate in turn.get("scope_narrowing_candidates", ()):
                if (candidate["field"] == "cost_max" and candidate.get("prior_status") != "PROVISIONAL"
                        and candidate["id"] not in settled):
                    yield {"id": candidate["id"], "source": candidate["target"]["source"],
                           "source_revision": turn["raw_turn"]["revision"]}

    def dismiss_scope_narrowing(self, session_id, revision, candidate_id, *, confirmed, session_instance):
        if confirmed is not True:
            raise PermissionError("请明确确认略过这一条阶段候选。")
        with self._lock:
            row = deepcopy(self._read(session_id, revision, session_instance))
            candidate = next((item for item in self._pending_budget_scope_candidates(row, public_claims(row))
                              if item["id"] == candidate_id), None)
            if candidate is None:
                raise ValueError("请选择本会话尚未确认且未略过的预算阶段候选。")
            row.dismissed_scope_candidates[candidate_id] = candidate["source_revision"]
            return self._revise_and_compute(row)

    def rebind_scope_narrowing(self, session_id, revision, scope_claim_id, replacement_claim_id, *,
                               confirmed, session_instance):
        if confirmed is not True:
            raise PermissionError("请明确核对原阶段范围是否仍适用于更正后的要求。")
        with self._lock:
            row = deepcopy(self._read(session_id, revision, session_instance))
            if not row.release:
                raise ValueError("请在当前版本会话中重新绑定阶段范围。")
            claims = public_claims(row)
            scope = next((item for item in active_claims(claims) if item["id"] == scope_claim_id
                          and _phase_projectable(item)), None)
            target = _scope_rebind_target(scope, claims) if scope else None
            if target is None or target["id"] != replacement_claim_id:
                raise ValueError("请核对原阶段范围与能够追溯到原要求的已确认更正。")
            binding = scope["metadata"]["scope_narrowing"]
            old_count = len(row.ledger.entries)
            row.ledger = draft_claims(row.ledger, [{
                "kind": "fact", "role": "scope_narrowing", "field": scope["field"], "subject": "",
                "value": scope["value"], "unit": "", "source": scope["source"],
                "metadata": {"channel": "user_self_report", "source_identity": "current_user",
                             **({"source_proof": scope["metadata"]["source_proof"]}
                                if scope["metadata"].get("source_proof") else {}),
                             "scope_narrowing": {**binding, "prior_claim_id": target["id"],
                                                 "prior_source_revision": target["source_revision"]}},
            }], source_revision=scope["source_revision"])
            if len(row.ledger.entries) != old_count + 1:
                raise ValueError("该阶段范围已经重新绑定。")
            row.ledger = confirm_claim(row.ledger, row.ledger.entries[-1].claim_id,
                                       mode="correct", supersedes=scope_claim_id)
            row.scope_phase = None
            return self._revise_and_compute(row)

    def confirm_scope_phase(self, session_id, revision, scope_claim_id, phase, *, confirmed, session_instance):
        if confirmed is not True:
            raise PermissionError("请明确核对当前适用阶段。")
        with self._lock:
            row = deepcopy(self._read(session_id, revision, session_instance))
            claims = public_claims(row)
            scope = next((claim for claim in active_claims(claims) if claim["id"] == scope_claim_id
                          and _phase_projectable(claim)), None)
            if not row.release or scope is None:
                raise ValueError("请选择当前已确认的阶段更正。")
            phase = phase.strip()
            binding = scope["metadata"]["scope_narrowing"]
            if binding.get("origin_status"):
                if phase not in {scope["value"], binding["excluded"]}:
                    raise ValueError("请选择原文中明确核对的阶段。")
                if _scope_base_claim(scope, claims) is None:
                    raise ValueError("阶段更正绑定的原数值已失效，请重新核对。")
            row.scope_phase = (scope_claim_id, phase)
            return self._revise_and_compute(row)

    @staticmethod
    def _scope_projections(row, claims, active):
        if row.scope_phase is None:
            return []
        scope_id, phase = row.scope_phase
        scopes = {item["id"]: item for item in active if _phase_projectable(item)}
        selected = scopes.get(scope_id)
        if selected is None:
            return []
        phases = selected["value"], selected["metadata"]["scope_narrowing"]["excluded"]
        if phase not in phases:
            return []
        projections = {}
        for scope in scopes.values():
            binding = scope["metadata"]["scope_narrowing"]
            if (scope["value"], binding["excluded"]) != phases:
                continue
            field = scope["field"].removeprefix("scope_narrowing:")
            prior = _scope_base_claim(scope, claims)
            if prior is None:
                continue
            candidates = [candidate for turn in row.semantic_turns
                          if turn["raw_turn"]["revision"] == scope["source_revision"]
                          for candidate in turn.get("scope_narrowing_candidates", ())
                          if candidate["id"] == binding["candidate_id"] and candidate["field"] == field]
            if len(candidates) == 1:
                [candidate] = candidates
                projections[scope["id"]] = scope, prior, candidate
        return list(projections.values()) if scope_id in projections else []

    def evaluate_conditional_cancellation(self, session_id, revision, source_revision, prior_source_revision,
                                          action_id, guard_id, target_id, occurrence_date, evidence, *,
                                          confirmed, session_instance):
        if confirmed is not True:
            raise PermissionError("请明确核对要查询的场次日期和加班依据。")
        with self._lock:
            row = self._read(session_id, revision, session_instance)
            if not row.release:
                raise ValueError("请在当前版本会话中核对这项安排。")
            turn = row.semantic_turns[-1]
            raw = turn["raw_turn"]
            preview = turn.get("conditional_cancellation_review")
            if (not preview or source_revision != raw["revision"] or raw["session_instance"] != row.instance
                    or raw["authority_generation"] != row.authority_generation):
                raise ValueError("请从当前有条件的安排变更开始核对。")
            prior, guard, effect = preview["prior"], preview["predicate"], preview["consequence"]
            if (prior_source_revision, action_id, guard_id, target_id) != (
                prior["revision"], prior["anchor"]["id"], guard["anchor"]["id"], effect["anchor"]["id"],
            ):
                raise ValueError("请核对原行动、条件及后件的准确来源。")
            texts = [item["text"] for item in row.dialogue if item["role"] == "user"]
            checked = conditional_cancellation_candidate(texts[-1], turn, row.semantic_turns[:-1], texts[:-1])
            if checked is None:
                raise ValueError("当前安排的来源已变化，请重新核对。")
            checked["source_revision"] = source_revision
            if checked != preview:
                raise ValueError("当前安排的来源已变化，请重新核对。")
            as_of = self._clock().astimezone(UTC).date()
            result = {**evaluate_dated_cancellation(guard["weekday"], occurrence_date, evidence, as_of=as_of),
                      "session_id": row.session_id, "session_instance": row.instance, "revision": row.revision,
                      "authority_generation": row.authority_generation, "occurrence_date": occurrence_date.isoformat(),
                      "as_of": as_of.isoformat(), "calendar_basis": "UTC", "source": checked}
            return {**result, "dependency_sha256": _sha(result)}

    def evaluate_scope_narrowing(self, session_id, revision, candidate_id, phase, *, confirmed, session_instance):
        if confirmed is not True:
            raise PermissionError("请明确核对本次查询使用的阶段。")
        with self._lock:
            row = self._read(session_id, revision, session_instance)
            if not row.release:
                raise ValueError("请在当前版本会话中查询阶段适用性。")
            candidate = self._current_scope_candidate(row, candidate_id)
            phase = phase.strip()
            status, reason = "UNKNOWN", "CURRENT_SCOPE_CANDIDATE_REQUIRED"
            if candidate:
                prior = scope_narrowing_prior(candidate["field"], public_claims(row),
                                              allow_revision=candidate.get("prior_status") == "USER_CONFIRMED")
                if (prior is None or prior["id"] != candidate["prior_claim_id"]
                        or prior["source_revision"] != candidate["prior_source_revision"]):
                    reason = "CURRENT_BASE_CONSTRAINT_REQUIRED"
                elif phase == candidate["included"]["source"]:
                    status, reason = "APPLIES", "EXPLICIT_INCLUDED_PHASE"
                elif phase == candidate["excluded"]["source"]:
                    status, reason = "EXCLUDED", "EXPLICIT_EXCLUDED_PHASE"
                else:
                    reason = "EXACT_PHASE_REQUIRED"
            result = {"status": status, "reason": reason, "phase": phase, "authority": "NONE",
                      "session_instance": row.instance, "revision": row.revision, "candidate_id": candidate_id}
            return {**result, "dependency_sha256": _sha({
                "result": result, "authority_generation": row.authority_generation,
            })}

    @staticmethod
    def _dated_consequence_candidate(row, sources, source_revision):
        candidate_id = _sha({"session_instance": row.instance, "authority_generation": row.authority_generation,
                             "source_revision": source_revision, "sources": sources})[:24]
        return {"candidate_id": candidate_id, "source_revision": source_revision, "authority": "NONE", **sources}

    @staticmethod
    def _dated_consequence_preview(row, *, funding=False):
        if not row.release or not row.semantic_turns:
            return None
        latest = row.semantic_turns[-1]
        evidence_key = "dated_funding_sources" if funding else "dated_eligibility_sources"
        if not latest.get("hard_consequences") and not latest.get(evidence_key):
            return None
        messages = [item["text"] for item in row.dialogue if item["role"] == "user"]
        sources = dated_consequence(row.semantic_turns, messages, session_instance=row.instance,
                                    authority_generation=row.authority_generation, funding=funding)
        if sources is None:
            return None
        return ConversationHub._dated_consequence_candidate(row, sources, latest["raw_turn"]["revision"])

    @staticmethod
    def _dated_funding_previews(row):
        if not row.release or not row.semantic_turns:
            return []
        latest = row.semantic_turns[-1]
        if sum("funding_name" in rule for rule in latest.get("hard_consequences", ())) < 2:
            return []
        revisions = [turn["raw_turn"]["revision"] for turn in row.semantic_turns[-3:]]
        sources = _current_dialogue_sources(row, *revisions)
        if sources is None:
            return []
        groups = dated_funding_groups(*sources[-1], preceding=sources[:-1])
        return [ConversationHub._dated_consequence_candidate(row, group, revisions[-1]) for group in groups]

    def evaluate_eligibility_consequence(self, session_id, revision, candidate_id, source_revision, *,
                                         confirmed, session_instance):
        return self._evaluate_consequence(session_id, revision, candidate_id, source_revision,
                                          confirmed=confirmed, session_instance=session_instance)

    def evaluate_funding_consequence(self, session_id, revision, candidate_id, source_revision, *,
                                     confirmed, session_instance, cash_event_id=None):
        return self._evaluate_consequence(session_id, revision, candidate_id, source_revision, funding=True,
                                          confirmed=confirmed, session_instance=session_instance, cash_event_id=cash_event_id)

    def _evaluate_consequence(self, session_id, revision, candidate_id, source_revision, *,
                              confirmed, session_instance, funding=False, cash_event_id=None):
        if confirmed is not True:
            raise PermissionError("请明确核对一并使用的规则、截止日期及实际日期。")
        with self._lock:
            row = self._read(session_id, revision, session_instance)
            preview = self._dated_consequence_preview(row, funding=funding)
            if preview is None and funding:
                preview = next((item for item in self._dated_funding_previews(row)
                                if item["candidate_id"] == candidate_id and item["source_revision"] == source_revision), None)
            if not preview or (preview["candidate_id"], preview["source_revision"]) != (candidate_id, source_revision):
                raise ValueError("请选择当前规则、截止日期及其对应的实际日期。")
            today = self._clock().astimezone(UTC).date()
            result = self._check_dated_consequence(row, preview, today, funding=funding, cash_event_id=cash_event_id)
            result.update(session_id=row.session_id, session_instance=row.instance,
                          revision=row.revision, candidate_id=candidate_id)
            return {**result, "dependency_sha256": _sha({
                "result": result, "authority_generation": row.authority_generation,
            })}

    def _check_dated_consequence(self, row, preview, today, *, funding, cash_event_id=None):
        sources = {role: preview[role] for role in ("rule", "deadline", "receipt" if funding else "submission")}
        result = evaluate_dated_consequence(sources, today, confirmed=True, funding=funding)
        if cash_event_id is not None:
            result.update(funding_ledger_evidence(row.resources, today, cash_event_id, sources["receipt"]))
        return result

    @staticmethod
    def _preliminary_dated_consequence(preview, today, *, funding):
        inputs = {role: preview[role] for role in ("rule", "deadline", "receipt" if funding else "submission")}
        result = evaluate_dated_consequence(inputs, today, confirmed=False, funding=funding)
        return {**preview, "preliminary": {key: value for key, value in result.items() if key != "sources"}}

    def evaluate_destination_bound(self, session_id, revision, bound_claim_id, option_id, observation, *,
                                   confirmed, session_instance, observation_claim_id=None):
        if confirmed is not True:
            raise PermissionError("请明确核对方案及路线观测的原始依据。")
        with self._lock:
            row = self._read(session_id, revision, session_instance)
            if not row.release:
                raise ValueError("请在当前版本会话中核对路线。")
            scope = "任何一套都" if observation.all_options else ""
            field = f"route_walk_max:{observation.time_scope}:{scope}"
            claims = active_claims(public_claims(row))
            bound = next((claim for claim in claims
                          if claim["id"] == bound_claim_id and claim["field"] == field
                          and claim["subject"] == observation.destination and claim["unit"] == "minute"), None)
            option = row.options.get(option_id)
            interval = observation.interval
            observation_key = self._destination_observation_key(option_id, observation)
            linked = observation_claim_id is None or any(
                claim["id"] == observation_claim_id and (claim["field"], claim["subject"]) == observation_key
                and claim["value"] == self._destination_observation_value(interval)
                and claim["source"] == interval.source for claim in claims
            )
            if option is None or option["status"] != "CONFIRMED":
                status, reason = "UNKNOWN", "OPTION_CONFIRMATION_REQUIRED"
            elif bound is None:
                status, reason = "UNKNOWN", "ROUTE_SCOPE_REQUIRED"
            elif not linked:
                status, reason = "UNKNOWN", "CURRENT_ROUTE_OBSERVATION_REQUIRED"
            elif interval.kind != "fact" or interval.horizon is not None or (
                    interval.lower is not None and interval.lower < 0):
                status, reason = "UNKNOWN", "ROUTE_OBSERVATION_REQUIRED"
            else:
                constraint = Constraint(id="route", label=bound["subject"], threshold=bound["value"],
                                        operator="<=", unit=bound["unit"], source=bound["source"])
                status, reason = check_constraint(constraint, interval, None)
            result = {"status": status, "reason": reason, "authority": "NONE", "admission": "NOT_ADMITTED",
                      "session_instance": row.instance, "revision": row.revision,
                      "bound_claim_id": bound_claim_id, "option_id": option_id,
                      "observation": observation.model_dump(mode="json")}
            if observation_claim_id is not None:
                result["observation_claim_id"] = observation_claim_id
            if bound:
                result["bound"] = {"operator": "<=", "value": bound["value"], "unit": bound["unit"], "source": bound["source"]}
            return {**result, "dependency_sha256": _sha({
                "result": result,
                "authority_generation": row.authority_generation,
            })}

    def evaluate_named_unit_bound(self, session_id, revision, original_anchor_id, original_revision,
                                  declaration_anchor_id, declaration_revision, observation, *,
                                  confirmed, session_instance):
        if confirmed is not True:
            raise PermissionError("请明确核对原数值、单位声明及观测区间。")
        with self._lock:
            row = self._read(session_id, revision, session_instance)
            if not row.release or declaration_revision != row.revision:
                raise ValueError("请选择当前的具名单位补充。")
            sources = _current_dialogue_sources(row, original_revision, declaration_revision)
            if sources is None or sources[-1][0] is not row.semantic_turns[-1]:
                raise ValueError("具名单位的原文已变化，请重新核对。")
            review = _replay_named_unit_review(sources, original_anchor_id, declaration_anchor_id)
            result = evaluate_named_interval(review, observation)
            result.update(session_id=row.session_id, session_instance=row.instance, revision=row.revision)
            return {**result, "dependency_sha256": _sha({"result": result,
                                                         "authority_generation": row.authority_generation})}

    def compare_named_unit_bounds(self, session_id, revision, prior, current, observation, *, confirmed, session_instance):
        if confirmed is not True:
            raise PermissionError("请明确核对两次数值原文、各自的单位声明及共同观测。")
        with self._lock:
            row = self._read(session_id, revision, session_instance)
            if (not row.release or current.declaration_revision != row.revision
                    or prior.declaration_revision + 1 != current.original_revision):
                raise ValueError("请选择连续两项具名数值和对应单位声明。")
            sources = _current_dialogue_sources(row, *prior.source_revisions(), *current.source_revisions())
            if sources is None or sources[-1][0] is not row.semantic_turns[-1]:
                raise ValueError("两项数值的原文已变化，请重新核对。")
            before, after = (_replay_named_unit_review(pair, selected.original_anchor_id, selected.declaration_anchor_id)
                             for pair, selected in ((sources[:2], prior), (sources[2:], current)))
            result = compare_named_intervals(before, after, observation)
            result.update(session_id=row.session_id, session_instance=row.instance, revision=row.revision)
            return {**result, "dependency_sha256": _sha({"result": result,
                                                         "authority_generation": row.authority_generation})}

    def withdraw_evidence(self, session_id, revision, claim_ids, *, confirmed, session_instance):
        if confirmed is not True:
            raise PermissionError("请明确确认停止使用这些依据。")
        with self._lock:
            row = deepcopy(self._read(session_id, revision, session_instance))
            if not row.release:
                raise ValueError("请在当前版本会话中修改依据。")
            row.ledger = withdraw_claims(row.ledger, claim_ids, revision=row.revision + 1)
            return self._revise_and_compute(row)

    @staticmethod
    def _record_historical_uses(row, claim_ids, *, require_evidence):
        claims = public_claims(row)
        eligible = {item["id"]: item for item in active_claims(claims) if item["kind"] == "historical_condition"}
        if not set(claim_ids) <= eligible.keys():
            raise ValueError("请选择当前会话中已确认且未撤回的历史条件。")
        for claim_id in dict.fromkeys(claim_ids):
            _, dependency_ids = resolve_historical(eligible[claim_id], claims, row.options, **historical_scope(row))
            if dependency_ids is not None:
                row.ledger = use_historical_claim(row.ledger, claim_id, revision=row.revision,
                                                  dependency_ids=dependency_ids)
            elif require_evidence:
                raise ValueError("原方案、月份、用途授权或佐证未能在当前修订中核对。")

    def carry_forward(self, session_id, revision, claim_ids, *, confirmed, session_instance):
        if confirmed is not True:
            raise PermissionError("请明确确认沿用这些历史条件的原始作用域。")
        with self._lock:
            row = deepcopy(self._read(session_id, revision, session_instance))
            if not row.release or not claim_ids:
                raise ValueError("请选择当前会话中已确认的历史条件。")
            row.revision += 1
            self._record_historical_uses(row, claim_ids, require_evidence=True)
            row.selected_option_id = None
            row.selected_plan = None
            self._compute(row)
            return self._update(row)

    def reorder_options(self, session_id, revision, option_ids, *, confirmed, session_instance):
        if confirmed is not True:
            raise PermissionError("请明确确认目前选项的显示顺序。")
        with self._lock:
            row = deepcopy(self._read(session_id, revision, session_instance))
            if not row.release or len(option_ids) != len(row.options) or set(option_ids) != row.options.keys():
                raise ValueError("请完整列出当前会话中各个选项的标识。")
            row.options = {option_id: row.options[option_id] for option_id in option_ids}
            return self._revise_and_compute(row)

    def _refresh_historical_results(self, row, claims):
        if row.release:
            row.historical_results = historical_rules(claims, row.options, self._clock().astimezone(UTC).date(),
                                                      row.revision, **historical_scope(row))

    @staticmethod
    def _route_bound_chain(bound, ledger):
        chain = [bound]
        identity = (bound["field"], bound["subject"], "minute", "fact")
        while chain[-1]["kind"] == "revision":
            current = chain[-1]
            replaced_proposal = current.get("replaces_proposal")
            prior_id = current["supersedes"] or replaced_proposal
            prior = ledger.get(prior_id)
            binding = current["metadata"].get("revision_binding") or {}
            expected_status = "OBSOLETE" if replaced_proposal else "SUPERSEDED"
            if (prior is None or binding.get("prior_claim_id") != prior_id or prior["status"] != expected_status
                    or replaced_proposal and (prior["kind"] != "route_bound" or prior["confirmed_at"] is not None)
                    or (prior["field"], prior["subject"], prior["unit"], prior["evidence_kind"]) != identity
                    or prior["source_revision"] >= current["source_revision"]):
                return []
            chain.append(prior)
        return chain if chain[-1]["kind"] == "route_bound" else []

    @staticmethod
    def _active_route_review_origins(claims, turns):
        review_sources = {(turn["raw_turn"]["revision"], review["current"]["target"]["source"])
                          for turn in turns if (review := turn.get("route_scope_review"))}
        if not review_sources:
            return set()
        ledger = {item["id"]: item for item in claims}
        origins = set()
        for item in active_claims(claims):
            if item["kind"] != "revision" or not item["field"].startswith("route_walk_max:"):
                continue
            chain = ConversationHub._route_bound_chain(item, ledger)
            if chain and any((revision["source_revision"], revision["source"]) in review_sources for revision in chain[:-1]):
                original = chain[-1]
                origins.add((original["source_revision"], original["source"], original["field"]))
        return origins

    @staticmethod
    def _route_bound_spans(bound, ledger, turns, timing, scope):
        """Bind the active threshold and every replacement to the original route frame."""
        if not (chain := ConversationHub._route_bound_chain(bound, ledger)):
            return []
        original = chain[-1]
        turn = turns.get(original["source_revision"])
        if turn is None:
            return []
        frames = [frame for frame in turn["frames"]
                  if frame.get("destination_bound") and frame["source"] == original["source"]]
        if len(frames) != 1:
            return []
        [frame] = frames
        route = frame["destination_bound"]
        if (route["destination"]["source"], route.get("time_scope", {}).get("source", ""),
                route.get("scope", {}).get("source", ""), route["duration"]["lower"]) != (
                bound["subject"], timing, scope, original["value"]):
            return []

        anchors = [(turn, frame)]
        for correction in reversed(chain[:-1]):
            turn = turns.get(correction["source_revision"])
            if turn is None:
                return []
            candidates = [
                edit["target"] for edit in turn.get("destination_edit_candidates", ())
                if edit["prior_frame_id"] == frame["id"]
                and edit["prior_source_revision"] == original["source_revision"]
                and edit["destination"]["source"] == bound["subject"]
                and edit.get("time_scope", {}).get("source", "") == timing
                and edit["duration"]["lower"] == correction["value"]
                and edit["target"]["source"] == correction["source"]
            ]
            review = turn.get("route_scope_review")
            if (review and review["outcome"] == "PRIOR_ROUTE_SCOPE_REVIEW"
                    and review["prior_frame_id"] == frame["id"] and review["prior"] == route
                    and review["prior_revision"] == original["source_revision"]):
                change = review["current"]
                if change["duration"]["lower"] == correction["value"] and change["target"]["source"] == correction["source"]:
                    candidates.append(change["target"])
            if len(candidates) != 1:
                return []
            anchors.append((turn, candidates[0]))

        spans = []
        for turn, anchor in anchors:
            span = anchor["span"]
            obligations = [item for item in turn["obligations"] if item["hard"]
                           and span["start"] <= item["span"]["start"] <= item["span"]["end"] <= span["end"]]
            if len(obligations) != 1 or obligations[0]["span"] != span or obligations[0]["source"] != anchor["source"]:
                return []
            spans.append((turn["raw_turn"]["revision"], span))
        return spans

    @staticmethod
    def _route_comparison_inputs(row, claims, active):
        if (not row.release or len(row.options) < 2
                or any(option["status"] != "CONFIRMED" for option in row.options.values())):
            return {}, []
        observations = {(item["field"], item["subject"]): item for item in active
                        if item["kind"] in {"route_observation", "revision"}
                        and item["evidence_kind"] == "fact" and item["unit"] == "minute"}
        turns = {turn["raw_turn"]["revision"]: turn for turn in row.semantic_turns}
        ledger = {claim["id"]: claim for claim in claims}
        routes = []
        for bound in active:
            if (bound["kind"] not in {"route_bound", "revision"} or bound["evidence_kind"] != "fact"
                    or bound["unit"] != "minute" or not bound["field"].startswith("route_walk_max:")
                    or not bound["field"].endswith(":任何一套都")):
                continue
            _, timing, scope = bound["field"].split(":")
            spans = ConversationHub._route_bound_spans(bound, ledger, turns, timing, scope)
            if spans:
                routes.append((bound, timing, scope, spans))
        return observations, routes

    @staticmethod
    def _route_comparison_observation(observations, option_id, destination, timing, scope):
        return observations.get((f"route_walk_observed:{option_id}:{timing}:{scope}", destination))

    def _route_measurement_targets(self, row, claims):
        if not row.release or len(row.ledger.entries) >= MAX_CLAIMS:
            return []
        observations, routes = self._route_comparison_inputs(row, claims, active_claims(claims))
        targets = []
        for bound, timing, scope, _ in routes:
            destination = bound["subject"]
            options = []
            for option_id, option in row.options.items():
                stored = self._route_comparison_observation(observations, option_id, destination, timing, scope)
                record = None
                if stored:
                    lower, upper = stored["value"].split("..")
                    record = {"id": stored["id"], "lower": lower, "upper": upper, "source": stored["source"]}
                options.append({"id": option_id, "label": option["label"], "record": record})
            targets.append({"bound_claim_id": bound["id"], "destination": destination, "time_scope": timing,
                            "value": bound["value"], "options": options})
        return targets

    @staticmethod
    def _confirmed_route_constraints(row, claims, active):
        """Discharge the bound route spans only when every option has decisive evidence."""
        observations, routes = ConversationHub._route_comparison_inputs(row, claims, active)
        results = []
        for bound, timing, scope, spans in routes:
            destination = bound["subject"]
            constraint = Constraint(id="talk-route-" + bound["id"], label=f"{timing}{destination}步行上限",
                                    unit="minute", threshold=bound["value"], operator="<=", source=bound["source"])
            readings = {}
            for option_id in row.options:
                observed = ConversationHub._route_comparison_observation(observations, option_id, destination, timing, scope)
                if observed is None:
                    break
                lower, upper = observed["value"].split("..")
                reading = Quantity(lower=lower, upper=upper, unit="minute", kind="fact", source=observed["source"])
                if check_constraint(constraint, reading, None)[0] not in {"CERTAIN_PASS", "CERTAIN_FAIL"}:
                    break
                readings[option_id] = reading
            if len(readings) == len(row.options):
                results.append((spans, constraint, readings))
        return results

    def _project(self, row):
        claims = public_claims(row)
        typed_scope_states = {}
        for claim in claims:
            binding = (claim.get("metadata") or {}).get("scope_narrowing") or {}
            if not binding.get("origin_status"):
                continue
            typed_scope_states[binding["candidate_id"]] = claim["status"]
            if row.scope_phase and row.scope_phase[0] == claim["id"] and not claim.get("scope_confirmation_available"):
                row.scope_phase = None
        self._refresh_historical_results(row, claims)
        historical = {result["claim_id"]: result for result in row.historical_results}
        spans = {turn["raw_turn"]["revision"]: list(turn["scoped_budget_spans"]) for turn in row.semantic_turns
                 if turn.get("scoped_budget_spans")}
        withdrawn = {claim["id"] for claim in claims if claim["status"] == "WITHDRAWN"}
        settled = withdrawn | {claim["id"] for claim in claims if claim["status"] == "SUPERSEDED"}
        for turn in row.semantic_turns:
            if softening := turn.get("softened_obligation"):
                prior = softening["prior"]
                spans.setdefault(prior["revision"], []).append(prior["span"])
            review = turn.get("weekly_limit_withdrawal_review")
            disposition = turn.get("weekly_limit_disposition")
            if review and review["prior"]["claim_id"] in settled:
                disposition = review
            if disposition:
                prior = disposition["prior"]
                for revision in (*prior.get("repeated_revisions", ()), prior["revision"]):
                    spans.setdefault(revision, []).append(prior["span"])
                spans.setdefault(turn["raw_turn"]["revision"], []).append(disposition["qualification"]["span"])
        obsolete_reviews = {claim["id"] for claim in claims
                            if claim["status"] == "OBSOLETE" and claim.get("walk_attribution_review")}
        for attribution in _edit_attributions(row.semantic_turns):
            if attribution.get("disposition") != "REVIEW" or attribution["draft_id"] in obsolete_reviews:
                spans.setdefault(attribution["target_revision"], []).append(attribution["target"]["span"])
        for turn in row.semantic_turns:
            for candidate in turn.get("scope_narrowing_candidates", ()):
                revision = turn["raw_turn"]["revision"]
                if (row.dismissed_scope_candidates.get(candidate["id"]) == revision
                        or candidate.get("prior_status") == "PROVISIONAL"
                        and typed_scope_states.get(candidate["id"]) in {"DISMISSED", "OBSOLETE"}
                        or candidate.get("prior_status") == "USER_CONFIRMED"
                        and typed_scope_states.get(candidate["id"]) in {"WITHDRAWN", "SUPERSEDED"}):
                    spans.setdefault(revision, []).append(candidate["target"]["span"])
            if review := turn.get("scope_deactivation_review"):
                if review["prior"]["id"] in withdrawn:
                    spans.setdefault(turn["raw_turn"]["revision"], []).append(review["target"]["span"])
        source_revisions = {item["id"]: item.get("source_revision") for item in claims}
        exact_replacements = {
            item["supersedes"]: item.get("source_revision", 0) for item in claims
            if item["confirmed_at"] is not None and item["supersedes"]
            and ((item.get("metadata") or {}).get("revision_binding") or {}).get("prior_claim_id") == item["supersedes"]
        }
        for turn in row.semantic_turns:
            raw = turn.get("raw_turn")
            if raw is None:
                continue
            revision = raw["revision"]
            for edit in turn.get("edits", ()):
                if edit.get("requires") == "withdraw_evidence" and withdrawn.intersection(edit["prior_claim_ids"]):
                    spans.setdefault(revision, []).append(edit["target"]["span"])
                incomplete = edit.get("unresolved_value_prior")
                if (incomplete and source_revisions.get(incomplete["claim_id"]) == incomplete["source_revision"]
                        and exact_replacements.get(incomplete["claim_id"], 0) > revision):
                    spans.setdefault(revision, []).append(edit["target"]["span"])
        scoped_blockers = []
        for claim in claims:
            if claim["id"] not in historical:
                continue
            binding = claim["metadata"]["history"]
            span = {key: binding[key] for key in ("start", "end")}
            spans.setdefault(claim["source_revision"], []).append(span)
            if claim["status"] == "WITHDRAWN" or (claim["confirmed_at"] is not None and
                    historical[claim["id"]]["applicability"] == "HISTORICAL_ONLY"):
                continue
            scoped_blockers.append({"id": claim["id"], "source": claim["source"], "span": span,
                                    "status": "UNKNOWN", "hard": True, "field": "historical_condition",
                                    "reason": "VERIFY_CONDITION", "matches": []})
        chosen = row.base.model_copy(update={"revision": row.saved_revision + 1})
        active = active_claims(claims)
        if row.release:
            for revision, span in _independent_allocation_previews(row, active):
                spans.setdefault(revision, []).append(span)
        scopes = self._scope_projections(row, claims, active)
        excluded = set()
        projected_scope_sources = set()
        for scope, prior, candidate in scopes:
            revision, target = scope["source_revision"], candidate["target"]
            projected_scope_sources.add((revision, target["id"]))
            spans.setdefault(revision, []).append(target["span"])
            if row.scope_phase[1] == candidate["excluded"]["source"]:
                excluded.add(prior["id"])
        if excluded:
            active = [claim for claim in active if claim["id"] not in excluded]
        routes = self._confirmed_route_constraints(row, claims, active)
        pools = []
        if row.release and any((claim.get("metadata") or {}).get("resource_window") for claim in claims):
            pools, pool_blockers, retired_pool_spans = project_resource_pools(
                claims, row.options.values(), self._clock().astimezone(UTC).date(), row.semantic_turns,
            )
            scoped_blockers.extend(pool_blockers)
            for revision, span in retired_pool_spans:
                spans.setdefault(revision, []).append(span)
        if routes or pools:
            preliminary = build_state(chosen, row.options.values(), active, ready=False, overrides=row.overrides)
            resource_slots = int(row.resources is not None or row.retained_cash is not None)
            if len(preliminary.constraints) + len(routes) + len(pools) + resource_slots > MAX_CONSTRAINTS:
                scoped_blockers.extend(resource_pool_blocker(cap, "VERIFY_BOUND") for _, _, cap in pools)
                routes = []
                pools = []
        for route_spans, _, _ in routes:
            for revision, span in route_spans:
                spans.setdefault(revision, []).append(span)
        row.blockers = blocking_obligations(row.semantic_turns, claims, row.options.values(), scoped_spans=spans)
        row.blockers.extend(scoped_blockers)
        # A recognized phase edit needs its own blocker when generic claim coverage leaves none.
        unresolved = {id(item) for item in row.blockers}
        for turn in row.semantic_turns:
            for candidate in turn.get("scope_narrowing_candidates", ()):
                eligible = (candidate["field"] == "cost_max" and candidate.get("prior_status") != "PROVISIONAL"
                            or typed_scope_states.get(candidate["id"]) in {"PROVISIONAL", "USER_CONFIRMED"})
                if not eligible or candidate["id"] in row.dismissed_scope_candidates:
                    continue
                target = candidate["target"]
                if (turn["raw_turn"]["revision"], target["id"]) in projected_scope_sources:
                    continue
                if any(id(item) in unresolved and target["span"]["start"] <= item["span"]["start"]
                       and item["span"]["end"] <= target["span"]["end"] for item in turn["obligations"]):
                    continue
                row.blockers.append({"id": candidate["id"], "source": target["source"], "span": target["span"],
                                     "status": "UNKNOWN", "hard": True, "field": candidate["field"],
                                     "reason": "VERIFY_CONDITION", "matches": []})
        blocking = blocking_constraints(claims)
        ready = row.context_confirmed and not blocking and not row.blockers and sum(
            opt["status"] == "CONFIRMED" for opt in row.options.values()) >= 2
        projected = build_state(chosen, row.options.values(), active, ready=ready, overrides=row.overrides)
        if routes or pools:
            data = projected.model_dump(mode="python")
            limits = [(constraint, readings) for _, constraint, readings in routes]
            limits.extend((constraint, readings) for constraint, readings, _ in pools)
            for constraint, readings in limits:
                data["constraints"].append(constraint)
                for option in data["options"]:
                    if value := readings.get(option["id"]):
                        option["measurements"][constraint.id] = value
            projected = DecisionStateV05.model_validate(data)
        scenarios = confirmed_scenarios([claim for claim in claims if not claim.get("retired_option_evidence")],
                                        row.options.values())
        if scenarios is not None or any(item.id.startswith("talk-") for item in projected.scenarios):
            data = projected.model_dump(mode="python")
            editable = [item for item in data["scenarios"] if not item["id"].startswith("talk-")]
            conversational, basis = scenarios if scenarios is not None else ([], None)
            if len(conversational) + len(editable) > 24:
                raise ValueError("情景数量超出可比较范围。")
            # The advanced editor edits its named rows. Conversational rows keep original lineage.
            data["scenarios"] = editable or conversational
            data["scenario_basis"] = None if editable else basis
            projected = DecisionStateV05.model_validate(data)
        if row.resources is not None:
            projected = project_resources(projected, row.resource_result)
        elif row.retained_cash is not None:
            projected = project_resources(projected, {"options": {}})
        if row.selected_plan:
            projected = projected.model_copy(update={"intended_option_id": row.selected_option_id,
                                                    "plan_note": row.selected_plan["trigger"]})
        return projected

    def _compute(self, row):
        row.cutoff = datetime.now(UTC).isoformat()
        row.resource_result = evaluate_resources(row.resources) if row.resources is not None else None
        row.state = self._project(row)
        row.analysis = None
        row.changes = []
        if not row.state.confirmed:
            return
        with capture_method_contexts(self.hub, row.state) if row.release else nullcontext() as contexts:
            result = self.hub.analyze(row.state)
        if result["status"] == "CLARIFY":
            return
        if row.release:
            result["calculation_evidence"] = calculation_evidence(
                row.state, result, self.hub.registry, local_knowledge(), contexts=contexts,
            )
        current = {item["option_id"]: item["status"] for item in result["feasibility"]}
        names = {key: option["label"] for key, option in row.options.items()}
        names_of_status = {"ACCEPT": "通过底线", "REJECT": "不符合底线", "UNRESOLVED": "还待核对"}
        row.changes = [f"{names[key]}由{names_of_status[row.previous_gate[key]]}变为{names_of_status[value]}。"
                       for key, value in current.items() if key in row.previous_gate and row.previous_gate[key] != value]
        row.previous_gate = current
        row.analysis = result

    def update_resources(self, session_id, revision, *, resources=None, confirmed=False, session_instance=None):
        if not confirmed:
            raise ValueError("请明确核对本次共同资源与来源。")
        with self._lock:
            row = deepcopy(self._read(session_id, revision, session_instance))
            local_cash = self._local_actual_cash(row) if row.release else None
            if resources is not None:
                if not {item.option_id for item in resources.options} <= row.options.keys():
                    raise ValueError("资源须引用当前对话中的方案标识。")
                if row.release and row.reuse_authority is not None:
                    imported = self.records.resource_for_reuse(*row.reuse_authority)
                    if resources.model_copy(update={"options": []}) != imported:
                        raise ValueError("引用的共用资源保持原记录，只能调整当前各方案的专用输入。")
                elif local_cash is not None:
                    self._check_cash_lineage(local_cash, resources)
            if resources != row.resources:
                self._pause_schedule(row, "RESOURCE_SNAPSHOT_CHANGED", retain_on_rollover=resources is not None)
            if resources is None:
                row.schedule_resume_draft = None
            row.resources = resources
            row.retained_cash = local_cash if resources is None else None
            if resources is None:
                row.reuse_authority = None
            return self._revise_and_compute(row)

    @staticmethod
    def _local_actual_cash(row):
        if row.reuse_authority is not None:
            return None
        if row.retained_cash is not None:
            return row.retained_cash
        cash = row.resources.cash if row.resources is not None else None
        if cash is not None and any(event.kind in ACTUAL for event in cash.events):
            return row.resources.as_of, cash
        return None

    @staticmethod
    def _check_cash_lineage(local_cash, resources):
        previous_day, previous = local_cash
        cash = resources.cash
        if cash is None or cash.currency != previous.currency:
            raise ValueError("请保留当前账本的实际收付与币种。")
        events = {event.id: event for event in cash.events}
        if any(events.get(event.id) != event for event in previous.events if event.kind in ACTUAL):
            raise ValueError("已发生的收付不能从快照中覆盖或省略，请明确更正原交易。")
        if resources.as_of == previous_day and any(getattr(cash, field) != getattr(previous, field)
                for field in ("opening_balance", "opening_date", "balance_includes_through")):
            raise ValueError("同一核对日期应沿用原余额口径，实际收付变动请通过交易记录核对。")

    def record_cash_event(self, session_id, revision, event, *, corrects=None, confirmed, session_instance,
                          outside_tracked_schedule=False):
        if confirmed is not True:
            raise PermissionError("请明确核对已实际发生的收付和来源。")
        with self._lock:
            row = deepcopy(self._read(session_id, revision, session_instance))
            if not row.release or row.reuse_authority is not None or row.resources is None or row.resources.cash is None:
                raise ValueError("请先在当前会话中核对自己的现金账本。")
            if event.kind not in ACTUAL:
                raise ValueError("该操作仅记录或更正已实际发生的收付。")
            data = row.resources.model_dump(mode="python")
            events = data["cash"]["events"]
            position = next((index for index, value in enumerate(events) if value["id"] == event.id), None)
            if corrects is None:
                if position is not None:
                    raise ValueError("已有同一交易标识，请选择原记录进行更正。")
                events.append(event.model_dump(mode="python"))
            else:
                if position is None or event.id != corrects or any(
                    events[position][key] != getattr(event, key) for key in ("kind", "date", "refund_of")
                ):
                    raise ValueError("更正须保留原交易的标识、种类、日期及退款关联。")
                events[position] = event.model_dump(mode="python")
            row.resources = ResourceState.model_validate(data)
            tracked = row.tracked_schedule
            if tracked is not None:
                linked_payments = tracked.request.task_payments.values()
                dependencies = tracked.funding_dependencies
                today = self._schedule_as_of(dependencies)
                linked_receipt = any(event.id == dependency.cash_event_id for dependency in dependencies)
                if tracked.as_of != today or tracked.authority_generation != row.authority_generation:
                    self._pause_schedule(row, "DATE_OR_AUTHORITY_CHANGED")
                elif event.id in linked_payments or event.refund_of in linked_payments:
                    result = tracked.request.evaluate(row.resources, today=today)
                    reason = result["reason"] if result["status"] == "UNKNOWN" else "LINKED_PAYMENT_REVIEW_REQUIRED"
                    self._pause_schedule(row, reason)
                elif outside_tracked_schedule or linked_receipt:
                    proofs = self._schedule_funding_proofs(row, dependencies, today)
                    tracked.recompute(row.resources, funding_proofs=proofs, today=today)
                    result = tracked.latest["analysis"]
                    if reason := _tracking_reason(result):
                        self._pause_schedule(row, reason)
                    elif event.id not in result.get("applied_event_ids", ()):
                        self._pause_schedule(row, "CASH_EVENT_OUTSIDE_LEDGER_BASIS")
                else:
                    self._pause_schedule(row, "CASH_SCOPE_REVIEW_REQUIRED")
            return self._revise_and_compute(row)

    def reuse_resources(self, session_id, revision, *, epoch, decision_id, reuse_epoch, session_instance=None):
        with self._lock:
            row = deepcopy(self._read(session_id, revision, session_instance))
            if row.release and self._local_actual_cash(row) is not None:
                raise ValueError("当前会话保留已核对的实际收付，引用的记录不能替换这一现金账本。")
            authority = (epoch, decision_id, reuse_epoch)
            if self.records is None:
                raise PermissionError("此会话无法读取已授权的本地记录。")
            row.resources = ResourceState.model_validate(self.records.resource_for_reuse(*authority))
            self._pause_schedule(row, "RESOURCE_SNAPSHOT_CHANGED")
            row.reuse_authority = authority
            row.schedule_resume_draft = None
            return self._revise_and_compute(row)

    def recall_saved_route(self, session_id, revision, epoch, decision_id, claim_id, *, confirmed, session_instance):
        return self._saved_route(session_id, revision, epoch, decision_id, claim_id,
                                 confirmed=confirmed, session_instance=session_instance, withdraw=False)

    def recall_saved_route_language(self, session_id, revision, epoch, decision_id, text, *, confirmed,
                                    session_instance):
        return self._saved_route(session_id, revision, epoch, decision_id, None, confirmed=confirmed,
                                 session_instance=session_instance, withdraw=False, text=text)

    def withdraw_saved_route(self, session_id, revision, epoch, decision_id, claim_id, *, confirmed, session_instance):
        return self._saved_route(session_id, revision, epoch, decision_id, claim_id,
                                 confirmed=confirmed, session_instance=session_instance, withdraw=True)

    def _saved_route(self, session_id, revision, epoch, decision_id, claim_id, *, confirmed, session_instance, withdraw, text=None):
        if confirmed is not True or self.records is None:
            raise PermissionError("请明确确认本次本地路线依据操作。")
        with self._lock:
            row = self._read(session_id, revision, session_instance)
            if not row.release:
                raise ValueError("请在当前版本会话中操作路线依据。")
            if text is None:
                result = self.records.saved_route_source(epoch, decision_id, claim_id, withdraw=withdraw)
            else:
                result = self.records.saved_route_by_scope(epoch, decision_id, route_recall_target(text))
            return {**result, "session_instance": row.instance, "revision": row.revision}

    def recall_open_quantity(self, session_id, revision, epoch, decision_id, text, *, confirmed, session_instance):
        if confirmed is not True or self.records is None:
            raise PermissionError("请明确同意读取这条本地历史记录。")
        with self._lock:
            row = self._read(session_id, revision, session_instance)
            if not row.release:
                raise ValueError("请在当前版本会话中查阅开放属性。")
            subject, field = recall_target(text)
            return self.records.saved_open_quantity(epoch, decision_id, subject, field)

    def joint_resources(self, session_id, revision, request, *, session_instance):
        return self._resource_query(session_id, revision, request, session_instance, evaluate_joint_resources)

    @staticmethod
    def _is_query(row):
        return bool(row.semantic_turns and row.semantic_turns[0].get("query_profile"))

    @staticmethod
    def _query_sources(row):
        revisions = [turn["raw_turn"]["revision"] for turn in row.semantic_turns]
        verified = _current_dialogue_sources(row, *revisions)
        if not verified:
            return ()
        return tuple(RawTurn(text, row.instance, turn["raw_turn"]["revision"], index, row.authority_generation)
                     for index, (turn, text) in enumerate(verified))

    def _query_preview(self, row):
        from .frontier import Frontier
        if not hasattr(row, "_frontier"):
            row._frontier = Frontier()
        return replay_decision_query(self._query_sources(row), revision=row.revision, frontier=row._frontier)

    def decision_query(self, session_id, revision, *, session_instance, scenario_text=None):
        from .decision_event_projection import funding_snapshot
        from .decision_query import schedule_adjustment

        with self._lock:
            row = self._read(session_id, revision, session_instance, allow_query=True)
            if not self._is_query(row):
                tracked = row.tracked_schedule
                if not row.release or not (tracked or row.schedule_pause):
                    raise ValueError("请先提供试算条件或启动排程跟踪。")
                result = {"session_id": row.session_id, "scope": "TRACKED_LEDGER", "authority": "NONE", "revision": revision,
                          "session_instance": row.instance, "authority_generation": row.authority_generation}
                if tracked is None:
                    return {**result, "status": "UNKNOWN", "reason": row.schedule_pause}
                deps = tracked.funding_dependencies
                today = self._schedule_as_of(deps)
                if tracked.as_of != today or tracked.authority_generation != row.authority_generation:
                    return {**result, "status": "UNKNOWN", "reason": "DATE_OR_AUTHORITY_CHANGED"}
                proofs = self._schedule_funding_proofs(row, deps, today)
                evidence = funding_snapshot(proofs, session=row.instance, revision=revision,
                                            generation=row.authority_generation, today=today)
                result.update(evidence=evidence, as_of=today.isoformat(), funding_count=len(deps))
                if len(evidence["active"]) != len(deps):
                    return {**result, "status": "UNKNOWN", "reason": "CURRENT_INDEPENDENT_RECEIPTS_REQUIRED"}
                request = tracked.request
                proposal = deepcopy(tracked.proposal)
                if scenario_text is not None:
                    from .cognition import tracked_trial
                    expense = scenario_text
                    if trial := tracked_trial(scenario_text, tracked):
                        identity, expense = trial
                        result.update(identity=identity)
                        if expense is None:
                            return {**result, "status": "UNKNOWN", "reason": "TASK_IDENTITY_REQUIRED",
                                    "question": "请核对任务编号后重试。额外支出只从整个计划的共同预算扣一次。"}
                    delta = schedule_adjustment(expense, request.currency, request.minor_unit_digits)
                    if delta is None or request.committed_minor + delta > 10**12:
                        return {**result, "status": "UNKNOWN", "reason": "EXACT_ADDITIONAL_EXPENSE_REQUIRED"}
                    request = request.model_copy(update={"committed_minor": request.committed_minor + delta})
                    result.update(scope="HYPOTHETICAL", additional_minor=delta,
                                  parent_sha256=tracked.latest["dependency_sha256"], expires="QUERY_END")
                    proposal = {"proposal_sha256": _sha([result, scenario_text]), "request": request.model_dump(mode="json")}
                snapshot = TrackedSchedule(request, proposal, today,
                                           row.authority_generation, {}, funding_dependencies=deps)
                snapshot.recompute(row.resources, funding_proofs=proofs, today=today)
                reason = _tracking_reason(snapshot.latest["analysis"])
                if scenario_text is not None:
                    snapshot.latest["status"] = "HYPOTHETICAL"
                    snapshot.latest["analysis"]["scope"] = "HYPOTHETICAL"
                return {**result, **snapshot.latest,
                        **({"status": "UNKNOWN", "reason": reason} if reason else {})}
            if scenario_text is not None:
                raise ValueError("请通过对话轮次修改试算。")
            return self._query_preview(row)

    def reserve_local_cash(self, session_id, revision, *, session_instance, label, amount_minor, currency,
                           expires=None, readback_sha256=None, confirmed=False):
        with self._lock:
            row = self._read(session_id, revision, session_instance)
            if not row.release or self.records is None or row.reuse_authority is None:
                raise PermissionError("请先明确授权使用当前本地资源记录。")
            if (expires is None) != (readback_sha256 is None) or confirmed != (expires is not None):
                raise PermissionError("请核对当前资源预留回读后确认。")
            scope = {"session_instance": row.instance, "revision": row.revision,
                     "authority_generation": row.authority_generation}
            return self.records.reserve_cash(
                *row.reuse_authority, scope=scope, label=label, amount_minor=amount_minor, currency=currency,
                now=self._clock().astimezone(UTC), confirmation=(expires, readback_sha256) if confirmed else None,
                confirmed=confirmed,
            )

    def list_local_cash(self, epoch, decision_id):
        return self.records.cash_reservations(epoch, decision_id)

    def release_local_cash(self, epoch, decision_id, reservation_id, *, confirmed):
        return self.records.release_cash_reservation(epoch, decision_id, reservation_id, confirmed=confirmed)

    def entity_event(self, **request):
        from .continuity import journal
        if self.records is None:
            raise PermissionError("personal storage unavailable")
        return journal(self.records, **request)

    def compare_plan_history(self, epoch, decision_id, revision, other_id, other_revision, confirmed):
        return self.records.compare_plans(epoch, decision_id, revision, other_id, other_revision, confirmed)

    def audit_decision_query(self, epoch, decision_id, revision):
        return self.records.query_replay(epoch, decision_id, revision)

    def _schedule_as_of(self, funding_dependency):
        if funding_dependency:
            return self._clock().astimezone(UTC).date()
        return datetime.now(UTC).date()

    def _schedule_funding_evidence(self, row, dependency, today, *, previews=None):
        selection = dependency.model_dump(mode="json")
        proof = {"selection": selection, "authority": "NONE", "status": "UNKNOWN"}
        reference = dependency.candidate_id, dependency.source_revision
        preview = self._dated_consequence_preview(row, funding=True) if previews is None else previews.get(reference)
        cash = row.resources.cash
        if cash is not None and row.resources.as_of == today:
            selected = next((event for event in cash.events if event.id == dependency.cash_event_id), None)
            sources = [selected.source] if selected is not None else []
            if preview:
                sources.append(preview["receipt"]["source"]["source"])
            if any(len(receipt_cash_events(cash, source)) > 1 for source in sources):
                return {**proof, "reason": "AMBIGUOUS_RECEIPT_SOURCE"}
        if not preview or (preview["candidate_id"], preview["source_revision"]) != reference:
            return {**proof, "reason": "CURRENT_FUNDING_SOURCE_REQUIRED"}
        if dependency.payment != preview["deadline"]["payment"]["source"]:
            return {**proof, "reason": "FUNDING_PAYMENT_SCOPE_REQUIRED"}
        checked = self._check_dated_consequence(row, preview, today, funding=True, cash_event_id=dependency.cash_event_id)
        return {**proof, **checked}

    def ledger_joint_schedule(self, session_id, revision, request, *, session_instance, diagnose_budget=False,
                              funding_dependency=None, funding_dependencies=()):
        request, dependencies, scopes = self._copy_schedule_inputs(request, funding_dependency, funding_dependencies)

        def evaluate(row, publish):
            today, proofs = None, ()
            if request.confirmed:
                missing = uncovered_funding_tasks(row.schedule_funding_tasks, (task.id for task in request.tasks), scopes)
                if missing:
                    return publish(self._funding_tracking_hold("FUNDING_TRACKING_SCOPE_REQUIRED", funding_task_ids=missing,
                                                               witness=None))
                if dependencies:
                    today = self._schedule_as_of(dependencies)
                    proofs = self._schedule_funding_proofs(row, dependencies, today)
            return publish(request.evaluate(row.resources, diagnose_budget=diagnose_budget, today=today,
                                            **_funding_evaluation_inputs(proofs)))

        return self._resource_query(session_id, revision, request, session_instance, None, scoped=evaluate)

    @staticmethod
    def _require_tracking_resources(row, today):
        if not row.release or row.reuse_authority is not None or row.resources.as_of != today:
            raise ValueError("自动排程需要当前日期已核对的本会话账本。")

    @staticmethod
    def _copy_schedule_inputs(request, dependency, independent):
        if independent and dependency is not None:
            raise ValueError("请选用单笔或多笔到账核对。")
        plan = type(request).model_validate(request.model_dump(mode="python"))
        inputs = independent if independent else (dependency,) if dependency is not None else ()
        dependencies = tuple(type(item).model_validate(item.model_dump(mode="python")) for item in inputs)
        if independent:
            if len({item.candidate_id for item in dependencies}) != len(dependencies):
                raise ValueError("请为每笔独立资金选择不同的来源。")
            scopes = independent_funding_scopes(dependencies)
        else:
            scopes = dependencies[0].task_scopes() if dependencies else ()
        return plan, dependencies, scopes

    def _schedule_funding_proofs(self, row, dependencies, today):
        previews = None
        if len(dependencies) > 1:
            previews = {(item["candidate_id"], item["source_revision"]): item for item in self._dated_funding_previews(row)}
        return tuple(self._schedule_funding_evidence(row, item, today, previews=previews) for item in dependencies)

    @staticmethod
    def _missing_language_funding(row, task_labels):
        names = {funding_task_key(name) for name in task_labels.values()}
        return sorted(
            task_id for task_id, aliases in row.schedule_funding_tasks.items()
            if (not aliases and task_id in task_labels)
            or any(funding_task_key(name) in names for name in {task_id, *aliases})
        )

    @staticmethod
    def _funding_tracking_hold(reason, **evidence):
        return {"status": "UNKNOWN", "reason": reason, "authority": "NONE", "admission": "NOT_ADMITTED", **evidence}

    def _start_schedule_tracking(self, row, schedule, proposal, *, dependencies=(), funding_proofs=()):
        today = self._schedule_as_of(dependencies)
        self._require_tracking_resources(row, today)
        scopes = tuple(scope for item in dependencies for scope in item.task_scopes())
        if labels := proposal.get("task_labels"):
            missing = self._missing_language_funding(row, labels)
        else:
            missing = uncovered_funding_tasks(row.schedule_funding_tasks, (task.id for task in schedule.tasks), scopes)
        if missing:
            raise ValueError("请为原资金关联任务重新核对到账依据，或明确解除关联。")
        updated = deepcopy(row)
        tracked = TrackedSchedule(schedule, proposal, row.resources.as_of, row.authority_generation, {},
                                  funding_dependencies=dependencies)
        tracked.recompute(row.resources, funding_proofs=funding_proofs, today=today)
        if _tracking_reason(tracked.latest["analysis"]):
            raise ValueError("当前账本或排程仍有未知项，请核对后再启动自动重算。")
        updated.tracked_schedule = tracked
        if scopes:
            known = funding_scope_matches(row.schedule_funding_tasks, (scope.task_id for scope in scopes), scopes)
            for scope in scopes:
                held_id = next(iter(known[scope.task_id]), scope.task_id)
                aliases = updated.schedule_funding_tasks.setdefault(held_id, set())
                if held_id != scope.task_id:
                    aliases.add(scope.task_id)
                if scope.task_label is not None:
                    aliases.add(scope.task_label)
        updated.schedule_pause = None
        updated.schedule_resume_draft = None
        updated.revision += 1
        if dependencies and updated.analysis is not None:
            self._compute(updated)
        return self._update(updated)

    def _structured_tracking(self, row, request, publish, *, confirmed, proposal_sha256, continuation=None,
                             dependencies=(), funding_proofs=()):
        fields = request.model_dump(mode="json")
        proposal = {"tracking_scope": "SAME_DAY_OUTSIDE_SCHEDULE_CASH",
                    "schedule_origin": "STRUCTURED", "request": fields}
        if continuation:
            proposal["continuation"] = continuation
        if len(funding_proofs) == 1:
            proposal["funding_dependency"] = funding_proofs[0]
        elif funding_proofs:
            proposal["funding_dependencies"] = list(funding_proofs)
        digest = _sha({"proposal": proposal, "session_instance": row.instance, "revision": row.revision,
                       "authority_generation": row.authority_generation,
                       "resources": row.resources.model_dump(mode="json")})
        proposal["proposal_sha256"] = digest
        if not confirmed:
            return publish({**proposal, "status": "NEEDS_CONFIRMATION",
                            "authority": "NONE", "admission": "NOT_ADMITTED"}, evaluated_request=request)
        if not proposal_sha256 or not compare_digest(proposal_sha256, digest):
            raise ValueError("排程回读已过期，请重新核对当前请求。")
        return self._start_schedule_tracking(row, request, proposal, dependencies=dependencies, funding_proofs=funding_proofs)

    def track_ledger_schedule(self, session_id, revision, request, *, confirmed, proposal_sha256, session_instance,
                              funding_dependency=None, funding_dependencies=()):
        request, dependencies, scopes = self._copy_schedule_inputs(request, funding_dependency, funding_dependencies)

        def evaluate(row, publish):
            today = self._schedule_as_of(dependencies)
            self._require_tracking_resources(row, today)
            if not request.confirmed:
                raise PermissionError("请先核对时间窗口、任务、付款和完成依据。")
            missing = uncovered_funding_tasks(row.schedule_funding_tasks, (task.id for task in request.tasks), scopes)
            if missing:
                if confirmed:
                    raise ValueError("请为原资金关联任务重新核对到账依据，或明确解除关联。")
                return publish(self._funding_tracking_hold("FUNDING_TRACKING_SCOPE_REQUIRED", funding_task_ids=missing))
            proofs = self._schedule_funding_proofs(row, dependencies, today)
            independent = len(proofs) > 1
            for proof in proofs:
                reason = self._funding_tracking_preview_reason(row, request, proof, today, independent=independent)
                if reason:
                    if confirmed:
                        raise ValueError("请重新核对当前付款期限、到账和任务来源。")
                    evidence = {"funding_dependencies": list(proofs)} if independent else {"funding_dependency": proof}
                    return publish(self._funding_tracking_hold(reason, **evidence))
            return self._structured_tracking(row, request, publish, confirmed=confirmed, proposal_sha256=proposal_sha256,
                                             dependencies=dependencies, funding_proofs=proofs)

        return self._resource_query(session_id, revision, request, session_instance, None, scoped=evaluate)

    def funding_schedule_sensitivity(self, session_id, revision, *, session_instance):
        with self._lock:
            row = self._read(session_id, revision, session_instance)
            tracked = row.tracked_schedule
            dependencies = tracked.funding_dependencies if tracked else ()
            if not row.release or not dependencies:
                result = self._funding_tracking_hold("CURRENT_FUNDED_SCHEDULE_REQUIRED", threshold=None)
            elif len(dependencies) > 1:
                result = self._funding_tracking_hold("SINGLE_RECEIPT_SENSITIVITY_REQUIRED", threshold=None)
            else:
                [dependency] = dependencies
                today = self._schedule_as_of(dependency)
                if tracked.as_of != today or tracked.authority_generation != row.authority_generation:
                    result = self._funding_tracking_hold("DATE_OR_AUTHORITY_CHANGED", threshold=None)
                else:
                    funding = self._schedule_funding_evidence(row, dependency, today)
                    result = analyze_funding_sensitivity(tracked.request, row.resources, funding, today)
            result.update(session_id=row.session_id, session_instance=row.instance, revision=row.revision)
            return {**result, "dependency_sha256": _sha({"result": result,
                                                         "authority_generation": row.authority_generation})}

    @staticmethod
    def _funding_tracking_preview_reason(row, request, funding, today, *, independent=False):
        if not all(request.has_prospective_funding_task(task_id) for task_id in funding_task_ids(funding["selection"])):
            return "PROSPECTIVE_FUNDING_TASK_REQUIRED"
        if funding["status"] == "UNKNOWN":
            return funding["reason"]
        cash, balance = _cash_position(row.resources, today)
        if balance is None:
            return cash["reason"]
        if (funding["ledger_receipt"]["event_id"] not in cash["applied_event_ids"]
                and not (independent and funding["status"] == "APPLIES")):
            return "RECEIPT_OUTSIDE_CURRENT_CASH_BASIS"
        return None

    def resume_ledger_schedule(self, session_id, revision, task_payments, task_completed_on, *,
                               confirmed, proposal_sha256, session_instance):
        from .decision_conversation_api import StructuredLedgerScheduleInputs

        def evaluate(row, publish):
            self._require_tracking_resources(row, self._schedule_as_of(None))
            if row.schedule_resume_draft is None:
                raise ValueError("当前会话没有可恢复的固定日历计划。")
            fields = {**row.schedule_resume_draft, "confirmed": True}
            completion = {task: when.isoformat() for task, when in task_completed_on.items()}
            for key, additions in (("task_payments", task_payments), ("task_completed_on", completion)):
                existing = fields[key]
                if any(task_id in existing and existing[task_id] != value for task_id, value in additions.items()):
                    raise ValueError("续算只能补充付款和完成依据，已记录依据的更正须重新核对完整计划。")
                fields[key] = {**existing, **additions}
            request = StructuredLedgerScheduleInputs.model_validate(fields)
            if not confirmed:
                result = request.evaluate(row.resources)
                if result["status"] == "UNKNOWN":
                    return publish({"status": "UNKNOWN", "reason": result["reason"], "authority": "NONE",
                                    "admission": "NOT_ADMITTED"}, evaluated_request=request)
            continuation = ("LINKED_PAYMENT_REVIEW" if row.schedule_pause in _PAYMENT_REVIEW_PAUSES
                            else "FIXED_CALENDAR_ROLLOVER")
            return self._structured_tracking(row, request, publish, confirmed=confirmed, proposal_sha256=proposal_sha256,
                                             continuation=continuation)

        return self._resource_query(session_id, revision, None, session_instance, None, scoped=evaluate)

    def ledger_schedule_language(self, session_id, revision, request, *, session_instance):
        def evaluate(row, publish):
            proposal, schedule = request.prepare(session_instance=session_instance, revision=revision,
                                                 authority_generation=row.authority_generation)
            if missing := self._missing_language_funding(row, proposal["task_labels"]):
                return publish(self._funding_tracking_hold("FUNDING_TRACKING_SCOPE_REQUIRED", funding_task_ids=missing,
                                                           witness=None))
            if schedule is None:
                return publish(proposal)
            if not request.track:
                return publish({**proposal, **schedule.evaluate(row.resources, diagnose_budget=True)})
            return self._start_schedule_tracking(row, schedule, proposal)

        return self._resource_query(session_id, revision, request, session_instance, None, scoped=evaluate)

    def stop_schedule_tracking(self, session_id, revision, *, session_instance, release_funding_tasks=()):
        with self._lock:
            row = deepcopy(self._read(session_id, revision, session_instance))
            if not row.release:
                raise ValueError("请在当前版本会话中停止自动排程。")
            if not set(release_funding_tasks).issubset(row.schedule_funding_tasks):
                raise ValueError("请明确选择本会话中要解除资金关联的任务。")
            for task_id in release_funding_tasks:
                row.schedule_funding_tasks.pop(task_id, None)
            row.tracked_schedule = None
            row.schedule_pause = None
            row.schedule_resume_draft = None
            row.revision += 1
            return self._update(row)

    def recurring_benefit(self, session_id, revision, request, *, session_instance):
        return self._resource_query(session_id, revision, request, session_instance, evaluate_recurring_benefit)

    def goal_deadline_frontier(self, session_id, revision, request, *, session_instance):
        return self._resource_query(session_id, revision, request, session_instance, evaluate_goal_deadlines)

    def conditional_policy(self, session_id, revision, request, *, session_instance):
        def evaluate(row, publish):
            scope = current_policy_scope(row.resources, request, session_instance=session_instance,
                                         revision=revision, authority_generation=row.authority_generation)
            return evaluate_conditional_policy(row.resources, request, scope=scope, fact_cache=self.fact_cache,
                                               publish=publish)

        return self._resource_query(session_id, revision, request, session_instance, None, scoped=evaluate)

    def _resource_query(self, session_id, revision, request, session_instance, evaluate, *, scoped=None):
        with self._lock:
            row = self._read(session_id, revision, session_instance)
            self._check_resource_date(row)
            if row.resources is None:
                raise ValueError("请先核对本次共同资源。")
            def publish(result, *, evaluated_request=request):
                self._read(session_id, revision, session_instance)
                self._check_resource_date(row)
                return {"analysis": result, "authority": "NONE", "session_id": session_id,
                        "session_instance": session_instance, "revision": revision,
                        "authority_generation": row.authority_generation,
                        "dependency_sha256": _sha({"resources": row.resources.model_dump(mode="json"),
                                                   "request": evaluated_request.model_dump(mode="json"),
                                                   "result": result})}

            if scoped is not None:
                return scoped(row, publish)
            return publish(evaluate(row.resources, request))

    def _revise_and_compute(self, row):
        row.revision += 1
        row.selected_option_id = None
        row.selected_plan = None
        self._compute(row)
        return self._update(row)

    def _check_resource_date(self, row):
        if row.resource_result is not None and row.resource_result["evaluated_on"] != datetime.now(UTC).date().isoformat():
            raise ValueError("共同资源时点已变化，请重新核对和计算。")
        if self._pool_analysis_expired(row):
            raise ValueError("可用资源时点已变化，请重新核对和计算。")

    def _pool_analysis_expired(self, row):
        horizons = [cutoff.horizon for cutoff in row.state.constraints
                    if cutoff.id.startswith(RESOURCE_POOL_PREFIX)] if row.state is not None else []
        if not horizons:
            return False
        today = self._clock().astimezone(UTC).date()
        return any(not current_resource_horizon(horizon, today) for horizon in horizons)

    def select(self, session_id, revision, option_id, *, confirmed, session_instance=None):
        with self._lock:
            row = deepcopy(self._read(session_id, revision, session_instance))
            self._check_resource_date(row)
            if (not confirmed or row.analysis is None or not any(
                item["option_id"] == option_id and item["status"] == "ACCEPT"
                and row.analysis.get("temporal_scope", {}).get(option_id, "FEASIBLE") == "FEASIBLE"
                for item in row.analysis["feasibility"]
            )):
                raise ValueError("只能明确选择当前已经通过筛查的方案。")
            row.selected_option_id = option_id
            row.selected_plan = None
            row.revision += 1
            return self._update(row)

    def plan(self, session_id, revision, option_id, trigger, *, confirmed, session_instance=None):
        with self._lock:
            row = deepcopy(self._read(session_id, revision, session_instance))
            self._check_resource_date(row)
            if not confirmed or row.selected_option_id != option_id or row.analysis is None:
                raise ValueError("请先明确选择方案，再确认这条行动计划。")
            row.selected_plan = {"option_id": option_id, "trigger": trigger, "status": "USER_PLAN_ONLY"}
            row.revision += 1
            self._compute(row)
            return self._update(row)

    def _save_funding_only(self, row, epoch, funding_audit):
        decision_id = _sha({"conversation_decision_id": row.base.decision_id, "scope": "FUNDING_SCHEDULE"})[:32]
        funding_audit = {**funding_audit, "scope": "SCHEDULE_ONLY"}
        resources = row.resources.model_copy(update={"options": []})
        try:
            prior = self.records.get(epoch, decision_id)["snapshots"][-1]
        except KeyError:
            prior = None
        if prior and prior.get("funding_schedule") == funding_audit and prior["resource_state"] == resources.model_dump(mode="json"):
            return prior
        revision = prior["revision"] + 1 if prior else 1
        state = DecisionStateV05(decision_id=decision_id, question="具名到账与联合排程", revision=revision, confirmed=True,
                                 options=[Option(id=FUNDING_SCHEDULE_OPTION, label="已核对的到账排程")]).model_dump(mode="json")
        analysis = {"hub_version": state["workflow_version"], "decision_id": state["decision_id"],
                    "revision": revision, "input_hash": _sha(state), "status": "UNRESOLVED", "scope": "SCHEDULE_ONLY",
                    "funding_schedule": funding_audit["result"], "authority": "NONE"}
        return self.records.save(epoch, state, analysis, resource_state=resources, funding_schedule=funding_audit)

    def save(self, session_id, revision, epoch, *, save_confirmed, session_instance=None):
        with self._lock:
            row = self._read(session_id, revision, session_instance, allow_query=True)
            self._check_resource_date(row)
            if row.reuse_authority is not None:
                raise PermissionError("跨会话资源仅用于临时分析，须移除后才能保存。")
            consent = PurposeConsent(save=save_confirmed)
            if not save_confirmed or self.records is None:
                raise PermissionError("请明确授权保存这条决策。")
            grant = self.records.status()
            if not consent.allows("save", active_save=grant["authorized"]) or grant["epoch"] != epoch:
                raise PermissionError("本地保存授权已失效。")
            if self._is_query(row):
                return self._save_query(row, epoch)
            funding_audit = None
            tracked = row.tracked_schedule
            if (tracked and tracked.funding_dependencies and tracked.authority_generation == row.authority_generation
                    and tracked.as_of == self._schedule_as_of(tracked.funding_dependencies)):
                messages = [item["text"] for item in row.dialogue if item["role"] == "user"]
                funding_audit = build_funding_schedule_audit(tracked, row.semantic_turns, messages)
            if row.analysis is None or row.state is None:
                if funding_audit is not None:
                    return self._save_funding_only(row, epoch, funding_audit)
                raise ValueError("请先核对并完成当前分析。")
            analysis = {**row.analysis, "conversation": {"version": row.protocol, "revision": row.revision,
                         "confirmed_sources": active_claims(public_claims(row)),
                         "result": result_receipt(row, row.state, public_claims(row), purpose="saved_decision"),
                         "selection": row.selected_option_id, "plan": row.selected_plan}}
            if row.release:
                claims = public_claims(row)
                replaced = {item["replaces_proposal"] for item in claims if item.get("replaces_proposal")}
                analysis["conversation"].update(
                    evidence_history=[item for item in claims if item["confirmed_at"] is not None or item["id"] in replaced],
                    historical_rules=[rule for rule in row.historical_results
                                      if rule["status"] not in {"PROVISIONAL", "DISMISSED"}],
                )
            if row.dismissed_scope_candidates:
                analysis["conversation"]["dismissed_scope_candidates"] = row.dismissed_scope_candidates
            state = row.state.model_dump(mode="json")
            archived_phases = None
            if row.scope_phase is not None:
                scope_id, phase = row.scope_phase
                analysis["conversation"]["scope_phase"] = {"scope_claim_id": scope_id, "phase": phase}
                if row.release:
                    active = analysis["conversation"]["confirmed_sources"]
                    messages = (item["text"] for item in row.dialogue if item["role"] == "user")
                    texts = {raw["revision"]: (message, raw["raw_sha256"])
                             for message, turn in zip(messages, row.semantic_turns, strict=True)
                             for raw in (turn["raw_turn"],)}
                    archived_phases = phase_provenance(self._scope_projections(row, claims, active),
                                                       row.scope_phase, claims, texts, state["constraints"])
            phase_audit = {key: analysis["conversation"][key] for key in ("scope_phase", "dismissed_scope_candidates")
                           if key in analysis["conversation"]}
            resource_arguments = {"resource_state": row.resources} if row.resources is not None else {}
            open_sources = open_quantity_receipts(analysis) if row.release else []
            saved = self.records.save(epoch, state, analysis, phase_provenance=archived_phases, funding_schedule=funding_audit,
                                      open_quantity_sources=open_sources or None,
                                      **({"phase_audit": phase_audit} if phase_audit else {}), **resource_arguments)
            row.saved_revision = row.state.revision
            return saved

    def _save_query(self, row, epoch):
        from .decision_query import MAX_BYTES, MAX_QUERY_TURNS

        sources = self._query_sources(row)
        if len(sources) > MAX_QUERY_TURNS or sum(len(raw.text.encode()) for raw in sources) > MAX_BYTES:
            raise ValueError("历史原文已达单条备份上限，请将试算拆成独立记录。")
        audit = archive_query(sources, row.revision)
        try:
            prior = self.records.get(epoch, row.base.decision_id)["snapshots"][-1]
        except KeyError:
            prior = None
        if prior and prior.get("decision_query_audit") == audit:
            return prior
        revision = prior["revision"] + 1 if prior else 1
        preview = replay_decision_query(sources, revision=row.revision, model_diagnostics=False)
        state = DecisionStateV05(
            decision_id=row.base.decision_id, revision=revision, question=row.base.question, confirmed=True,
            options=[{"id": option_id(name), "label": name} for name in preview["readback"]["options"]],
        ).model_dump(mode="json")
        analysis = {"hub_version": state["workflow_version"], "decision_id": state["decision_id"],
                    "revision": revision, "input_hash": _sha(state), "status": "UNRESOLVED",
                    "scope": "HISTORICAL_AUDIT_ONLY", "authority": "NONE", "query_outcomes": audit["outcomes"]}
        return self.records.save(epoch, state, analysis, decision_query_audit=audit)

    def _cancel_reservation(self, reservation):
        if reservation not in self._cancelled and len(self._cancelled) >= MAX_CANCELLATIONS:
            # A bounded overflow invalidates pending work before allowing new reservations.
            self._generation += 1
            self._reject_client_starts_until = monotonic() + SESSION_TTL
        else:
            self._cancelled[reservation] = monotonic() + SESSION_TTL

    def cancel_start(self, cancel_nonce):
        with self._lock:
            self._expire()
            self._cancel_reservation((VERSION, cancel_nonce))
        return {"status": "ENDED"}

    def end(self, session_id, revision=None, session_instance=None):
        with self._lock:
            self._expire()
            if session_instance is not None:
                # Cleanup must work even if a resource grant has just expired.
                self._read(session_id, revision, session_instance, check_reuse=False, allow_withdrawn=True, allow_query=True)
                del self._sessions[session_id]
            else:
                row = self._sessions.get(session_id)
                if row is not None:
                    if row.protocol != LEGACY_VERSION:
                        raise KeyError("Session protocol mismatch")
                    del self._sessions[session_id]
                else:
                    self._cancel_reservation((LEGACY_VERSION, session_id))
        return {"status": "ENDED"}

    def discard(self, session_id, revision, *, session_instance):
        """Close precisely this instance when the final reply could still be in transit."""
        with self._lock:
            self._expire()
            row = self._sessions.get(session_id)
            if row is None or row.protocol != VERSION or row.instance != session_instance:
                raise KeyError("Session expired")
            if revision > row.revision:
                raise ValueError("请使用最近收到的会话修订。")
            del self._sessions[session_id]
        return {"status": "ENDED"}

    def clear(self):
        with self._lock:
            self._expire()
            self._generation += 1
            for reservation in self._pending:
                self._cancel_reservation(reservation)
            self._sessions.clear()

    def invalidate(self, operation, *args):
        """Serialize a privacy mutation and its session invalidation with saves."""
        with self._lock:
            result = operation(*args)
            self.clear()
            return result

    def invalidate_record(self, operation, epoch, decision_id, *args, include_decision=False, **kwargs):
        """Invalidate a record's dependent sessions under the same lock as a mutation."""
        with self._lock:
            result = operation(epoch, decision_id, *args, **kwargs)
            related = [
                sid for sid, row in self._sessions.items()
                if (include_decision and row.base.decision_id == decision_id)
                or (row.reuse_authority is not None and row.reuse_authority[1] == decision_id)
            ]
            for sid in related:
                del self._sessions[sid]
            return result

    def _view(self, row):
        claims = public_claims(row)
        self._refresh_historical_results(row, claims)
        schedule = row.tracked_schedule
        tracking = ({**schedule.latest, "session_instance": row.instance, "revision": row.revision,
                     "authority_generation": row.authority_generation, "as_of": schedule.as_of.isoformat()}
                    if schedule else {"status": "PAUSED", "reason": row.schedule_pause, "authority": "NONE"}
                    if row.schedule_pause else None)
        state = row.state if row.analysis is not None else self._project(row)
        derived = {}
        if row.protocol == VERSION and not row.temporary_analysis_withdrawn:
            from .evidence_graph import proposals, revision_edges
            texts = [m["text"] for m in row.dialogue if m["role"] == "user"]
            if len(texts) == len(row.semantic_turns):
                derived["proposals"] = proposals(texts, row.semantic_turns)
                derived["revision_edges"] = revision_edges(derived["proposals"])
                from .trial_compiler import compile_trial as compile_fields
                if not (row.dismissed or row.context_confirmed or row.overrides or any(
                        e.confirmed_at or e.withdrawn_at for e in row.ledger.entries)):
                    derived["trial"] = compile_fields(texts, row.authority_generation, row.revision,
                                                     _sha([row.instance, texts]), derived["proposals"])
        if row.release:
            today = self._clock().astimezone(UTC).date()
            if any(turn.get("condition_rules") for turn in row.semantic_turns):
                derived["condition_evaluations"] = evaluate_conditions(row.semantic_turns, claims, row.options.values())
            else:
                derived["condition_evaluations"] = []
            derived["reviewed_edits"] = reviewed_edits(claims)
            for key, funding in (("deadline_eligibility", False), ("funding_timing", True)):
                if deadline := self._dated_consequence_preview(row, funding=funding):
                    derived[key] = self._preliminary_dated_consequence(deadline, today, funding=funding)
            if "funding_timing" not in derived and (funding_groups := self._dated_funding_previews(row)):
                derived["funding_timing_candidates"] = [
                    self._preliminary_dated_consequence(group, today, funding=True) for group in funding_groups
                ]
            derived["shared_time"] = evaluate_resource_language(
                [claim for claim in claims if claim["status"] != "OBSOLETE"],
                as_of=today, context_confirmed=row.context_confirmed)
        summary = summarize(row, claims)
        if self._is_query(row):
            query = self._query_preview(row)
            derived["decision_query"] = query
            if query.get("semantic_ir", {}).get("version") == "cg09/1":
                from .trial_dispatch import dispatch
                from .evidence_graph import trial_bindings
                if query["semantic_ir"].get("lexical_complete"):
                    derived["trial_bindings"] = trial_bindings(query, self._query_sources(row))
                from .event_graph import Subscriber
                if not hasattr(row, "_resources"):
                    row._resources = Subscriber()
                derived["method_comparison"] = dispatch(
                    query, sequence=row.revision, subscriber=row._resources,
                    generation=row.authority_generation)
            elif hasattr(row, "_resources"):
                del row._resources
            labels = {"NEEDS_CONFIRMATION": "已提取试算条件。", "UNKNOWN": "本次试算仍缺少依据。",
                      "INVARIANT": "已按核对的情景完成试算。", "PARTIAL": "已算出能确定的部分。",
                      "WITHDRAWN": "已停止本次试算。"}
            summary = {**summary, "conclusion": labels[query["status"]],
                       "question": (query.get("question") or {}).get("text"), "focus": None,
                       "differences": [], "unknowns": []}
        if deadline := derived.get("deadline_eligibility"):
            task = deadline["rule"]["task"]["source"]
            status = deadline["preliminary"]["status"]
            conclusion = {"APPLIES": "逾期后果触发", "DOES_NOT_APPLY": "逾期后果未触发",
                          "UNKNOWN": "实际提交日期仍待核对"}[status]
            summary["conclusion"] = f"按原文暂算，「{task}」的{conclusion}。"
        if funding := derived.get("funding_timing"):
            preliminary = funding["preliminary"]
            payment, source = preliminary["payment"], preliminary["funding"]
            status = preliminary["status"]
            conclusion = {"APPLIES": "到账日期超出原文的付款期限", "DOES_NOT_APPLY": "在原文的付款期限内到账",
                          "UNKNOWN": "实际到账日期待核对"}[status]
            funding_summary = f"按{payment}的原文暂算，资金「{source}」{conclusion}。"
            summary["conclusion"] = summary["conclusion"] + funding_summary if deadline else funding_summary
        pending_pairs = _provisional_revision_pairs(claims) if row.release else []
        verified_replacements = _verified_proposal_replacements(row, claims)
        pending_replacements = [{"replacement_claim_id": draft["id"], "prior_claim_id": prior["id"],
                                 "available": (draft["id"], prior["id"]) in verified_replacements}
                                for draft, prior in pending_pairs]
        competing_revisions = [{"claim_id": item["id"], "possible_claim_ids": possible}
                               for item, possible in _competing_provisional_revisions(row, claims)]
        if derived.get("shared_time") and summary["focus"] is None and not row.blockers:
            question = next((item["question"] for item in derived["shared_time"]["results"] if item.get("question")), None)
            if question:
                summary["question"] = question
        message = " ".join(filter(None, (summary["conclusion"], summary["question"])))
        if not row.dialogue or row.dialogue[-1] != {"role": "assistant", "text": message}:
            row.dialogue.append({"role": "assistant", "text": message})
        receipt = result_receipt(row, state, claims, summary=summary, derived=derived)
        partial = None
        if row.protocol == VERSION and row.analysis is None:
            partial = descriptive_analysis(state, context_confirmed=row.context_confirmed)
            if partial is not None:
                partial = {**partial, "session_id": row.session_id, "session_instance": row.instance,
                           "revision": row.revision, "authority_generation": row.authority_generation,
                           "dependency_sha256": receipt["layers"]["preparation"]["sha256"]}
                del receipt["receipt_sha256"]
                receipt["layers"]["partial_calculation"] = {
                    "status": "DESCRIPTIVE_ONLY", "version": partial["version"], "sha256": _sha(partial),
                    "parent_sha256": partial["dependency_sha256"],
                }
                receipt["receipt_sha256"] = _sha(receipt)
        return {
            "session_id": row.session_id, "revision": row.revision, "conversation_version": row.protocol,
            **({"session_instance": row.instance, "cancel_nonce": row.cancel_nonce} if row.protocol == VERSION else {}),
            **({"temporary_analysis_withdrawn": True} if row.temporary_analysis_withdrawn else {}),
            "dialogue": row.dialogue, "summary": summary, "claims": claims, "options": list(row.options.values()),
            "state": state.model_dump(mode="json"), "analysis": row.analysis,
            "semantic": {"turns": row.semantic_turns, "blocking_obligations": row.blockers, **derived,
                         **({"pending_proposal_replacements": pending_replacements} if pending_replacements else {}),
                         **({"competing_revisions": competing_revisions} if competing_revisions else {}),
                         **({"pending_route_confirmations": pending_routes}
                            if (pending_routes := self._pending_route_confirmations(row, claims)) else {}),
                         **({"route_measurement_targets": route_measurements}
                            if (route_measurements := self._route_measurement_targets(row, claims)) else {}),
                         **({"pending_tardiness_confirmations": pending_tardiness}
                            if (pending_tardiness := self._pending_tardiness_confirmations(row, claims)) else {}),
                         **({"pending_outlet_confirmations": [pending_outlets[0]]}
                            if (pending_outlets := self._outlet_revision_sources(row, claims)) else {}),
                         **({"pending_budget_scope_candidates": pending_scopes}
                            if (pending_scopes := list(self._pending_budget_scope_candidates(row, claims))) else {}),
                         **({"dismissed_scope_candidates": row.dismissed_scope_candidates}
                            if row.dismissed_scope_candidates else {})},
            **({"historical_rules": row.historical_results} if row.release else {}),
            **({"scope_phase": {"scope_claim_id": row.scope_phase[0], "phase": row.scope_phase[1]}}
               if row.scope_phase is not None else {}),
            "knowledge": row.knowledge,
            **({"tracked_schedule": tracking} if tracking else {}),
            **({"tracked_funding_task_ids": sorted(row.schedule_funding_tasks)} if row.schedule_funding_tasks else {}),
            **({"schedule_resume_draft": {"status": "NEEDS_CONFIRMATION", "authority": "NONE",
                                          "request": row.schedule_resume_draft}}
               if row.schedule_resume_draft is not None else {}),
            "resources": {"state": row.resources.model_dump(mode="json"), "result": row.resource_result,
                          "reused": row.reuse_authority is not None} if row.resources is not None else None,
            "result": receipt,
            **({"partial_analysis": partial} if row.protocol == VERSION else {}),
            "phase": "ANALYZED" if row.analysis is not None else "CLARIFY",
            "local_model_status": row.local_receipt["status"], "local_model_receipt": row.local_receipt,
            "selected_option_id": row.selected_option_id, "selected_plan": row.selected_plan,
            "purpose_consent": PurposeConsent().status(), "changes": row.changes,
        }


def project_resources(state, result):
    """Project resource feasibility into the existing native hard-constraint gate."""
    state_data = state.model_dump(mode="python")
    key = "talk-resource-feasible"
    state_data["constraints"].append({
        "id": key, "label": "共同资源条件", "unit": "逻辑值", "operator": ">=",
        "threshold": 1, "source": "用户核对的现金、支出、任务与时间快照",
    })
    for option in state_data["options"]:
        check = result["options"].get(option["id"], {})
        status = check.get("status")
        if status in {"FEASIBLE", "INFEASIBLE"}:
            value = int(status == "FEASIBLE")
            option["measurements"][key] = {
                "lower": value, "upper": value, "unit": "逻辑值", "kind": "fact",
                "source": f"共同资源 {result['version']} · {result['evaluated_on']} · 用户核对快照",
            }
    return DecisionStateV05.model_validate(state_data)


def _sha(value):
    return sha256(canonical(value).encode()).hexdigest()


def historical_scope(row):
    return {"instance": row.instance, "generation": row.authority_generation,
            "grant_sha256": _sha(row.reuse_authority) if row.reuse_authority else None}


def result_receipt(row, state, claims, *, purpose="temporary_analysis", summary=None, derived=None):
    """Describe the server-held snapshot. The digest confers no authority."""
    semantic_hash = _sha(row.semantic_turns)
    dependency_hash = _sha({"state": state.model_dump(mode="json"), "claims": claims,
                            "blocking_obligations": row.blockers,
                            **({"dismissed_scope_candidates": row.dismissed_scope_candidates}
                               if row.dismissed_scope_candidates else {}),
                            **({"scope_phase": row.scope_phase} if row.scope_phase is not None else {}),
                            **({"derived": derived} if derived else {}),
                            "knowledge": row.knowledge,
                            "resources": row.resources.model_dump(mode="json") if row.resources is not None else None,
                            "resource_result": row.resource_result,
                            **({"historical_rules": row.historical_results,
                                "retained_cash": (row.retained_cash[0].isoformat(),
                                                  row.retained_cash[1].model_dump(mode="json"))
                                if row.retained_cash else None} if row.release else {})})
    layers = {
        "semantic": {"status": "BOUNDED", "version": (row.semantic_turns[-1]["version"] if row.semantic_turns else PARSER_VERSION), "sha256": semantic_hash},
        "preparation": {"status": "READY" if state.confirmed else "NEEDS_EVIDENCE",
                        "sha256": dependency_hash, "parent_sha256": semantic_hash},
        "calculation": {"status": "COMPUTED" if row.analysis is not None else "NOT_RUN",
                        "version": state.workflow_version,
                        "sha256": _sha(row.analysis) if row.analysis is not None else None,
                        "parent_sha256": dependency_hash},
    }
    if summary is not None:
        layers["explanation"] = {"status": "CONTROLLED", "sha256": _sha(summary),
                                 "parent_sha256": layers["calculation"]["sha256"] or dependency_hash}
    receipt = {"protocol": row.protocol, "principal": "local_workspace", "session_id": row.session_id,
               **({"session_instance": row.instance, "authority_generation": row.authority_generation,
                   "reuse_authority_sha256": _sha(row.reuse_authority) if row.reuse_authority else None}
                  if row.protocol == VERSION else {}),
               "decision_id": state.decision_id, "revision": row.revision, "purpose": purpose,
               "cutoff": row.cutoff, "layers": layers, "external_verification": "NOT_CONNECTED"}
    return {**receipt, "receipt_sha256": _sha(receipt)}



def plain_measure_differences(row, checked):
    feasible = {item["option_id"] for item in checked if item["status"] == "ACCEPT"
                and row.analysis.get("temporal_scope", {}).get(item["option_id"], "FEASIBLE") == "FEASIBLE"}
    options = [option for option in row.state.options if option.id in feasible]
    if len(options) != 2:
        return []
    left, right = options
    differences = []
    for objective in row.state.objectives:
        if not objective.id.startswith("talk-"):
            continue
        a, b = left.scores.get(objective.id), right.scores.get(objective.id)
        if not a or not b or a.lower is None or b.lower is None or a.lower == b.lower:
            continue
        higher, lower = (left, right) if a.lower > b.lower else (right, left)
        condition = "按你核对的估计" if "estimate" in {a.kind, b.kind} else "按你核对的资料"
        differences.append(f"{objective.label}方面，{higher.label}高于{lower.label}（{condition}）。")
    return differences[:2]


def provisional_differences(claims):
    """Compare grounded proposals at matching scope without asserting feasibility."""
    groups = {}
    for claim in claims:
        if (claim["status"] not in {"PROVISIONAL", "USER_CONFIRMED"}
                or claim["kind"] not in {"fact", "estimate", "measurement"}
                or not claim["subject"] or claim["field"] not in MEASURES):
            continue
        number = evidence_number(claim)
        if number is None:
            continue
        group = groups.setdefault((claim["field"], claim["unit"]), {})
        group.setdefault(claim["subject"], set()).add(number)
    differences = []
    for (field_name, unit), values in groups.items():
        if len(values) != 2 or any(len(items) != 1 for items in values.values()):
            continue
        (first, (first_value,)), (second, (second_value,)) = values.items()
        if first_value == second_value:
            continue
        label, display_unit, *_ = MEASURES[field_name]
        high, low = (first, second) if first_value > second_value else (second, first)
        delta = format(abs(first_value - second_value), "f")
        differences.append(f"若你提供的{label}数值和口径一致，{high}比{low}高 {delta} {display_unit}。")
    return differences[:2]


def summarize(row, claims):
    if row.temporary_analysis_withdrawn:
        return {"conclusion": _TEMPORARY_ANALYSIS_ENDED, "differences": [], "unknowns": [],
                "question": None, "warning": None, "focus": None}
    initial, first, second, default_question = FRAMING.get(row.domain, GENERAL)
    warning = None
    question, focus = default_question, "cost_max" if row.domain == "budget" else None
    differences = provisional_differences(claims) or [first, second]
    unknowns = ["目前缺少足以核对所有方案的资料。"]
    active = active_claims(claims)
    conflicts = [c for c in claims if c["status"] in {"CONFLICT", "INCOMPARABLE"}]
    pending = [c for c in claims if c["status"] == "PROVISIONAL" and c["kind"] != "previous"]
    latest = row.semantic_turns[-1] if row.release and row.semantic_turns else {}
    inquiry_revision = _inquiry_revision(latest)
    scope_revision = max((item["source_revision"] for item in _provisional_scope_edits(claims)), default=0)
    pending_replacements = _provisional_revision_pairs(claims) if row.release else []
    competing = _competing_provisional_revisions(row, claims)
    replacement_revision = max((draft["source_revision"] for draft, _ in (*pending_replacements, *competing)), default=0)
    review_floor = max(inquiry_revision or 0, scope_revision, replacement_revision)
    replacement_ids = {item["id"] for pair in pending_replacements for item in pair}
    for item, possible in competing:
        replacement_ids.update((item["id"], *possible))
    review_revision = latest["raw_turn"]["revision"] if review_floor else None
    reviewable = pending if not review_floor else [
        item for item in pending if review_revision > review_floor and item["source_revision"] == review_revision
        and item["id"] not in replacement_ids
    ]
    hard = [c for c in active if c["field"] in BOUNDS and evidence_number(c) is not None and c["kind"] != "estimate"]
    if hard:
        terms = [c["source"] for c in hard[:3]]
        warning = "已核对的底线：" + "；".join(terms)
    if conflicts:
        subject = conflicts[0]["subject"] or "这项条件"
        warning = "有互相冲突或口径不同的说法，先保留未知。"
        question = f"关于「{subject}」的不同说法，能先核对来源和口径吗？"
        focus = None
    elif reviewable:
        item = next((c for c in reviewable if c["field"] in BOUNDS), reviewable[0])
        question = f"我把「{item['source']}」列为待核对，这样理解对吗？"
        if operator := item.get("operator"):
            label, unit = BOUNDS[item["field"]][1:3]
            symbol = {"<=": "≤", ">=": "≥"}.get(operator, operator)
            relation = f"{label} {symbol} {item['value']} {unit}"
            question = f"请确认「{item['source']}」是指{relation}，并且这是筛选时必须满足的条件，对吗？"
        focus = f"confirm_claim:{item['id']}"
        if item["field"] in BOUNDS and not warning:
            warning = "这项可能是你的底线，核对后才会用来筛查。"
        if row.release and item["kind"] == "revision" and item["prior_ids"]:
            binding = (item.get("metadata") or {}).get("revision_binding")
            prior = next((c for c in claims if binding and c["id"] == binding["prior_claim_id"]), None)
            if prior and not prior["confirmed_at"]:
                question = f"要更正这项依据，请先核对原记录「{prior['source']}」。"
                focus = f"confirm_claim:{prior['id']}" if prior["status"] == "PROVISIONAL" else None
            elif prior:
                target = f"「{item['subject']}」的" if item["subject"] else ""
                field = item["field"]
                unit = (BOUNDS[field][2] if field in BOUNDS else METRICS[field][2] if field in METRICS
                        else MEASURES.get(field, ("", item["unit"]))[1])
                question = (f"要把{target}原记录「{prior['source']}」改成 "
                            f"{item.get('operator') or ''}{item['value']} {unit} 吗？")
                focus = f"confirm_correction:{item['id']}"
            else:
                question = f"请核对「{item['source']}」，并在依据列表选出要替换的原条件。"
                focus = None
        if item["kind"] == "conditional" and item["field"] == "onsite_max":
            question = "每周到岗上限是新增条件，还是签约或搬家的明确例外？"
            focus = None
    elif pending_replacements or competing:
        question, focus = "请核对要替换的原草案和更正后的数值。", None
    elif row.analysis is not None:
        result = row.analysis
        checked = result["feasibility"]
        names = {item["option_id"]: item["label"] for item in checked}
        differences = []
        for item in checked:
            if item["status"] == "REJECT":
                differences.append(f"{item['label']}不符合已核对的底线。")
            elif item["status"] == "ACCEPT":
                differences.append(f"{item['label']}通过当前底线。")
            else:
                differences.append(f"{item['label']}仍有条件需要核实。")
        differences = plain_measure_differences(row, checked) + differences
        differences = (differences or [first, second])[:3]
        unknowns = ["部分方案的底线还待核实。"] if any(x["status"] == "UNRESOLVED" for x in checked) else []
        if not any(method["status"] == "EXECUTED" and method["result"].get("leaders") for method in result["methods"]):
            unknowns.append("还需要核对最关心的收益、成本或风险，才能可靠比较。")
        leader_sets = {tuple(sorted(method["result"].get("leaders") or [])) for method in result["methods"]
                       if method["status"] == "EXECUTED" and method["result"].get("leaders")}
        if len(leader_sets) > 1:
            initial = "不同比较方式给出不同结果。先看你更在意的取舍。"
        elif len(leader_sets) == 1 and len(next(iter(leader_sets))) == 1 and not result["conditional_scope"]:
            label = names[next(iter(leader_sets))[0]]
            initial = f"按当前已核对的比较指标，{label}在该计算范围内占优。是否符合整体目标仍需核对。"
        else:
            initial = "目前可以判断部分取舍，现有资料还不足以给出唯一选择。"
        question, focus = None, None
        for item in checked:
            if item["status"] != "UNRESOLVED":
                continue
            for check in item["checks"]:
                key = check["constraint_id"].removeprefix("talk-")
                if key in BOUNDS and check["status"] in {"UNKNOWN", "POSSIBLE"}:
                    field = BOUNDS[key][0]
                    if field == "move_required" and any(c["field"] == "move_if_onsite_max" for c in active):
                        field = "onsite" if any(c["field"] == "move_required" and c["subject"] == item["label"]
                                                for c in active) else field
                    focus = f"{field}:{item['label']}"
                    metric = METRICS.get(field)
                    direction = (f"能核对{metric[0]}的实际数值或范围吗？" if metric else
                                 QUESTIONS.get(field, "能核对这个方案在这项底线上的实际情况吗？"))
                    question = f"关于「{item['label']}」，{direction}"
                    break
            if question:
                break
        typed_screen = row.release and any(
            (item.get("metadata") or {}).get("version") in {"0.10.0", COGNITION_VERSION} and item["field"] in BOUNDS
            and BOUNDS[item["field"]][0] in METRICS for item in active
        )
        if not question and not leader_sets:
            accepted = [item["label"] for item in checked if item["status"] == "ACCEPT"]
            if typed_screen and len(accepted) <= 1 and all(item["status"] != "UNRESOLVED" for item in checked):
                initial = (f"在已核对的底线范围内，只有「{accepted[0]}」符合。"
                           if accepted else "按已核对的底线，当前方案都不符合。")
            else:
                question = "哪一项收益、代价或风险最会改变你的选择？"
    elif row.options and not row.context_confirmed:
        unknowns = ["你可以直接核对下方选项和条件，也可以用一句话补充。"]
    if not pending and not conflicts and row.analysis is None and row.context_confirmed:
        question = "还要比较哪些实际可以采取的方案？"
        focus = None
    unresolved = blocking_constraints(claims)
    if unresolved and not pending and not conflicts:
        initial = "目前只能保留条件性分析，尚不能完成全部底线筛查。"
        warning = "有已记录但尚无法完整计算的底线：" + "；".join(c["source"] for c in unresolved[:3])
        unknowns = ["条件的适用范围、单位或计算表达仍待核实。"]
        question = "能否明确这项底线何时适用，以及用什么单位比较？"
        focus = None
    if row.coupled and row.blockers:
        initial = "各项分别符合条件，还不能证明同时采用时也可行。"
        warning = "涉及共用上限，当前尚无针对该联合条件的已准入计算。"
        unknowns = ["需要核对哪些项目共用资源，什么时候可以调整，以及调整是否有损失。"]
        question = "哪些方案会同时占用这笔共同预算或资源？"
        focus = None
    if row.blockers and row.analysis is None:
        obligation = row.blockers[0]
        if obligation["status"] == "UNKNOWN" or not pending:
            initial = "当前可以核对部分资料，完整底线筛查仍待补证。"
            label = "共用上限" if row.coupled else "底线"
            warning = f"尚待核对的{label}：{obligation['source']}"
            unknowns = [f"原文「{obligation['source']}」仍需核对。" if obligation.get("repair")
                        else "请核对条件、主体或计量口径。"]
            question = next((turn.get("clarification") for turn in reversed(row.semantic_turns)
                             if turn.get("clarification")), None) or "能补充这项底线的口径和适用条件吗？"
            focus = None
    if row.analysis is None and latest:
        if (allocations := latest.get("collective_allocations")) and not pending and not conflicts and all(
            item["field"] == "collective_resource_capacity" for item in row.blockers
        ):
            [allocation] = allocations
            unit = {"day": "天", "gram": "克"}[allocation["unit"]]
            total, limit = allocation["total"], allocation["limit"]
            relation = ("等于" if total == limit else
                        "超过" if allocation["result"] == "EXCEEDS_DECLARED_LIMIT" else "低于")
            initial = (f"按原文暂算，初始预留 {allocation['count']} × {allocation['per_recipient']} {unit}"
                       f" = {total} {unit}，{relation}所述的 {limit} {unit}上限。")
            differences = []
            unknowns = ([f"后续调配「{allocation['followup']['source']}」仍需明确转出和接收对象。"]
                        if allocation.get("followup") else [])
            question, focus = None, None
        edits = latest.get("edits", ())
        if edit := next((item for item in edits if item.get("needs_target")), None):
            ids = set(edit.get("possible_claims", ()))
            labels = list(dict.fromkeys([*edit.get("possible_subjects", ()),
                                         *(item["subject"] or item["source"] for item in claims if item["id"] in ids)]))
            options = "（" + "、".join(labels[:4]) + "）" if labels else ""
            question = f"「{edit['target']['source']}」要修改哪个方案或原条件{options}？"
            focus = None
        elif edit := next((item for item in edits if item.get("needs_value")), None):
            question = f"「{edit['target']['source']}」的新数值和单位是什么？"
            focus = None
        elif edit := next((item for item in edits if item.get("requires") == "withdraw_evidence"), None):
            [prior_id] = edit["prior_claim_ids"]
            prior = next((item for item in claims if item["id"] == prior_id and item["status"] in {
                "USER_CONFIRMED", "UNKNOWN", "CONFLICT", "INCOMPARABLE",
            }), None)
            if prior and prior["confirmed_at"]:
                focus = f"confirm_withdrawal:{prior_id}"
                question = f"要停止使用原依据「{prior['source']}」吗？"
        if open_question := latest.get("open_quantity_question"):
            question, focus = open_question, None
        if (attribution := latest.get("walk_edit_attribution")) and attribution["disposition"] == "REVIEW":
            question = f"请重新说明「{attribution['target']['source']}」是否是你本人要执行的更正。"
            focus = None
        if any(quote["scope"] == "QUESTION" for quote in latest.get("vendor_quote_candidates", ())):
            question, focus = "你要核对的是报价金额、币种，还是维修方案？", None
        if (tardiness := latest.get("historical_tardiness_revision")) and tardiness["current"]["scope"] == "QUESTION":
            question, focus = "你要核对的是迟到天数、通勤方式，还是记录月份？", None
        if (replacement := latest.get("option_replacement_review")) and not latest.get("option_replacement_review_expired"):
            status = "已将" if latest.get("option_replacement") else "待核对将"
            initial = f"{status}「{replacement['old']['source']}」替换为「{replacement['new']['source']}」。"
            question, focus, differences, unknowns = None, None, [], []
        if softening := latest.get("obligation_softening_review"):
            status = "已将" if latest.get("softened_obligation") else "待核对将"
            initial = f"{status}「{softening['prior']['source']}」改为定性目标。"
            question, focus, differences, unknowns = None, None, [], []
        if inquiry_revision:
            operation, _, target = (focus or "").partition(":")
            if (operation in _DIALOGUE_CONFIRMATIONS
                    and (review_revision <= inquiry_revision or operation != "confirm_withdrawal"
                         and all(item["id"] != target for item in reviewable))):
                question, focus = None, None
        fresh_withdrawal = bool((focus or "").startswith("confirm_withdrawal:")
                                and review_revision is not None and review_revision > scope_revision)
        if scope_revision and not reviewable and not fresh_withdrawal:
            question, focus = None, None
            warning = "请明确核对原数值及适用阶段。"
    row.focus = focus
    return {"conclusion": initial, "differences": differences, "unknowns": unknowns, "question": question,
            "warning": warning, "focus": focus}
