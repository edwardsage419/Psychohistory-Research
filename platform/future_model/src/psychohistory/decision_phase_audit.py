"""Source-bound records of phase screening, with historical authority only."""

from decimal import Decimal, InvalidOperation
from hashlib import sha256
import re

from .decision_continuity import bind_edits, scope_narrowing_source
from .decision_conversation_math import BOUNDS
from .decision_evidence import EvidenceSource, MAX_CLAIMS
from .decision_language import interpret
from .decision_semantics import bound_operator, source_anchor


_ROLES = {'constraint', 'strict_constraint', 'revision'}
_IDENTITY = re.compile(r'[a-f0-9]{32}')
_SOURCE_FIELDS = ('kind', 'field', 'subject', 'value', 'unit', 'source')


def _check_thresholds(field, thresholds):
    if not isinstance(thresholds, list) or not 1 <= len(thresholds) <= MAX_CLAIMS:
        raise ValueError('Invalid phase threshold history')
    previous, identities = None, set()
    for endpoint in thresholds:
        if not isinstance(endpoint, dict) or set(endpoint) != {
            'claim_id', 'source', 'value', 'unit', 'role', 'operator', 'supersedes',
        }:
            raise ValueError('Invalid phase threshold source')
        claim_id, role = endpoint['claim_id'], endpoint['role']
        source = EvidenceSource.model_validate(endpoint['source'])
        if (not isinstance(claim_id, str) or not _IDENTITY.fullmatch(claim_id) or claim_id in identities
                or not isinstance(role, str) or role not in _ROLES or not previous and role == 'revision'
                or endpoint['supersedes'] != (previous['id'] if previous else None)
                or previous and previous['source_revision'] >= source.revision):
            raise ValueError('Invalid phase threshold correction lineage')
        claim = {'id': claim_id, 'field': field, 'subject': '', 'kind': role, 'source': source.anchor.source,
                 'value': endpoint['value'], 'unit': endpoint['unit'], 'operator': endpoint['operator'],
                 'source_revision': source.revision, 'evidence_kind': 'fact', 'status': 'USER_CONFIRMED',
                 'confirmed_at': True, 'metadata': {'channel': 'user_self_report'}}
        reading = interpret(claim['source'], compose=True)
        contextual = [candidate for candidate, _ in bind_edits(claim['source'], reading['semantic'], [previous], {})
                      if candidate['field'] == field] if previous and role == 'revision' else []
        matches = [candidate for candidate in contextual or reading['claims']
                   if all(candidate[key] == claim[key] for key in _SOURCE_FIELDS)]
        if len(matches) != 1:
            raise ValueError('Phase threshold does not match its original source')
        [match] = matches
        if not isinstance(claim['operator'], str) or claim['operator'] != bound_operator(
            field, role, match['source'], match.get('operator'),
        ):
            raise ValueError('Phase comparison does not match its original or inherited comparison')
        previous = claim
        identities.add(claim_id)
    return previous


def _check_phase_source(receipt, phase, constraints):
    if not isinstance(receipt, dict) or set(receipt) != {
        'scope_claim_id', 'field', 'qualifier', 'qualifier_basis_claim_id', 'bound_claim_id', 'applied', 'authority',
        'thresholds',
    } or receipt['authority'] != 'NONE':
        raise ValueError('Invalid phase provenance or authority')
    if not isinstance(receipt['scope_claim_id'], str) or not _IDENTITY.fullmatch(receipt['scope_claim_id']):
        raise ValueError('Invalid scoped phase identity')
    qualifier = EvidenceSource.model_validate(receipt['qualifier'])
    reading = scope_narrowing_source(qualifier.anchor.source)
    if not reading or receipt['field'] != reading[1]:
        raise ValueError('Invalid phase qualifier source')
    match, field = reading
    phases = match['included'], match['excluded']
    if phase not in phases or receipt['applied'] is not (phase == phases[0]):
        raise ValueError('Archived selection contradicts the named phases')
    current = _check_thresholds(field, receipt['thresholds'])
    basis = [item for item in receipt['thresholds'] if item['source']['revision'] < qualifier.revision]
    if (current['id'] != receipt['bound_claim_id'] or not basis
            or receipt['qualifier_basis_claim_id'] != basis[-1]['claim_id']):
        raise ValueError('The phase source must bind its original and current threshold')
    existing = [constraint for constraint in constraints if constraint['id'] == f'talk-{field}']
    if phase == phases[1] and not existing:
        return phases
    if phase == phases[0] and len(existing) == 1:
        [constraint] = existing
        _, label, unit, _ = BOUNDS[field]
        try:
            exact = Decimal(constraint.get('threshold')) == Decimal(current['value'])
        except (InvalidOperation, TypeError):
            exact = False
        if exact and tuple(constraint.get(key) for key in ('label', 'unit', 'operator', 'source')) == (
            label, unit, current['operator'], current['source']):
            return phases
    raise ValueError('Saved constraints do not match phase applicability and source threshold')


