"""Bounded conditional cash and time policies. Witnesses carry no action authority."""

from dataclasses import asdict, dataclass
from datetime import UTC, date, datetime
from decimal import Decimal
from functools import cache
from hashlib import sha256
from itertools import product
from typing import Annotated, Literal

from pydantic import Field, StringConstraints, TypeAdapter, ValidationError, model_validator

from .contracts import canonical
from .decision_composition import CompositionScope
from .decision_knowledge_updates import ParameterScope, PublicFactCache
from .decision_resources import (
    ACTUAL, CivilDate, DayCapacity, NonnegativeMoney, ResourceOption, ResourceState,
    _cash_position, _matches_reflected_payment, _money, _reflected_payments, _time_feasibility,
)
from .decision_state import InputModel, Key


VERSION = "1.0.0"
CANDIDATE = f"conditional_resource_policy@{VERSION}"
MAX_WORLDS = 4
MAX_QUESTIONS = 3
MAX_DAYS = 30
Minutes = Annotated[int, Field(ge=0, le=1440, strict=True)]
Ticket = Annotated[str, StringConstraints(pattern=r"^[0-9a-f]{32}$")]
_money_adapter = TypeAdapter(NonnegativeMoney)


class PolicyAction(InputModel):
    id: Key
    completes: Annotated[list[Key], Field(max_length=8)] = Field(default_factory=list)
    fees: Annotated[list[Key], Field(max_length=8)] = Field(default_factory=list)
    minutes: Minutes = 0
    slot: Literal["first", "second", "either"] = "either"


class PolicyWorld(InputModel):
    id: Key
    observation: Key | None = None
    required: Annotated[list[Key], Field(max_length=8)]
    gain_after: Annotated[dict[Key, NonnegativeMoney], Field(max_length=8)] = Field(default_factory=dict)


class PolicyFee(InputModel):
    id: Key
    amount: NonnegativeMoney | None = None
    world_amounts: dict[Key, NonnegativeMoney] = Field(default_factory=dict, max_length=MAX_WORLDS)
    qualification_tickets: dict[Key, Ticket] = Field(default_factory=dict, max_length=MAX_WORLDS)
    reflected_payment_id: Key | None = None

    @model_validator(mode="after")
    def require_one_amount_source_per_world(self):
        if (self.amount is not None and (self.world_amounts or self.qualification_tickets)
                or self.world_amounts.keys() & self.qualification_tickets.keys()):
            raise ValueError("每项费用在每个情景中只能有一个金额来源。")
        return self


class PolicyQuestion(InputModel):
    id: Key
    yes_worlds: Annotated[list[Key], Field(min_length=1, max_length=MAX_WORLDS)]
    cost: NonnegativeMoney
    minutes: Minutes = 0


def _unique(items):
    return len(set(items)) == len(items)


class ConditionalPolicyInput(InputModel):
    version: Literal["1.0.0"] = VERSION
    confirmed: bool = Field(strict=True)
    exhaustive: bool = Field(strict=True)
    domain_id: Key
    currency: Annotated[str, StringConstraints(pattern=r"^[A-Z]{3}$")]
    first_date: CivilDate
    second_date: CivilDate
    worlds: list[PolicyWorld] = Field(max_length=MAX_WORLDS)
    actions: list[PolicyAction] = Field(max_length=7)
    fees: list[PolicyFee] = Field(max_length=12)
    optional_goal: Key | None = None
    questions: list[PolicyQuestion] = Field(default_factory=list, max_length=MAX_QUESTIONS)
    max_unanswered: int = Field(default=0, ge=0, le=MAX_QUESTIONS, strict=True)

    @model_validator(mode="after")
    def check_scope(self):
        if not 0 < (self.second_date - self.first_date).days <= MAX_DAYS:
            raise ValueError("两个行动时点须相隔一至三十天。")
        for collection in (self.worlds, self.actions, self.fees, self.questions):
            if not _unique([row.id for row in collection]):
                raise ValueError("情景、行动、费用和问题各自需要唯一标识。")
        world_ids = {row.id for row in self.worlds}
        fee_ids = {row.id for row in self.fees}
        early_actions = {row.id for row in self.actions if row.slot != "second"}
        if any(not _unique(action.fees) or not set(action.fees) <= fee_ids or not _unique(action.completes)
               for action in self.actions):
            raise ValueError("行动须引用已声明的费用和不重复的目标。")
        if any(not set(world.gain_after) <= early_actions or not _unique(world.required)
               or self.optional_goal in world.required for world in self.worlds):
            raise ValueError("条件到账须引用首期可选行动，必做目标与可选目标须分别标记。")
        if any(not (fee.world_amounts.keys() | fee.qualification_tickets.keys()) <= world_ids for fee in self.fees):
            raise ValueError("费用须引用当前声明的情景。")
        if any(not _unique(row.yes_worlds) or not set(row.yes_worlds) <= world_ids for row in self.questions):
            raise ValueError("问题只能划分当前声明的情景。")
        if not _unique([fee.reflected_payment_id for fee in self.fees if fee.reflected_payment_id is not None]):
            raise ValueError("一笔已反映付款只能对应一个规范费用标识。")
        return self

    @property
    def horizon(self):
        return f"{self.first_date}/{self.second_date}"


