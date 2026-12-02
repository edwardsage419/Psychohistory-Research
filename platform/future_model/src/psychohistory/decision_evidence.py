"""Local conversational evidence, explicit corrections, and purpose restrictions.

The caller retains or authenticates the ledger server-side. Client-authored
claims may be passed to draft_claims, but neither a submitted ledger nor a
receipt supplied by itself establishes authority.
"""

from collections.abc import Callable, Iterable
from datetime import UTC, date, datetime
from decimal import Decimal
from hashlib import sha256
from typing import Annotated, Literal
import unicodedata

from pydantic import ConfigDict, Field, StringConstraints, field_validator, model_validator

from .contracts import canonical
from .decision_availability import calendar_window, resource_field, resource_unit_matches
from .decision_cognition import same_metric_unit
from .decision_history import CalendarMonthSource, CalendarReference, HistoricalBinding, HistoricalUse, budget_month
from .decision_semantics import bound_operator, comparison, income_basis, native_numeric_bound, source_anchor
from .decision_state import Identity, InputModel, Kind, Number, Quantity, Text, TextLine
from .decision_tardiness import RELATIVE_TARDINESS_MONTHS, TARDINESS_FIELD, calendar_tardiness_days, tardiness_month, tardiness_subject

ClaimOrigin = Literal['USER', 'LOCAL_MODEL', 'RULES']
Purpose = Literal['save', 'personalization', 'research', 'training']
Digest = Annotated[str, StringConstraints(pattern=r'^[0-9a-f]{64}$')]
MAX_CLAIMS = 96
_PURPOSES = ('save', 'personalization', 'research', 'training')
_HARD_ROLES = {'constraint', 'strict_constraint'}


def _hash(value):
    return sha256(canonical(value).encode()).hexdigest()


def _time(value):
    if 'T' not in value:
        raise ValueError('Evidence timestamps must be ISO 8601 with a timezone')
    try:
        stamp = datetime.fromisoformat(value)
        if stamp.tzinfo is not None:
            return stamp.astimezone(UTC)
    except (ValueError, OverflowError):
        pass
    raise ValueError('Evidence timestamps must be ISO 8601 with a timezone')


def _now():
    return datetime.now(UTC).isoformat()


def _normalized(value):
    return unicodedata.normalize('NFC', value or '').strip()


class _Frozen(InputModel):
    model_config = ConfigDict(frozen=True)


class RevisionBinding(_Frozen):
    prior_claim_id: Identity
    income_basis: Literal["税前", "税后"] | None = None


class ScopeNarrowingBinding(_Frozen):
    candidate_id: str = Field(pattern=r'^[a-f0-9]{24}$')
    prior_claim_id: Identity
    prior_source_revision: int = Field(ge=1, strict=True)
    excluded: Text
    origin_status: Literal["PROVISIONAL", "USER_CONFIRMED"] | None = Field(default=None, exclude_if=lambda value: value is None)


class TardinessBinding(_Frozen):
    candidate_id: str = Field(pattern=r'^[a-f0-9]{24}$')
    source_sha256: Digest
    basis_candidate_id: str = Field(pattern=r'^[a-f0-9]{24}$')
    basis_source_revision: int = Field(ge=1, strict=True)
    month: str = Field(pattern=r'^[0-9]{4}-(?:0[1-9]|1[0-2])$')
    mode: Literal['BICYCLE', 'BUS', 'SUBWAY', 'WALK', 'CAR']
    month_source: CalendarMonthSource | None = Field(default=None, exclude_if=lambda value: value is None)


class SourceSpan(_Frozen):
    start: int = Field(ge=0, strict=True)
    end: int = Field(gt=0, strict=True)


class EvidenceAnchor(_Frozen):
    id: str = Field(pattern=r'^[a-f0-9]{24}$')
    source: TextLine
    span: SourceSpan

    def matches_digest(self, digest):
        return self.model_dump() == source_anchor(self.source, self.span.start, digest)


class EvidenceSource(_Frozen):
    revision: int = Field(ge=1, strict=True)
    raw_sha256: Digest
    anchor: EvidenceAnchor

    @model_validator(mode='after')
    def validate_anchor(self):
        if not self.anchor.matches_digest(self.raw_sha256):
            raise ValueError('The source anchor must match the turn digest and range')
        return self