def check_phase_provenance(provenance, phase_audit, state):
    selection = (phase_audit or {}).get('scope_phase')
    if not selection or not isinstance(provenance, dict) or set(provenance) != {'selection_source', 'bounds'}:
        raise ValueError('Phase provenance requires an explicit archived selection')
    source = EvidenceSource.model_validate(provenance['selection_source'])
    reading = scope_narrowing_source(source.anchor.source)
    if not reading:
        raise ValueError('Invalid source for the selected phase')
    match, selected_field = reading
    phases = match['included'], match['excluded']
    if selection['phase'] not in phases:
        raise ValueError('Archived selection contradicts the named phases')
    receipts = provenance['bounds']
    if not isinstance(receipts, list) or not 1 <= len(receipts) <= MAX_CLAIMS:
        raise ValueError('Invalid phase threshold sources')
    fields, identities = set(), set()
    for receipt in receipts:
        field_phases = _check_phase_source(receipt, selection['phase'], state.get('constraints', ()))
        field, scope_id = receipt['field'], receipt['scope_claim_id']
        if field_phases != phases or field in fields or scope_id in identities:
            raise ValueError('Phase selections cannot join different named pairs or duplicate sources')
        if (field == selected_field or scope_id == selection['scope_claim_id']) and (
            field, scope_id, receipt['qualifier'],
        ) != (selected_field, selection['scope_claim_id'], provenance['selection_source']):
            raise ValueError('The selected phase conflicts with its archived source')
        fields.add(field)
        identities.add(scope_id)


def _phase_threshold_source(claim, texts):
    raw, digest = texts.get(claim.get('source_revision'), ('', ''))
    source = claim['source']
    start = raw.find(source)
    if start < 0 or raw.find(source, start + 1) != -1 or sha256(raw.encode()).hexdigest() != digest:
        return None
    return {'revision': claim['source_revision'], 'raw_sha256': digest,
            'anchor': source_anchor(source, start, digest)}


def phase_provenance(projections, selection, claims, texts, constraints):
    """Collect the original and every confirmed correction needed to replay a phase."""
    scope_id, phase = selection
    known = {claim['id']: claim for claim in claims if claim.get('confirmed_at')
             and claim['status'] in {'USER_CONFIRMED', 'SUPERSEDED'}
             and claim['evidence_kind'] == 'fact' and not claim['subject']
             and (claim.get('metadata') or {}).get('channel') == 'user_self_report'}
    receipts = []
    selection_source = None
    for scope, prior, candidate in projections:
        proof = scope['metadata'].get('source_proof')
        if scope['id'] == scope_id:
            selection_source = _phase_threshold_source(scope, texts)
            if not selection_source or selection_source['anchor'] != candidate['target']:
                return None
        if not proof:
            continue
        field, thresholds, remaining = prior['field'], [], known.copy()
        claim = remaining.pop(prior['id'], None)
        while claim and claim['field'] == field and (source := _phase_threshold_source(claim, texts)):
            predecessor = claim['supersedes']
            thresholds.append({'claim_id': claim['id'], 'source': source, 'value': claim['value'],
                               'unit': claim['unit'], 'role': claim['kind'], 'operator': claim.get('operator'),
                               'supersedes': predecessor})
            if predecessor is None:
                receipt = {'scope_claim_id': scope['id'], 'field': field, 'qualifier': proof,
                           'qualifier_basis_claim_id': candidate['prior_claim_id'],
                           'bound_claim_id': prior['id'], 'applied': phase == scope['value'],
                           'authority': 'NONE', 'thresholds': list(reversed(thresholds))}
                try:
                    _check_phase_source(receipt, phase, constraints)
                except ValueError:
                    break  # Older confirmed claims can lack independently replayable context.
                receipts.append(receipt)
                break
            claim = remaining.pop(predecessor, None)
    if receipts and selection_source:
        return {'selection_source': selection_source, 'bounds': receipts}
    return None