def _digest(data):
    return sha256(canonical(data).encode()).hexdigest()


def current_policy_scope(state, request, *, session_instance, revision, authority_generation):
    # Exclude credentials from scope formation so the host can qualify a source
    # against an already defined policy. Include all other declared assumptions.
    domain = request.model_dump(mode="json", exclude={"fees": {"__all__": {"qualification_tickets"}}})
    return CompositionScope(
        session_instance=session_instance, revision=revision,
        authorization_epoch=str(authority_generation), evidence_epoch=_digest(state.model_dump(mode="json")),
        domain_id=request.domain_id, domain_version=_digest(domain), unit=request.currency, horizon=request.horizon,
        exhaustive=request.exhaustive, worlds=tuple(world.id for world in request.worlds),
    )


def policy_parameter_scope(scope: CompositionScope, fee_id: str, world: str):
    return ParameterScope("self", f"conditional_fee:{fee_id}", scope.unit, scope.horizon,
                          f"{scope.domain_id}:{world}", "decision")


def policy_parameter_epoch(scope: CompositionScope):
    return _digest(scope.model_dump(mode="json"))


@dataclass(frozen=True)
class _Outcome:
    optional: bool
    cash: Decimal
    policy: dict

    @property
    def point(self):
        return {"guaranteed_optional": self.optional, "worst_cash": _money(self.cash)}


def _frontier(outcomes):
    best = {}
    for outcome in outcomes:
        previous = best.get(outcome.optional)
        if previous is None or outcome.cash > previous.cash:
            best[outcome.optional] = outcome
    mandatory, optional = best.get(False), best.get(True)
    if mandatory and optional and mandatory.cash <= optional.cash:
        del best[False]
    return tuple(best[key] for key in sorted(best))


def _combine(branches, witness):
    for outcomes in product(*branches.values()):
        yield _Outcome(all(row.optional for row in outcomes), min(row.cash for row in outcomes),
                       witness({key: row.policy for key, row in zip(branches, outcomes)}))


def _fee_table(state, request, parameters, today, applied_event_ids):
    payments, refunded = _reflected_payments(state.cash)
    amounts, dependencies, missing, payment_evidence = {}, [], [], []
    applied = set(applied_event_ids)
    for world in request.worlds:
        amounts[world.id] = {}
        for fee in request.fees:
            key = f"{fee.id}:{world.id}"
            parameter = parameters.get(key)
            amount = fee.world_amounts.get(world.id, fee.amount)
            reason = "QUALIFIED_FEE_REQUIRED"
            if parameter is not None:
                try:
                    amount = _money_adapter.validate_python(parameter.value)
                except ValidationError:
                    reason = "PARAMETER_OUTSIDE_CASH_CONTRACT"
                dependencies.append({"fee_id": fee.id, "world": world.id, **{
                    field: value for field, value in asdict(parameter).items() if field not in {"value", "scope"}
                }})
            payment_id = fee.reflected_payment_id
            if payment_id is not None:
                match = "FEE_AMOUNT_UNAVAILABLE"
                if amount is not None:
                    if _matches_reflected_payment(payments, refunded, payment_id, amount, today):
                        amount = Decimal(0)
                        match = "MATCHED"
                    else:
                        amount = None
                        reason = "PAYMENT_RECONCILIATION_REQUIRED"
                        match = "RECONCILIATION_REQUIRED"
                payment_evidence.append({"fee_id": fee.id, "world": world.id, "payment_id": payment_id,
                                         "match": match, "cash_replayed": payment_id in payments and payment_id in applied})
            if amount is None:
                missing.append({"fee_id": fee.id, "world": world.id, "reason": reason})
            amounts[world.id][fee.id] = amount
    return amounts, dependencies, missing, payment_evidence