class ResourceWindow(_Frozen):
    resource: TextLine
    cycle: Literal['week', 'month']
    source_day: date
    period: EvidenceAnchor

    @model_validator(mode='after')
    def validate_window(self):
        windows = {'week': {'本周', '本星期', '本礼拜'}, 'month': {'本月'}}
        if ''.join(self.period.source.split()) not in windows[self.cycle]:
            raise ValueError('A resource window requires an explicit current period')
        calendar_window(self.source_day, self.cycle)
        return self

    def horizon(self):
        start, end = calendar_window(self.source_day, self.cycle)
        return f'{start.isoformat()}/{end.isoformat()}'


class ResourceDistribution(_Frozen):
    count: int = Field(ge=2, le=96, strict=True)
    count_anchor: EvidenceAnchor
    group: EvidenceSource
    quantity: EvidenceAnchor
    per_recipient: Number


def _contains_anchor(proof, child):
    start = child.span.start - proof.anchor.span.start
    end = child.span.end - proof.anchor.span.start
    return (0 <= start < end <= len(proof.anchor.source) and proof.anchor.source[start:end] == child.source
            and child.matches_digest(proof.raw_sha256))


class NumericQualification(_Frozen):
    prior_obligation_id: str = Field(pattern=r'^[a-f0-9]{24}$')
    original: EvidenceSource
    qualification: EvidenceSource
    amount: EvidenceAnchor
    period: EvidenceAnchor

    @model_validator(mode='after')
    def validate_origins(self):
        if self.original.revision >= self.qualification.revision:
            raise ValueError('A qualification must follow the original obligation')
        original = self.original.anchor
        for component in (self.amount, self.period):
            start = component.span.start - original.span.start
            end = component.span.end - original.span.start
            if (not 0 <= start < end <= len(original.source) or original.source[start:end] != component.source
                    or not component.matches_digest(self.original.raw_sha256)):
                raise ValueError('The numeric component must be anchored within the original obligation')
        return self


class SourceMetadata(_Frozen):
    version: Text | None = None
    observed_at: Text | None = None
    population: Text | None = None
    scope: Text | None = None
    channel: Literal['user_self_report', 'separate_source'] | None = None
    source_identity: Text | None = None
    published_date: Text | None = None
    retrieved_at: Text | None = None
    revision_binding: RevisionBinding | None = Field(default=None, exclude_if=lambda value: value is None)
    history: HistoricalBinding | None = Field(default=None, exclude_if=lambda value: value is None)
    scope_narrowing: ScopeNarrowingBinding | None = Field(default=None, exclude_if=lambda value: value is None)
    tardiness: TardinessBinding | None = Field(default=None, exclude_if=lambda value: value is None)
    numeric_qualification: NumericQualification | None = Field(default=None, exclude_if=lambda value: value is None)
    observation_source: EvidenceSource | None = Field(default=None, exclude_if=lambda value: value is None)
    source_proof: EvidenceSource | None = Field(default=None, exclude_if=lambda value: value is None)
    resource_window: ResourceWindow | None = Field(default=None, exclude_if=lambda value: value is None)
    distribution: ResourceDistribution | None = Field(default=None, exclude_if=lambda value: value is None)
    calendar_reference: CalendarReference | None = Field(default=None, exclude_if=lambda value: value is None)


def check_calendar_months(source, binding, reference):
    if isinstance(binding, HistoricalBinding) and binding.month_sources:
        if reference is None or any(
            not anchor.matches(source) or budget_month(anchor.source, date.fromisoformat(reference.day)) != key.period
            for anchor, key in zip(binding.month_sources, binding.keys, strict=True)
        ):
            raise ValueError("A historical budget month must match its original date and exact period source")
    if isinstance(binding, TardinessBinding) and (anchor := binding.month_source):
        if reference is None or not anchor.matches(source) or anchor.source not in RELATIVE_TARDINESS_MONTHS:
            raise ValueError("A late arrival month must retain its original date and exact period source")
        month = tardiness_month(anchor.source, date.fromisoformat(reference.day))
        if month is None or month.isoformat()[:7] != binding.month:
            raise ValueError("A late arrival month must match its original calendar date")