def _capacity_checker(state, request, today):
    declared = {row.date: row.minutes for row in state.capacity or []}
    shared_option = ResourceOption(option_id="conditional-policy", tasks=[])

    @cache
    def check(first_minutes, second_minutes):
        usage = dict(zip((request.first_date, request.second_date), (first_minutes, second_minutes)))
        if any(used > declared.get(day, 1440) for day, used in usage.items()):
            return "INFEASIBLE"
        adjusted = declared.copy()
        missing = False
        for day, used in usage.items():
            if used:
                missing |= day not in declared
                adjusted[day] = declared.get(day, 1440) - used
        available = state.model_copy(update={"capacity": [DayCapacity(date=day, minutes=minutes)
                                                          for day, minutes in adjusted.items()]})
        status = _time_feasibility(available, shared_option, today, True)["status"]
        if missing and status == "FEASIBLE":
            return "UNKNOWN"
        return status

    return check


def _charge(amounts, fees, optimistic):
    values = [amounts[fee] for fee in fees]
    if not optimistic and None in values:
        return None
    return sum((value for value in values if value is not None), Decimal(0))


def _solve(request, amount_table, balance, reserve, capacity, *, optimistic):
    idle = PolicyAction(id="idle-unused")
    first = [idle, *(row for row in request.actions if row.slot != "second")]
    second = [idle, *(row for row in request.actions if row.slot != "first")]
    worlds = {world.id: world for world in request.worlds}
    questions = {row.id: row for row in request.questions}
    partitions = {key: frozenset(question.yes_worlds) for key, question in questions.items()}

    @cache
    def stop(support, cash, question_minutes):
        observations = {}
        for key in support:
            world = worlds[key]
            observations.setdefault(world.observation, []).append(world)
        outcomes = []
        for early in first:
            early_fees = set(early.fees)
            first_debit = {key: _charge(amount_table[key], early_fees, optimistic) for key in support}
            if any(debit is None or cash - debit < reserve for debit in first_debit.values()):
                continue
            branch_fronts = {}
            for observation, branch_worlds in observations.items():
                branch = []
                for late in second:
                    if late is early and early is not idle:
                        continue
                    status = capacity(question_minutes + early.minutes, late.minutes)
                    if status == "INFEASIBLE" or (status != "FEASIBLE" and not optimistic):
                        continue
                    completed = set(early.completes) | set(late.completes)
                    if any(not set(world.required) <= completed for world in branch_worlds):
                        continue
                    late_fees = set(late.fees) - early_fees
                    paths, balances = [], []
                    for world in branch_worlds:
                        start = cash - first_debit[world.id]
                        release = world.gain_after.get(early.id, Decimal(0)) if early is not idle else Decimal(0)
                        debit = _charge(amount_table[world.id], late_fees, optimistic)
                        if debit is None or start + release - debit < reserve:
                            break
                        terminal_cash = start + release - debit
                        balances.append(terminal_cash)
                        paths.append({"id": world.id, "after_first": _money(start), "release": _money(release),
                                      "terminal_cash": _money(terminal_cash)})
                    if len(paths) == len(branch_worlds):
                        branch.append(_Outcome(request.optional_goal in completed, min(balances),
                                               {"observation": observation, "action": late.id if late is not idle else None,
                                                "worlds": paths, "completed": sorted(completed)}))
                branch_fronts[observation] = _frontier(branch)
            outcomes.extend(_combine(branch_fronts, lambda branches: {
                "first_action": early.id if early is not idle else None, "second": list(branches.values()),
            }))
        return _frontier(outcomes)

    @cache
    def solve(support, cash, minutes, available, unanswered):
        if cash < reserve or minutes > 1440:
            return ()
        outcomes = list(stop(support, cash, minutes))
        for key in available:
            question = questions[key]
            yes = tuple(world for world in support if world in partitions[key])
            no = tuple(world for world in support if world not in partitions[key])
            if not yes or not no or cash - question.cost < reserve:
                continue
            remaining = tuple(other for other in available if other != key)
            after = cash - question.cost
            used = minutes + question.minutes
            branches = {"yes": solve(yes, after, used, remaining, unanswered),
                        "no": solve(no, after, used, remaining, unanswered)}
            if unanswered:
                branches["unanswered"] = solve(support, after, used, remaining, unanswered - 1)
            outcomes.extend(_combine(branches, lambda answers: {
                "question": key, "cost": _money(question.cost), "minutes": question.minutes,
                "cash_after": _money(after), "branches": answers,
            }))
        return _frontier(outcomes)

    support = tuple(worlds)
    free_questions = tuple(question.id for question in questions.values() if question.cost == 0)
    return (solve(support, balance, 0, tuple(questions), request.max_unanswered),
            solve(support, balance, 0, free_questions, request.max_unanswered))


def _classified(known, optimistic):
    if known:
        return "CONDITIONAL_FEASIBLE"
    return "UNKNOWN" if optimistic else "NO_GUARANTEED_POLICY"


def evaluate_conditional_policy(state: ResourceState, request: ConditionalPolicyInput, *, scope: CompositionScope,
                                current_date: date | None = None, fact_cache: PublicFactCache | None = None,
                                publish=None):
    """Compute a conditional frontier and optionally publish inside the host's source check."""
    if (scope.domain_id, scope.unit, scope.horizon, scope.exhaustive, scope.worlds) != (
        request.domain_id, request.currency, request.horizon, request.exhaustive,
        tuple(world.id for world in request.worlds),
    ):
        raise ValueError("条件策略请求须匹配已核对的共同情景范围。")
    today = current_date if current_date is not None else datetime.now(UTC).date()
    result = {"version": VERSION, "method": CANDIDATE, "admission": "NOT_ADMITTED", "authority": "NONE",
              "scope": scope.model_dump(mode="json"), "optional_goal": request.optional_goal,
              "modeled_on": today.isoformat(), "frontier": [], "frontier_complete": False}

    def finish(status, **extra):
        completed = {**result, "status": status, **extra}
        return publish(completed) if publish is not None else completed

    if not request.confirmed:
        return finish("UNKNOWN", reason="POLICY_SCOPE_CONFIRMATION_REQUIRED")
    if not scope.exhaustive:
        return finish("UNKNOWN_COVERAGE")
    if not scope.worlds:
        return finish("CONFLICT")
    if request.first_date < today or (request.second_date - today).days > MAX_DAYS:
        return finish("UNKNOWN", reason="CURRENT_POLICY_DATES_REQUIRED")
    position, balance = _cash_position(state, today)
    if balance is None:
        return finish("UNKNOWN", reason=position["reason"])
    if state.cash.currency != request.currency:
        return finish("UNKNOWN", reason="CURRENCY_SCOPE_MISMATCH")
    if state.reserve is None:
        return finish("UNKNOWN", reason="RESERVE_REQUIRED")

    bindings = {f"{fee.id}:{world}": (ticket, policy_parameter_scope(scope, fee.id, world))
                for fee in request.fees for world, ticket in fee.qualification_tickets.items()}
    source_snapshot = fact_cache.snapshot(bindings, epoch=policy_parameter_epoch(scope), as_of=today) if (
        bindings and fact_cache is not None
    ) else None
    params = dict(source_snapshot.parameters) if source_snapshot is not None else {}
    applied = position["applied_event_ids"]
    amounts, dependencies, missing, payment_evidence = _fee_table(state, request, params, today, applied)
    capacity = _capacity_checker(state, request, today)
    known, baseline = _solve(request, amounts, balance, state.reserve, capacity, optimistic=False)
    optimistic, relaxed_baseline = _solve(request, amounts, balance, state.reserve, capacity, optimistic=True)
    modeled_status = _classified(known, optimistic)
    status = "UNKNOWN" if known and state.limits else modeled_status
    receipt = _digest([CANDIDATE, scope.model_dump(mode="json"), request.model_dump(mode="json"),
                       state.model_dump(mode="json"), source_snapshot.receipt_sha256 if source_snapshot else None])

    cash = state.cash
    cash_basis = {
        "kind": "REPLAYED_OPENING_BALANCE" if cash.opening_date is not None else "REPORTED_BALANCE",
        "anchor_date": (cash.opening_date or cash.balance_includes_through).isoformat(),
        "applied_event_ids": applied,
        "unreplayed_actual_event_ids": [event.id for event in cash.events if event.kind in ACTUAL and event.id not in applied],
        "estimated_event_ids": [event["id"] for event in position["estimates"]],
    }

    def publish_result():
        return finish(status, modeled_status=modeled_status, cash_basis=cash_basis,
                      fee_payment_evidence=payment_evidence,
                      opening_balance=position["balance"], reserve=_money(state.reserve),
                      frontier=[{**row.point, "policy": row.policy} for row in known],
                      optimistic_bounds=[row.point for row in optimistic],
                      frontier_complete=[row.point for row in known] == [row.point for row in optimistic],
                      without_paid_questions={"status": _classified(baseline, relaxed_baseline),
                                              "frontier": [row.point for row in baseline]},
                      missing_fees=missing, parameter_dependencies=dependencies, dependency_sha256=receipt,
                      unapplied_limits=state.limits)

    if source_snapshot is not None:
        published = fact_cache.publish(source_snapshot, publish_result, as_of=current_date)
        if published is None:
            raise ValueError("条件费用依据已变更，请重新核对和计算。")
        return published
    return publish_result()