class ClaimInput(_Frozen):
    kind: Kind
    field: Text
    subject: TextLine
    value: TextLine
    unit: TextLine
    source: TextLine
    role: TextLine = ''
    metadata: SourceMetadata | None = None
    operator: Literal['<', '>', '<=', '>='] | None = Field(default=None, exclude_if=lambda value: value is None)

    @model_validator(mode='after')
    def known_claim_has_value(self):
        if self.kind != 'unknown' and not self.value.strip():
            raise ValueError('A known claim requires a value')
        if self.operator is not None and (
            not native_numeric_bound(self.field)
            or not bound_operator(self.field, self.role, self.source, self.operator)
        ):
            raise ValueError('The typed comparison does not match the claim')
        if self.metadata and self.metadata.calendar_reference and not (self.metadata.history or self.metadata.tardiness):
            raise ValueError('A calendar reference must accompany the scoped evidence interpreted from that date')
        if self.metadata and self.metadata.calendar_reference:
            check_calendar_months(self.source, self.metadata.history or self.metadata.tardiness,
                                  self.metadata.calendar_reference)
        if self.metadata and (binding := self.metadata.tardiness):
            if (self.kind != 'fact' or self.field != TARDINESS_FIELD
                    or self.subject != tardiness_subject(binding.month, binding.mode)
                    or self.role not in {'open_quantity', 'revision'} or self.metadata.channel != 'user_self_report'
                    or not self.value.isascii() or not self.value.isdecimal() or len(self.value) > 2
                    or not calendar_tardiness_days(binding.month, self.value, self.unit)):
                raise ValueError('A tardiness observation requires the exact month, mode and count of days')
        if self.metadata and (qualification := self.metadata.numeric_qualification):
            if (self.kind != 'fact' or self.role not in _HARD_ROLES or not native_numeric_bound(self.field)
                    or self.operator is None or self.metadata.channel != 'user_self_report'
                    or self.source != qualification.original.anchor.source):
                raise ValueError('Numeric qualification requires a hard bound and its exact original source')
        if self.metadata and (source := self.metadata.observation_source):
            if (self.kind != 'fact' or self.role not in {'open_quantity', 'revision'}
                    or not self.field.startswith('open_quantity:') or self.metadata.channel != 'user_self_report'
                    or self.source != source.anchor.source):
                raise ValueError('A sourced observation requires its complete original statement')
        if self.metadata and (proof := self.metadata.source_proof):
            if self.kind != 'fact' or self.metadata.channel != 'user_self_report' or self.source != proof.anchor.source:
                raise ValueError('A source proof must belong to its original user statement')
        if self.metadata and (scope := self.metadata.scope_narrowing) and scope.origin_status == 'USER_CONFIRMED':
            from .decision_continuity import scope_narrowing_source

            reading = scope_narrowing_source(self.source)
            if (self.role != 'scope_narrowing' or self.metadata.source_proof is None or self.subject or not reading
                    or (self.field, self.value, scope.excluded) !=
                    (f'scope_narrowing:{reading[1]}', reading[0]['included'], reading[0]['excluded'])):
                raise ValueError('A stage qualifier of confirmed evidence requires its exact separate source')
        if self.metadata and (window := self.metadata.resource_window):
            proof = self.metadata.source_proof
            if (not proof or self.role not in ('resource_capacity', 'resource_demand')
                    or bool(self.subject) != (self.role == 'resource_demand')
                    or not resource_unit_matches(window.resource, self.unit)
                    or self.field != resource_field(window.resource, self.unit, window.horizon())
                    or not _contains_anchor(proof, window.period)):
                raise ValueError('Resource evidence must retain its exact subject, resource and current period')
            lower, separator, upper = self.value.partition('..')
            qty = Quantity(lower=lower, upper=upper or lower, unit=self.unit, kind='fact', source=self.source)
            if qty.lower < 0 or separator and (not upper or self.role == 'resource_capacity'):
                raise ValueError('Resource capacity requires an exact nonnegative quantity')
        if self.metadata and (distribution := self.metadata.distribution):
            from .decision_collective_allocation import _distribution_predicate, _recipient_group
            from .decision_language import _qualified_number, interpret

            proof = self.metadata.source_proof
            group = distribution.group
            count, amount = distribution.count_anchor, distribution.quantity
            recipient = _recipient_group(group.anchor.source)
            if (self.role != 'resource_demand' or (window := self.metadata.resource_window) is None or proof is None
                    or (proof.revision, proof.raw_sha256) != (group.revision, group.raw_sha256)
                    or group.anchor.span.end > proof.anchor.span.start
                    or not _contains_anchor(group, count) or not _contains_anchor(proof, amount)
                    or recipient is None or count.span.start != group.anchor.span.start + recipient.start('count')
                    or count.source != recipient['count'] or _qualified_number(count.source) != str(distribution.count)
                    or not _distribution_predicate(self.source, amount.span.start - proof.anchor.span.start,
                                                   amount.span.end - proof.anchor.span.start, self.subject,
                                                   window.period.source, recipient['classifier'], window.resource)):
                raise ValueError('Resource distribution needs separate exact recipient and per-recipient sources')
            frames = interpret(amount.source, compose=True)['semantic']['frames']
            quantities = [frame['quantity_expression'] for frame in frames if frame.get('quantity_expression')]
            if (len(quantities) != 1 or quantities[0]['kind'] != 'scalar' or quantities[0]['unit'] != self.unit
                    or Decimal(quantities[0]['lower']) != distribution.per_recipient
                    or '..' in self.value
                    or distribution.per_recipient * distribution.count != Decimal(self.value)):
                raise ValueError('Resource demand must equal its exact source count times the per-recipient quantity')
        return self

    def content_sha256(self):
        return _hash(self.model_dump(mode='json'))

    def _duplicate_key(self):
        fields = (self.kind, self.field, self.subject, self.value, self.unit, self.source, self.role, self.operator)
        metadata = self.metadata or SourceMetadata()
        key = tuple(map(_normalized, (*fields, metadata.version, metadata.observed_at,
                                       metadata.population, metadata.scope, metadata.channel, metadata.source_identity,
                                       metadata.published_date, metadata.retrieved_at,
                                       metadata.revision_binding.prior_claim_id if metadata.revision_binding else None)))
        if metadata.scope_narrowing:
            return (*key, metadata.scope_narrowing.candidate_id, metadata.scope_narrowing.prior_claim_id)
        if metadata.numeric_qualification:
            qualification = metadata.numeric_qualification
            return (*key, qualification.prior_obligation_id, qualification.original.revision,
                    qualification.qualification.revision, qualification.qualification.anchor.id)
        if metadata.resource_window:
            return (*key, metadata.source_proof.revision, metadata.source_proof.anchor.id)
        return key

    def _key(self):
        return _normalized(self.field), _normalized(self.subject)

    def _group_key(self):
        scope = self.metadata.scope if self.metadata else None
        scoped = self.metadata and self.metadata.history is not None
        basis = scope if scoped or (self.role == 'scenario_score' and scope and scope.startswith('scenario-basis:')) else None
        return (*self._key(), basis)

    def _comparison_scope(self):
        metadata = self.metadata or SourceMetadata()
        basis = self.income_scope()
        return (*map(_normalized, (self.unit, metadata.observed_at, metadata.population, metadata.scope)), basis)

    def income_scope(self):
        if self.field in {"income", "income_min", "income_max"}:
            binding = self.metadata.revision_binding if self.metadata else None
            return income_basis(self.source) or (binding.income_basis if binding else None)
        return ''

    def _supported(self):
        if self.kind == 'unknown' or not self.source.strip() or self.role == 'previous':
            return False
        return self.role != 'conditional' or self.field == 'move_if_onsite_max'


class OperatorProof(_Frozen):
    """Receipt authenticated by an operator verifier installed by the caller."""

    claim_id: Identity
    content_sha256: Digest
    issuer: Text
    verified_at: Text
    receipt: Text

    @field_validator('verified_at')
    @classmethod
    def check_time(cls, value):
        _time(value)
        return value


ProofVerifier = Callable[[OperatorProof], bool]


class EvidenceEntry(_Frozen):
    claim_id: Identity
    claim: ClaimInput
    origin: ClaimOrigin
    recorded_at: Text
    confirmed_at: Text | None = None
    supersedes: Identity | None = None
    replaces_proposal: Identity | None = Field(default=None, exclude_if=lambda value: value is None)
    proposal_replacement_revision: int | None = Field(default=None, strict=True, ge=1, exclude_if=lambda value: value is None)
    operator_proof: OperatorProof | None = None
    source_revision: int | None = Field(default=None, strict=True, ge=1, exclude_if=lambda value: value is None)
    withdrawn_at: Text | None = Field(default=None, exclude_if=lambda value: value is None)
    withdrawn_revision: int | None = Field(default=None, strict=True, ge=1, exclude_if=lambda value: value is None)
    historical_uses: tuple[HistoricalUse, ...] = Field(default=(), max_length=96, exclude_if=lambda value: not value)


def _claim_id(claim, position):
    return _hash({'position': position, 'content_sha256': claim.content_sha256()})[:32]


def _validate_correction(candidate, prior):
    if (prior.confirmed_at is None or prior.withdrawn_at is not None
            or prior.claim._group_key() != candidate.claim._group_key()):
        raise ValueError('A correction must identify prior confirmed evidence about the same field and subject')
    old = prior.claim.metadata or SourceMetadata()
    new = candidate.claim.metadata or SourceMetadata()
    if old.tardiness or new.tardiness:
        if (not old.tardiness or not new.tardiness or
                (old.tardiness.basis_candidate_id, old.tardiness.basis_source_revision) !=
                (new.tardiness.basis_candidate_id, new.tardiness.basis_source_revision)):
            raise ValueError('A tardiness correction must retain the exact original observation source')
    same_identity = old.source_identity == new.source_identity
    # A proposal cannot carry a proof. The correction can earn its own proof
    # after confirmation, but it cannot replace a separately verified quote.
    self_report = old.channel == new.channel == 'user_self_report' and prior.operator_proof is None
    same_source = _normalized(prior.claim.source) == _normalized(candidate.claim.source)
    if not same_identity or not (self_report or same_source) or (old.channel and new.channel and old.channel != new.channel):
        raise ValueError('Different sources must remain separate evidence')


def _proof_matches(entry, proof):
    return proof.claim_id == entry.claim_id and proof.content_sha256 == entry.claim.content_sha256()


def _proof_trusted(proof, verifier):
    if proof is None or verifier is None:
        return False
    try:
        return verifier(proof) is True
    except Exception:
        return False


class EvidenceLedger(_Frozen):
    entries: tuple[EvidenceEntry, ...] = Field(default=(), max_length=MAX_CLAIMS)

    @model_validator(mode='after')
    def coherent_history(self):
        seen = {}
        corrected = set()
        replaced_proposals = set()
        hard_constraints = set()
        for index, entry in enumerate(self.entries, 1):
            if entry.claim_id != _claim_id(entry.claim, index):
                raise ValueError('Evidence identity does not match its recorded content')
            recorded = _time(entry.recorded_at)
            if entry.confirmed_at is None:
                if (entry.supersedes is not None or entry.replaces_proposal is not None or entry.operator_proof is not None
                        or entry.withdrawn_at is not None or entry.historical_uses):
                    raise ValueError('A proposal cannot correct or verify evidence')
            elif _time(entry.confirmed_at) < recorded:
                raise ValueError('Evidence confirmation predates its proposal')
            if entry.withdrawn_at is not None and _time(entry.withdrawn_at) < _time(entry.confirmed_at):
                raise ValueError('Evidence withdrawal predates its confirmation')
            if entry.withdrawn_revision is not None and (entry.withdrawn_at is None or
                    entry.source_revision and entry.withdrawn_revision <= entry.source_revision):
                raise ValueError('Evidence withdrawal must advance its conversation revision')
            binding = entry.claim.metadata.revision_binding if entry.claim.metadata else None
            tardiness = entry.claim.metadata.tardiness if entry.claim.metadata else None
            history = entry.claim.metadata.history if entry.claim.metadata else None
            source = entry.claim.metadata.observation_source if entry.claim.metadata else None
            source_proof = entry.claim.metadata.source_proof if entry.claim.metadata else None
            calendar = entry.claim.metadata.calendar_reference if entry.claim.metadata else None
            scope = entry.claim.metadata.scope_narrowing if entry.claim.metadata else None
            if scope and scope.origin_status == 'USER_CONFIRMED':
                base = seen.get(scope.prior_claim_id)
                if (not base or not base.confirmed_at or base.claim.role not in _HARD_ROLES | {'revision'}
                        or base.source_revision != scope.prior_source_revision or base.claim.subject
                        or entry.claim.field != f'scope_narrowing:{base.claim.field}'):
                    raise ValueError('A stage qualifier must retain its exact earlier confirmed threshold')
            if source and source.revision != entry.source_revision:
                raise ValueError('An observation must retain its original source revision')
            if source_proof and source_proof.revision != entry.source_revision:
                raise ValueError('Evidence must retain the revision of its source proof')
            if calendar and calendar.source_revision != entry.source_revision:
                raise ValueError('A calendar reference must retain its original source revision')
            if calendar is None and ((tardiness and tardiness.month_source) or (history and history.month_sources)):
                raise ValueError('Relative evidence requires its original calendar reference')
            if tardiness and (not entry.source_revision or
                    (binding is None and (entry.claim.role != 'open_quantity' or
                        tardiness.basis_source_revision != entry.source_revision or
                        tardiness.basis_candidate_id != tardiness.candidate_id)) or
                    (binding is not None and tardiness.basis_source_revision >= entry.source_revision)):
                raise ValueError('A tardiness entry must retain the original and current source revisions')
            if binding is not None:
                original = seen.get(binding.prior_claim_id)
                if (original is None or entry.claim.role != 'revision' or not entry.source_revision
                        or not original.source_revision or original.source_revision >= entry.source_revision
                        or original.claim._group_key() != entry.claim._group_key()
                        or not same_metric_unit(entry.claim.field, original.claim.unit, entry.claim.unit) or (entry.confirmed_at and
                            (entry.replaces_proposal or entry.supersedes) != binding.prior_claim_id)
                        or binding.income_basis != (original.claim.income_scope() or None)):
                    raise ValueError('A contextual revision must retain the original evidence binding')
            if entry.replaces_proposal is not None:
                prior = seen.get(entry.replaces_proposal)
                old = prior.claim.metadata if prior else None
                new = entry.claim.metadata
                if (entry.supersedes is not None or entry.replaces_proposal in replaced_proposals
                        or not binding or not prior or prior.confirmed_at is not None or not old
                        or old.channel != 'user_self_report' or new.channel != old.channel
                        or old.source_identity != new.source_identity or entry.proposal_replacement_revision is None
                        or entry.proposal_replacement_revision < entry.source_revision):
                    raise ValueError('Replacing a proposal requires its original unconfirmed user source')
                if prior.claim.role in _HARD_ROLES:
                    if bound_operator(prior.claim.field, prior.claim.role, prior.claim.source,
                                      prior.claim.operator) != entry.claim.operator:
                        raise ValueError('Replacing a proposed hard bound requires the exact comparison')
                    hard_constraints.add(entry.claim_id)
                replaced_proposals.add(entry.replaces_proposal)
            elif entry.proposal_replacement_revision is not None:
                raise ValueError('A replacement source revision requires an unconfirmed original')
            if entry.supersedes is not None:
                if entry.supersedes in corrected or entry.supersedes not in seen:
                    raise ValueError('Correction must refer to earlier, active evidence')
                prior = seen[entry.supersedes]
                _validate_correction(entry, prior)
                if entry.supersedes in hard_constraints:
                    if entry.claim.role not in _HARD_ROLES | {'revision'} or entry.claim.kind != 'fact':
                        raise ValueError('A hard constraint requires an explicit hard constraint revision')
                    # A bare revised number cannot silently turn a strict limit inclusive.
                    old_operator = (prior.claim.operator or comparison(prior.claim.source))
                    if entry.claim.role == 'revision' and (
                        prior.claim.role == 'strict_constraint' or old_operator in {'<', '>'}
                    ):
                        direction = old_operator[0] if old_operator in {'<', '>', '<=', '>='} else (
                            '>' if entry.claim.field.endswith('_min') else '<'
                        )
                        if (entry.claim.operator or comparison(entry.claim.source)) not in {direction, direction + '='}:
                            raise ValueError('Revising a strict hard constraint requires an explicit comparison')
                    hard_constraints.add(entry.claim_id)
                if _time(entry.confirmed_at) < _time(prior.confirmed_at):
                    raise ValueError('Correction predates its original confirmation')
                corrected.add(entry.supersedes)
            if entry.claim.role in _HARD_ROLES:
                hard_constraints.add(entry.claim_id)
            if entry.operator_proof is not None and (
                not entry.claim._supported() or not _proof_matches(entry, entry.operator_proof)
            ):
                raise ValueError('Verification receipt does not match the sourced claim')
            seen[entry.claim_id] = entry
        for entry in self.entries:
            if not entry.historical_uses:
                continue
            history = entry.claim.metadata.history if entry.claim.metadata else None
            previous_revision = entry.source_revision or 0
            if history is None or history.thresholds is None or not previous_revision:
                raise ValueError('A historical use must bind the original conditional evidence')
            for use in entry.historical_uses:
                if use.revision <= previous_revision:
                    raise ValueError('Historical evidence use must advance the conversation revision')
                previous_revision = use.revision
                for key, dependency_id in zip(history.keys, use.dependency_ids, strict=True):
                    dependency = seen.get(dependency_id)
                    source = dependency.claim.metadata.history if dependency and dependency.claim.metadata else None
                    if (source is None or source.keys != (key,) or dependency.confirmed_at is None
                            or not dependency.source_revision or dependency.source_revision >= use.revision
                            or (source.session_instance, source.authority_generation, source.grant_sha256) !=
                            (history.session_instance, history.authority_generation, history.grant_sha256)):
                        raise ValueError('Historical evidence use requires its exact confirmed quantity identities')
        return self

    def trace(self, *, verifier: ProofVerifier | None = None):
        superseded = {entry.supersedes for entry in self.entries if entry.supersedes is not None}
        obsolete = {entry.replaces_proposal for entry in self.entries if entry.replaces_proposal is not None}
        inactive = superseded | obsolete | {entry.claim_id for entry in self.entries if entry.withdrawn_at is not None}
        by_field = {}
        entries = []
        for entry in self.entries:
            by_field.setdefault(entry.claim._group_key(), []).append(entry)
            proof = entry.operator_proof
            verified = _proof_trusted(proof, verifier)
            if entry.claim_id in superseded:
                status = 'SUPERSEDED'
            elif entry.claim_id in obsolete:
                status = 'OBSOLETE'
            elif entry.withdrawn_at is not None:
                status = 'WITHDRAWN'
            elif entry.confirmed_at is None:
                status = 'PROVISIONAL'
            elif verified:
                status = 'EXTERNALLY_VERIFIED'
            else:
                status = 'USER_CONFIRMED'
            trace = entry.model_dump(mode='json', exclude={'operator_proof'})
            if verified:
                trace['operator_verification'] = proof.model_dump(mode='json', include={'issuer', 'verified_at', 'content_sha256'})
            entries.append({**trace, 'status': status})
        return {'entries': entries, 'groups': [
            _group(field, subject, rows, inactive) for (field, subject, _), rows in by_field.items()
        ]}


def _group(field, subject, entries, inactive):
    active = [entry for entry in entries if entry.claim_id not in inactive and entry.confirmed_at is not None]
    proposed = [entry.claim_id for entry in entries if entry.claim_id not in inactive and entry.confirmed_at is None]
    supported = [entry.claim for entry in active if entry.claim._supported()]
    value = unit = None
    if not supported:
        status = 'PROVISIONAL' if proposed and not active else 'UNKNOWN'
    elif len({claim._comparison_scope() for claim in supported}) > 1:
        status = 'INCOMPARABLE'
    elif len({_normalized(claim.value) for claim in supported}) > 1:
        status = 'CONFLICT'
    else:
        status = 'CONFIRMED'
        value = _normalized(supported[0].value)
        unit = _normalized(supported[0].unit) or None
    return {
        'field': field, 'subject': subject, 'status': status, 'value': value, 'unit': unit,
        'active_claim_ids': [entry.claim_id for entry in active], 'provisional_claim_ids': proposed,
        'claim_ids': [entry.claim_id for entry in entries],
    }


def draft_claims(ledger: EvidenceLedger, claims: Iterable[ClaimInput | dict], *, origin: ClaimOrigin = 'USER',
                 dismissed: Iterable[str] = (), source_revision: int | None = None):
    """Add immutable, deduplicated proposals without changing current evidence."""
    if origin not in ('USER', 'LOCAL_MODEL', 'RULES'):
        raise ValueError('Unknown evidence origin')
    entries = list(ledger.entries)
    retired = {key for entry in entries for key in (entry.supersedes, entry.replaces_proposal) if key is not None}
    inactive = retired | set(dismissed) | {entry.claim_id for entry in entries if entry.withdrawn_at is not None}
    known = {entry.claim._duplicate_key() for entry in entries if entry.claim_id not in inactive}
    for item in claims:
        claim = ClaimInput.model_validate(item)
        key = claim._duplicate_key()
        if key in known:
            continue
        if len(entries) >= MAX_CLAIMS:
            raise ValueError('The decision evidence ledger has reached its claim limit')
        entries.append(EvidenceEntry(claim_id=_claim_id(claim, len(entries) + 1), claim=claim,
                                     origin=origin, recorded_at=_now(), source_revision=source_revision))
        known.add(key)
    return EvidenceLedger(entries=tuple(entries))


def _replace_entry(ledger, claim_id, **changes):
    entries = tuple(entry.model_copy(update=changes) if entry.claim_id == claim_id else entry
                    for entry in ledger.entries)
    return EvidenceLedger(entries=entries)


def _find_entry(ledger, claim_id):
    try:
        return next(entry for entry in ledger.entries if entry.claim_id == claim_id)
    except StopIteration:
        raise ValueError('Unknown evidence claim') from None


def confirm_claim(ledger: EvidenceLedger, claim_id: str, *, mode='accept', supersedes: str | None = None,
                  replaces_proposal: str | None = None, proposal_replacement_revision: int | None = None):
    """Confirm an exact proposal or explicitly link a same-source correction."""
    if (mode not in ('accept', 'correct', 'replace_proposal') or (mode == 'correct') != (supersedes is not None)
            or (mode == 'replace_proposal') != (replaces_proposal is not None)):
        raise ValueError('Explicit corrections require the identity of the original claim')
    entry = _find_entry(ledger, claim_id)
    if entry.confirmed_at is not None:
        if (entry.supersedes != supersedes or entry.replaces_proposal != replaces_proposal
                or entry.proposal_replacement_revision != proposal_replacement_revision):
            raise ValueError('A confirmed evidence entry is immutable')
        return ledger
    if entry.claim.metadata and entry.claim.metadata.revision_binding and (
        (replaces_proposal or supersedes) != entry.claim.metadata.revision_binding.prior_claim_id
    ):
        raise ValueError('Confirm the specific prior evidence for this contextual revision')
    if entry.claim.role == 'revision' and mode != 'correct':
        superseded = {other.supersedes for other in ledger.entries if other.supersedes is not None}
        if any(other.confirmed_at is not None and other.withdrawn_at is None and other.claim_id not in superseded
               and other.claim._supported()
               and other.claim._key() == entry.claim._key() for other in ledger.entries):
            raise ValueError('A revision of existing evidence requires an explicit correction')
    return _replace_entry(ledger, claim_id, confirmed_at=_now(), supersedes=supersedes,
                          replaces_proposal=replaces_proposal, proposal_replacement_revision=proposal_replacement_revision)


def withdraw_claims(ledger: EvidenceLedger, claim_ids: Iterable[str], *, revision: int | None = None):
    """Stop using exact confirmed entries while preserving their immutable source and correction trail."""
    requested = set(claim_ids)
    superseded = {entry.supersedes for entry in ledger.entries if entry.supersedes is not None}
    available = {entry.claim_id for entry in ledger.entries
                 if entry.confirmed_at is not None and entry.withdrawn_at is None and entry.claim_id not in superseded}
    if not requested or not requested <= available:
        raise ValueError('只能撤回仍有效的已核对依据。')
    withdrawn_at = _now()
    return EvidenceLedger(entries=tuple(
        entry.model_copy(update={'withdrawn_at': withdrawn_at, 'withdrawn_revision': revision})
        if entry.claim_id in requested else entry
        for entry in ledger.entries
    ))


def use_historical_claim(ledger: EvidenceLedger, claim_id: str, *, revision: int, dependency_ids):
    entry = _find_entry(ledger, claim_id)
    if (entry.confirmed_at is None or entry.withdrawn_at is not None
            or any(other.supersedes == claim_id for other in ledger.entries)):
        raise ValueError('只能继续核对仍有效的历史条件。')
    use = HistoricalUse(revision=revision, dependency_ids=dependency_ids)
    return _replace_entry(ledger, claim_id, historical_uses=(*entry.historical_uses, use))


def verify_claim(ledger: EvidenceLedger, claim_id: str, proof: OperatorProof, *, verifier: ProofVerifier):
    """Attach only a proof accepted by a server-side trusted verifier."""
    entry = _find_entry(ledger, claim_id)
    if (entry.confirmed_at is None or entry.withdrawn_at is not None
            or any(other.supersedes == claim_id for other in ledger.entries)):
        raise ValueError('Only active confirmed evidence can be externally verified')
    if not isinstance(proof, OperatorProof) or not _proof_matches(entry, proof) or not entry.claim._supported():
        raise ValueError('Verification receipt does not match the sourced claim')
    if not _proof_trusted(proof, verifier):
        raise PermissionError('A trusted operator proof is required')
    if entry.operator_proof is not None and entry.operator_proof != proof:
        raise ValueError('A historical operator receipt is immutable')
    return _replace_entry(ledger, claim_id, operator_proof=proof)


class PurposeConsent(_Frozen):
    save: bool = Field(default=False, strict=True)
    personalization: bool = Field(default=False, strict=True)
    research: bool = Field(default=False, strict=True)
    training: bool = Field(default=False, strict=True)

    def allows(self, purpose: Purpose, *, active_save=False):
        return purpose == 'save' and self.save and active_save is True

    def status(self, *, active_save=False):
        return {purpose: {'requested': getattr(self, purpose), 'available': purpose == 'save',
                          'authorized': self.allows(purpose, active_save=active_save)} for purpose in _PURPOSES}
