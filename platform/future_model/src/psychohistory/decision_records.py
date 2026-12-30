"""Consent-scoped personal records, kept outside the research store."""

from contextlib import contextmanager
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from hashlib import sha256
import hmac
import json
import os
from pathlib import Path
import re
import secrets
import sqlite3
import stat
from uuid import uuid4

from .contracts import canonical
from .decision_calendar_audit import calendar_sources, check_calendar_sources
from .decision_evidence import ClaimInput, EvidenceSource, MAX_CLAIMS
from .decision_funding_audit import (
    FUNDING_SCHEDULE_OPTION, INDEPENDENT_FUNDING_AUDIT_VERSION, SHARED_FUNDING_AUDIT_VERSION, check_funding_schedule_audit,
)
from .decision_phase_audit import check_phase_provenance
from .decision_preferences import AdoptedPreference, Hindsight
from .decision_query import replay_archive
from .decision_resources import ResourceState, _cash_position, evaluate_resources
from .decision_route_scope import route_replacement_matches_sources
from .decision_state import DecisionState, HUB_VERSION, Quantity, SCHEMA_VERSION
from .decision_tardiness import TARDINESS_FIELD
from .storage import checked_path, fsync_directory


_ID = re.compile(r'[0-9a-f]{32}')
_SCHEMA = 1
MAX_LEGACY_SESSION_IDS = 65_536
_BACKUP_VERSION = '1.0.0'
_V05_WORKFLOW = '0.5.0'
_V05_BACKUP_VERSION = '1.1.0'
_RESOURCE_BACKUP_VERSION = '1.2.0'
_PHASE_AUDIT_BACKUP_VERSION = '1.3.0'
_OPEN_QUANTITY_BACKUP_VERSION = '1.4.0'
_TARDINESS_HISTORY_BACKUP_VERSION = '1.5.0'
_ROUTE_SOURCE_BACKUP_VERSION = '1.6.0'
_NUMERIC_QUALIFICATION_BACKUP_VERSION = '1.7.0'
_SCOPED_REPLACEMENT_BACKUP_VERSION = '1.8.0'
_OBSERVATION_REPLACEMENT_BACKUP_VERSION = '1.9.0'
_CALENDAR_SOURCE_BACKUP_VERSION = '1.10.0'
_ROUTE_REPLACEMENT_BACKUP_VERSION = '1.11.0'
_PHASE_PROVENANCE_BACKUP_VERSION = '1.12.0'
_FUNDING_SCHEDULE_BACKUP_VERSION = '1.13.0'
_SHARED_FUNDING_BACKUP_VERSION = '1.14.0'
_INDEPENDENT_FUNDING_BACKUP_VERSION = '1.15.0'
_QUERY_BACKUP_VERSION = '1.16.0'
_ENTITY_BACKUP_VERSION = '1.17.0'
_OPEN_QUANTITY_FIELDS = ('id', 'subject', 'field', 'value', 'unit', 'source', 'confirmed_at', 'source_revision')
_TARDINESS_HISTORY_FIELDS = ('id', 'subject', 'value', 'unit', 'source', 'confirmed_at', 'source_revision', 'status', 'supersedes')
_ROUTE_SOURCE_FIELDS = ('id', 'field', 'subject', 'value', 'unit', 'source')
_ROUTE_BOUND_FIELD = re.compile(r'route_walk_max:(?:工作日|周末)?:(?:任何一套都)?')
_ROUTE_OBSERVATION_FIELD = re.compile(r'route_walk_observed:[a-zA-Z0-9_-]{1,48}:(?:工作日|周末)?:(?:任何一套都)?')
_WITHDRAWAL_FIELDS = {'withdrawn_at', 'withdrawn_revision'}
_OBSERVATION_ENDPOINT_FIELDS = {'id', 'value', 'confirmed_at', 'status', 'proof'}
_OBSERVATION_LINK_FIELDS = {'replaces_proposal', 'proposal_replacement_revision'}
_SNAPSHOT_AUDITS = {'phase_audit', 'open_quantity_sources', 'tardiness_history', 'route_sources', 'numeric_qualifications',
                   'observation_replacements', 'calendar_sources', 'route_replacements', 'phase_provenance',
                   'funding_schedule', 'decision_query_audit'}
_RESOURCE_FIELDS = {'resource_state', 'resource_prediction'}
_COVERAGE = {
    'current_state': True, 'edit_history': True, 'confirmations': True,
    'action': True, 'reviews': True, 'sources': True,
}
_EXTERNAL_BACKUPS = 'Application deletion covers local records. Keep externally saved copies private and delete them separately.'


def _digest(value):
    return sha256(canonical(value).encode()).hexdigest()


def _decision_id(value):
    if not isinstance(value, str) or not _ID.fullmatch(value):
        raise ValueError('Invalid decision identity')
    return value


def _time(value):
    if not isinstance(value, str) or 'T' not in value:
        raise ValueError('Use an ISO 8601 timestamp with a timezone')
    try:
        timestamp = datetime.fromisoformat(value)
        if timestamp.tzinfo is None:
            raise ValueError('Missing timezone')
        return timestamp.astimezone(UTC)
    except (OverflowError, ValueError) as exc:
        raise ValueError('Use an ISO 8601 timestamp with a timezone') from exc


def _options(state):
    options = state.get('options')
    if not isinstance(options, list) or not options:
        raise ValueError('At least one option is required')
    ids = [row.get('id') for row in options if isinstance(row, dict)]
    if len(ids) != len(options) or any(not isinstance(value, str) or not value.strip() for value in ids):
        raise ValueError('Options require valid identities')
    if len(set(ids)) != len(ids):
        raise ValueError('Option identities must be unique')
    return ids


def _state_identity(state):
    if not isinstance(state, dict) or state.get('schema_version') != SCHEMA_VERSION or state.get('confirmed') is not True:
        raise ValueError('A confirmed decision state is required')
    try:
        if state.get('workflow_version') == _V05_WORKFLOW:
            from .decision_v05 import DecisionStateV05

            validated = DecisionStateV05.model_validate(state)
        else:
            validated = DecisionState.model_validate(state)
    except ValueError as exc:
        raise ValueError('The saved decision does not satisfy the decision schema') from exc
    _options(state)
    return validated.decision_id, validated.revision


def _check_origin(original, state):
    if original['question'] != state['question'] or original.get('understanding_receipt') != state.get('understanding_receipt'):
        raise ValueError('Revisions must preserve the original question and understanding receipt')


def _valid_analysis(state, analysis):
    version = _V05_WORKFLOW if state.get('workflow_version') == _V05_WORKFLOW else HUB_VERSION
    return (
        isinstance(analysis, dict) and analysis.get('hub_version') == version
        and analysis.get('decision_id') == state['decision_id']
        and type(analysis.get('revision')) is int and analysis['revision'] == state['revision']
        and analysis.get('input_hash') == _digest(state)
        and analysis.get('status') in ('CLARIFY', 'ANALYZED', 'UNRESOLVED')
    )


def _present(snapshot, *, include_source_audits=False):
    hidden = {'analysis_hash'}
    if not include_source_audits:
        hidden.update(('open_quantity_sources', 'route_sources'))
    public = {key: value for key, value in snapshot.items() if key not in hidden}
    analysis = public['analysis']
    try:
        valid = _valid_analysis(public['state'], analysis) and snapshot.get('analysis_hash') == _digest(analysis)
    except (TypeError, ValueError):
        valid = False
    if not valid:
        return {**public, 'analysis': None, 'analysis_status': 'RECOMPUTE_REQUIRED'}
    return {**public, 'analysis_status': 'AVAILABLE'}


def _schedule_only(snapshot):
    audit = snapshot.get('funding_schedule')
    return isinstance(audit, dict) and audit.get('scope') == 'SCHEDULE_ONLY'


def _audit_only(snapshot):
    return _schedule_only(snapshot) or 'decision_query_audit' in snapshot


def _checkpoints(record):
    return len(record['snapshots']), int(record['action'] is not None) + len(record['reviews'])


def _record_digest(record):
    return _digest({
        'decision_id': record['decision_id'], 'action': record['action'], 'reviews': record['reviews'],
        'snapshots': [
            {field: snapshot[field] for field in ('decision_id', 'revision', 'state', 'confirmed_at')}
            | {field: snapshot[field] for field in _RESOURCE_FIELDS | _SNAPSHOT_AUDITS if field in snapshot}
            for snapshot in record['snapshots']
        ],
    })


def _event_times(value, earliest, recorded):
    occurred = _time(value)
    if not _time(earliest) <= occurred <= recorded:
        raise ValueError('Event time must follow its prerequisite and cannot be in the future')
    return occurred.isoformat()


def _signature(payload, key):
    return hmac.new(key, payload.encode(), sha256).hexdigest()


def _superseded_reviews(reviews):
    return {review['supersedes_review'] for review in reviews if 'supersedes_review' in review}


def _coverage(options, chosen):
    return {option: 'CHOSEN' if option == chosen else 'UNOBSERVED' for option in options}


def _uses_v05(record):
    return any(snapshot['state'].get('workflow_version') == _V05_WORKFLOW for snapshot in record['snapshots']) or any(
        'hindsight' in review for review in record['reviews']
    )


def _backup_version(records):
    if any('decision_query_audit' in snapshot for record in records for snapshot in record['snapshots']):
        return _QUERY_BACKUP_VERSION
    if any(snapshot.get('funding_schedule', {}).get('version') == INDEPENDENT_FUNDING_AUDIT_VERSION
           for record in records for snapshot in record['snapshots']):
        return _INDEPENDENT_FUNDING_BACKUP_VERSION
    if any(snapshot.get('funding_schedule', {}).get('version') == SHARED_FUNDING_AUDIT_VERSION
           for record in records for snapshot in record['snapshots']):
        return _SHARED_FUNDING_BACKUP_VERSION
    if any('funding_schedule' in snapshot for record in records for snapshot in record['snapshots']):
        return _FUNDING_SCHEDULE_BACKUP_VERSION
    if any('phase_provenance' in snapshot for record in records for snapshot in record['snapshots']):
        return _PHASE_PROVENANCE_BACKUP_VERSION
    if any('route_replacements' in snapshot for record in records for snapshot in record['snapshots']):
        return _ROUTE_REPLACEMENT_BACKUP_VERSION
    if any('calendar_sources' in snapshot for record in records for snapshot in record['snapshots']):
        return _CALENDAR_SOURCE_BACKUP_VERSION
    if any('observation_replacements' in snapshot for record in records for snapshot in record['snapshots']):
        return _OBSERVATION_REPLACEMENT_BACKUP_VERSION
    if any(item.get('replaces_proposal') for record in records for snapshot in record['snapshots']
           for item in snapshot.get('tardiness_history', ())):
        return _SCOPED_REPLACEMENT_BACKUP_VERSION
    if any('numeric_qualifications' in snapshot for record in records for snapshot in record['snapshots']):
        return _NUMERIC_QUALIFICATION_BACKUP_VERSION
    if any('route_sources' in snapshot for record in records for snapshot in record['snapshots']):
        return _ROUTE_SOURCE_BACKUP_VERSION
    if any('tardiness_history' in snapshot for record in records for snapshot in record['snapshots']):
        return _TARDINESS_HISTORY_BACKUP_VERSION
    if any('open_quantity_sources' in snapshot for record in records for snapshot in record['snapshots']):
        return _OPEN_QUANTITY_BACKUP_VERSION
    if any('phase_audit' in snapshot for record in records for snapshot in record['snapshots']):
        return _PHASE_AUDIT_BACKUP_VERSION
    if any('resource_state' in snapshot for record in records for snapshot in record['snapshots']):
        return _RESOURCE_BACKUP_VERSION
    return _V05_BACKUP_VERSION if any(map(_uses_v05, records)) else _BACKUP_VERSION


def _check_adoption(adopted, review, decision_id, review_index):
    adoption = AdoptedPreference.model_validate(adopted)
    hindsight = review.get('hindsight', {})
    if adoption.model_dump(mode='json') != adopted or adoption.decision_id != decision_id or (
        adoption.review_index != review_index or adoption.source_kind != review['kind']
        or adopted['preferences'] != hindsight.get('current_preferences')
        or _time(adoption.adopted_at) < _time(review['recorded_at'])
    ):
        raise ValueError('The export contains an unrelated future preference adoption')


def _check_phase_audit(audit):
    if not isinstance(audit, dict) or not audit or set(audit) - {'scope_phase', 'dismissed_scope_candidates'}:
        raise ValueError('Invalid phase audit')
    if 'scope_phase' in audit:
        scope = audit['scope_phase']
        if (not isinstance(scope, dict) or set(scope) != {'scope_claim_id', 'phase'}
                or not isinstance(scope['phase'], str) or not 1 <= len(scope['phase']) <= 40):
            raise ValueError('Invalid confirmed phase audit')
        _decision_id(scope['scope_claim_id'])
    if 'dismissed_scope_candidates' in audit:
        dismissed = audit['dismissed_scope_candidates']
        if not isinstance(dismissed, dict) or not dismissed or any(
            not isinstance(key, str) or not re.fullmatch(r'[a-f0-9]{24}', key)
            or type(revision) is not int or revision < 1
            for key, revision in dismissed.items()
        ):
            raise ValueError('Invalid dismissed phase candidate audit')


def open_quantity_receipts(analysis):
    conversation = (analysis or {}).get('conversation')
    claims = conversation.get('confirmed_sources') if isinstance(conversation, dict) else None
    return [
        {key: item[key] for key in _OPEN_QUANTITY_FIELDS if key in item}
        for item in (claims if isinstance(claims, list) else ())
        if isinstance(item, dict) and isinstance(item.get('field'), str)
        and item['field'].startswith('open_quantity:') and item.get('status') == 'USER_CONFIRMED'
        and isinstance(item.get('metadata'), dict) and item['metadata'].get('channel') == 'user_self_report'
    ]


def _check_open_quantity_receipts(receipts):
    required = set(_OPEN_QUANTITY_FIELDS[:-1])
    if not isinstance(receipts, list) or not receipts:
        raise ValueError('Invalid open quantity sources')
    seen = set()
    for source in receipts:
        if (not isinstance(source, dict) or set(source) - {'source_revision'} != required
                or not all(isinstance(source[key], str) and source[key].strip() for key in required)
                or not source['field'].startswith('open_quantity:') or source['field'] == 'open_quantity:'
                or ('source_revision' in source
                    and (type(source['source_revision']) is not int or source['source_revision'] < 1))):
            raise ValueError('Invalid confirmed open quantity source')
        identity = _decision_id(source['id'])
        if identity in seen:
            raise ValueError('Duplicate open quantity source')
        seen.add(identity)
        _time(source['confirmed_at'])


def _tardiness_history(analysis):
    conversation = analysis.get('conversation')
    history = conversation.get('evidence_history') if isinstance(conversation, dict) else None
    receipts = []
    for item in history if isinstance(history, list) else ():
        metadata = item.get('metadata') if isinstance(item, dict) and item.get('field') == TARDINESS_FIELD else None
        if isinstance(metadata, dict) and metadata.get('tardiness') is not None:
            receipts.append({**{key: item[key] for key in _TARDINESS_HISTORY_FIELDS if key in item},
                             **{key: item[key] for key in _WITHDRAWAL_FIELDS if key in item},
                             **({'replaces_proposal': item['replaces_proposal']} if item.get('replaces_proposal') else {}),
                             'binding': metadata['tardiness']})
    return receipts


def _check_tardiness_history(history, open_sources):
    if not isinstance(history, list) or not 1 <= len(history) <= MAX_CLAIMS:
        raise ValueError('Invalid tardiness history')
    required = {*_TARDINESS_HISTORY_FIELDS, 'binding'}
    open_by_id = {item['id']: item for item in open_sources}
    seen, linked, candidates = {}, set(), set()
    for item in history:
        if not isinstance(item, dict) or set(item) - _WITHDRAWAL_FIELDS - {'replaces_proposal'} != required:
            raise ValueError('Invalid tardiness history entry')
        identity = _decision_id(item['id'])
        proposal = _decision_id(item['replaces_proposal']) if 'replaces_proposal' in item else None
        prior = _decision_id(item['supersedes']) if item['supersedes'] is not None else proposal
        status, source_revision = item['status'], item['source_revision']
        confirmed = None if status == 'OBSOLETE' else _time(item['confirmed_at'])
        if (identity in seen or type(source_revision) is not int or source_revision < 1
                or (status == 'OBSOLETE' and (prior is not None or item['confirmed_at'] is not None))
                or (proposal is not None and item['supersedes'] is not None)
                or status not in ('USER_CONFIRMED', 'SUPERSEDED', 'WITHDRAWN', 'UNKNOWN', 'CONFLICT', 'INCOMPARABLE', 'OBSOLETE')):
            raise ValueError('Invalid tardiness history identity or status')
        claim = ClaimInput(kind='fact', role='open_quantity' if prior is None else 'revision', field=TARDINESS_FIELD,
                           **{key: item[key] for key in ('subject', 'value', 'unit', 'source')},
                           metadata={'channel': 'user_self_report', 'tardiness': item['binding']})
        binding = claim.metadata.tardiness
        if binding is None or (binding.candidate_id, source_revision) in candidates:
            raise ValueError('Invalid or repeated tardiness source')
        candidates.add((binding.candidate_id, source_revision))
        basis = binding.basis_candidate_id, binding.basis_source_revision
        if prior is None:
            if basis != (binding.candidate_id, source_revision):
                raise ValueError('An original tardiness observation must retain its source identity')
        else:
            previous = seen.get(prior)
            if (previous is None or prior in linked or previous[0]['status'] != ('OBSOLETE' if proposal else 'SUPERSEDED')
                    or previous[0]['subject'] != item['subject'] or previous[0]['source_revision'] >= source_revision
                    or (not proposal and _time(previous[0]['confirmed_at']) > confirmed) or previous[1] != basis):
                raise ValueError('Invalid tardiness replacement')
            linked.add(prior)
        if status == 'WITHDRAWN':
            if (type(item.get('withdrawn_revision')) is not int or item['withdrawn_revision'] <= source_revision
                    or _time(item.get('withdrawn_at')) < confirmed):
                raise ValueError('Invalid tardiness withdrawal')
        elif _WITHDRAWAL_FIELDS.intersection(item):
            raise ValueError('An active or superseded tardiness entry cannot contain a withdrawal')
        if status == 'USER_CONFIRMED':
            expected = {key: item[key] for key in _OPEN_QUANTITY_FIELDS if key != 'field'} | {'field': TARDINESS_FIELD}
            if open_by_id.get(identity) != expected:
                raise ValueError('Active tardiness history must match its authorized readback')
        elif identity in open_by_id:
            raise ValueError('Inactive tardiness history cannot appear in readback')
        seen[identity] = (item, basis)
    if linked != {key for key, (item, _) in seen.items() if item['status'] in {'SUPERSEDED', 'OBSOLETE'}}:
        raise ValueError('Retired tardiness history requires a recorded correction')


def _recover_tardiness_history(snapshot):
    analysis = snapshot['analysis']
    if 'tardiness_history' in snapshot or not _valid_analysis(snapshot['state'], analysis):
        return []
    history = _tardiness_history(analysis)
    if history:
        try:
            _check_tardiness_history(history, snapshot.get('open_quantity_sources', ()))
        except ValueError:
            # The older format did not commit derived analysis to its history digest.
            return []
    return history


def _route_source_receipts(analysis):
    conversation = (analysis or {}).get('conversation')
    sources = conversation.get('confirmed_sources') if isinstance(conversation, dict) else None
    return [
        {key: item[key] for key in _ROUTE_SOURCE_FIELDS}
        for item in (sources if isinstance(sources, list) else ())
        if isinstance(item, dict)
        and item.get('status') == 'USER_CONFIRMED' and item.get('evidence_kind') == 'fact'
        and item.get('unit') == 'minute'
        and all(isinstance(item.get(key), str) for key in _ROUTE_SOURCE_FIELDS)
        and isinstance(item.get('metadata'), dict)
        and item['metadata'].get('channel') == 'user_self_report'
        and ((item.get('kind') in ('route_bound', 'revision') and item['field'].startswith('route_walk_max:'))
             or (item.get('kind') in ('route_observation', 'revision') and item['field'].startswith('route_walk_observed:')))
    ]


def _check_route_source_receipts(receipts):
    if not isinstance(receipts, list) or len(receipts) > MAX_CLAIMS:
        raise ValueError('Invalid route source receipts')
    seen = set()
    for item in receipts:
        if (not isinstance(item, dict) or set(item) != set(_ROUTE_SOURCE_FIELDS)
                or not all(isinstance(item[key], str) for key in _ROUTE_SOURCE_FIELDS)
                or not re.fullmatch(r'[\u4e00-\u9fff]{1,12}', item['subject'])
                or item['unit'] != 'minute' or not item['source'].strip()):
            raise ValueError('Invalid route source receipt')
        identity = _decision_id(item['id'])
        if identity in seen:
            raise ValueError('Repeated route source receipt')
        seen.add(identity)
        if _ROUTE_BOUND_FIELD.fullmatch(item['field']):
            lower = upper = item['value']
        elif _ROUTE_OBSERVATION_FIELD.fullmatch(item['field']) and item['value'].count('..') == 1:
            lower, upper = item['value'].split('..')
        else:
            raise ValueError('Invalid route source field or interval')
        interval = Quantity(lower=lower, upper=upper, unit='minute', kind='fact', source=item['source'])
        if interval.lower < 0:
            raise ValueError('Route source minutes cannot be negative')


def _route_replacements(analysis):
    conversation = analysis.get('conversation')
    history = conversation.get('evidence_history') if isinstance(conversation, dict) else None
    if not isinstance(history, list):
        return []
    by_id = {item['id']: item for item in history if isinstance(item, dict) and item.get('id')}
    superseded_by = {item['supersedes']: item['id'] for item in by_id.values() if item.get('supersedes')}
    receipts = []
    for current in by_id.values():
        proof = (current.get('metadata') or {}).get('source_proof')
        old_id = current.get('replaces_proposal')
        if not old_id or not proof or not _ROUTE_BOUND_FIELD.fullmatch(current['field']):
            continue
        prior = by_id.get(old_id, {})
        old_proof = (prior.get('metadata') or {}).get('source_proof')
        identity = ('field', 'subject', 'unit', 'evidence_kind')
        if (not old_proof or prior.get('kind') != 'route_bound' or current.get('kind') != 'revision'
                or current['evidence_kind'] != 'fact' or any(prior.get(key) != current[key] for key in identity)):
            raise ValueError('A route replacement requires both source proofs within the same scope')
        endpoints = {name: {**{field: claim[field] for field in _OBSERVATION_ENDPOINT_FIELDS - {'proof'}}, 'proof': source}
                     for name, claim, source in (('prior', prior, old_proof), ('current', current, proof))}
        endpoints['current'].update({field: current[field] for field in _OBSERVATION_LINK_FIELDS | _WITHDRAWAL_FIELDS
                                     if field in current})
        receipts.append({**{key: current[key] for key in ('field', 'subject', 'unit')}, **endpoints,
                         'authority': 'NONE', 'superseded_by': superseded_by.get(current['id'])})
    return receipts


def _check_route_replacements(receipts, route_sources):
    if not isinstance(receipts, list) or not 1 <= len(receipts) <= MAX_CLAIMS // 2:
        raise ValueError('Invalid route replacement history')
    active_by_id = {item['id']: item for item in route_sources}
    seen = set()
    for pair in receipts:
        if (not isinstance(pair, dict) or set(pair) != {'field', 'subject', 'unit', 'prior', 'current',
                                                       'authority', 'superseded_by'} or pair['authority'] != 'NONE'):
            raise ValueError('Invalid route replacement scope or authority')
        scope = {key: pair[key] for key in ('field', 'subject', 'unit')}
        prior, current = pair['prior'], pair['current']
        if (not isinstance(prior, dict) or set(prior) != _OBSERVATION_ENDPOINT_FIELDS
                or not isinstance(current, dict) or set(current) - _WITHDRAWAL_FIELDS !=
                _OBSERVATION_ENDPOINT_FIELDS | _OBSERVATION_LINK_FIELDS):
            raise ValueError('Invalid route replacement endpoints')
        old_id, new_id = _decision_id(prior['id']), _decision_id(current['id'])
        old_proof, new_proof = (EvidenceSource.model_validate(item['proof']) for item in (prior, current))
        status = current['status']
        confirmed = _time(current['confirmed_at'])
        replaced_at = current['proposal_replacement_revision']
        if (old_id == new_id or {old_id, new_id} & seen or prior['status'] != 'OBSOLETE' or prior['confirmed_at'] is not None
                or current['replaces_proposal'] != old_id or type(replaced_at) is not int
                or not old_proof.revision < new_proof.revision == replaced_at
                or status not in {'USER_CONFIRMED', 'SUPERSEDED', 'WITHDRAWN'}):
            raise ValueError('Invalid route replacement identity or chronology')
        superseded_by = pair['superseded_by']
        if (status == 'SUPERSEDED' and _decision_id(superseded_by) in {old_id, new_id}
                or status != 'SUPERSEDED' and superseded_by is not None):
            raise ValueError('Invalid subsequent route correction')
        if status == 'WITHDRAWN':
            if (type(current.get('withdrawn_revision')) is not int or current['withdrawn_revision'] <= new_proof.revision
                    or _time(current.get('withdrawn_at')) < confirmed):
                raise ValueError('Invalid route replacement withdrawal')
        elif _WITHDRAWAL_FIELDS.intersection(current):
            raise ValueError('Unexpected route replacement withdrawal')
        endpoints = [{**scope, 'id': item['id'], 'value': item['value'], 'source': proof.anchor.source}
                     for item, proof in ((prior, old_proof), (current, new_proof))]
        _check_route_source_receipts(endpoints)
        if not route_replacement_matches_sources(scope['field'], scope['subject'], old_proof.anchor.source,
                                                 prior['value'], new_proof.anchor.source, current['value']):
            raise ValueError('The route replacement does not match the archived scope and minutes')
        if (old_id in active_by_id or status == 'USER_CONFIRMED' and active_by_id.get(new_id) != endpoints[1]
                or status != 'USER_CONFIRMED' and new_id in active_by_id):
            raise ValueError('Route replacement history does not match active readback')
        seen.update((old_id, new_id))


def _numeric_qualifications(analysis):
    conversation = analysis.get('conversation')
    history = conversation.get('evidence_history') if isinstance(conversation, dict) else None
    if not isinstance(history, list):
        return []
    replacements = {item['supersedes']: item['id'] for item in history
                    if isinstance(item, dict) and item.get('supersedes')}
    receipts = []
    for item in history:
        metadata = item.get('metadata') if isinstance(item, dict) else None
        if not isinstance(metadata, dict) or metadata.get('numeric_qualification') is None:
            continue
        claim = {key: item[key] for key in ('field', 'subject', 'value', 'unit', 'source', 'operator', 'metadata')}
        claim.update(kind=item['evidence_kind'], role=item['kind'])
        receipts.append({'id': item['id'], 'status': item['status'], 'source_revision': item['source_revision'],
                         'confirmed_at': item['confirmed_at'], 'claim': claim,
                         'superseded_by': replacements.get(item['id']),
                         **{key: item[key] for key in _WITHDRAWAL_FIELDS if key in item}})
    return receipts


def _check_numeric_qualifications(receipts):
    if not isinstance(receipts, list) or not 1 <= len(receipts) <= MAX_CLAIMS:
        raise ValueError('Invalid numeric qualification history')
    required = {'id', 'status', 'source_revision', 'confirmed_at', 'claim', 'superseded_by'}
    seen = set()
    for item in receipts:
        if not isinstance(item, dict) or set(item) - _WITHDRAWAL_FIELDS != required:
            raise ValueError('Invalid numeric qualification receipt')
        identity = _decision_id(item['id'])
        claim = ClaimInput.model_validate(item['claim'])
        binding = claim.metadata.numeric_qualification if claim.metadata else None
        status = item['status']
        confirmed = _time(item['confirmed_at'])
        revision = item['source_revision']
        if (identity in seen or binding is None or type(revision) is not int or revision != binding.qualification.revision
                or status not in {'USER_CONFIRMED', 'SUPERSEDED', 'WITHDRAWN', 'UNKNOWN', 'CONFLICT', 'INCOMPARABLE'}):
            raise ValueError('Invalid numeric qualification status or origin')
        replacement = item['superseded_by']
        if (replacement is not None) != (status == 'SUPERSEDED') or (
            replacement is not None and _decision_id(replacement) == identity
        ):
            raise ValueError('Invalid numeric qualification replacement')
        if status == 'WITHDRAWN':
            withdrawn = item.get('withdrawn_revision')
            if type(withdrawn) is not int or withdrawn <= revision or _time(item.get('withdrawn_at')) < confirmed:
                raise ValueError('Invalid numeric qualification withdrawal')
        elif _WITHDRAWAL_FIELDS.intersection(item):
            raise ValueError('Unexpected numeric qualification withdrawal')
        seen.add(identity)


def _observation_replacements(analysis):
    conversation = analysis.get('conversation')
    history = conversation.get('evidence_history') if isinstance(conversation, dict) else None
    if not isinstance(history, list):
        return []
    by_id = {item['id']: item for item in history if isinstance(item, dict) and item.get('id')}
    receipts = []
    for item in by_id.values():
        observation = (item.get('metadata') or {}).get('observation_source')
        if observation is None or not item.get('replaces_proposal'):
            continue
        prior = by_id.get(item['replaces_proposal'], {})
        original = (prior.get('metadata') or {}).get('observation_source')
        if original is None or any(prior.get(key) != item[key] for key in ('field', 'subject', 'unit')):
            raise ValueError('A sourced observation replacement requires both original statements')
        endpoints = {name: {**{field: claim[field] for field in _OBSERVATION_ENDPOINT_FIELDS - {'proof'}}, 'proof': proof}
                     for name, claim, proof in (('prior', prior, original), ('current', item, observation))}
        endpoints['current'].update({field: item[field] for field in _OBSERVATION_LINK_FIELDS | _WITHDRAWAL_FIELDS
                                     if field in item})
        receipts.append({**{key: item[key] for key in ('field', 'subject', 'unit')}, **endpoints})
    return receipts


def _check_observation_replacements(receipts, open_sources):
    if not isinstance(receipts, list) or not 1 <= len(receipts) <= MAX_CLAIMS // 2:
        raise ValueError('Invalid observation replacements')
    open_by_id = {item['id']: item for item in open_sources}
    seen = set()
    for pair in receipts:
        if not isinstance(pair, dict) or set(pair) != {'field', 'subject', 'unit', 'prior', 'current'}:
            raise ValueError('Invalid observation scope')
        scope = {key: pair[key] for key in ('field', 'subject', 'unit')}
        prior, current = pair['prior'], pair['current']
        if (not isinstance(prior, dict) or set(prior) != _OBSERVATION_ENDPOINT_FIELDS
                or not isinstance(current, dict) or set(current) - _WITHDRAWAL_FIELDS !=
                _OBSERVATION_ENDPOINT_FIELDS | _OBSERVATION_LINK_FIELDS):
            raise ValueError('Invalid observation endpoints')
        origin_id, current_id = _decision_id(prior['id']), _decision_id(current['id'])
        proof_before, proof_after = (EvidenceSource.model_validate(item['proof']) for item in (prior, current))
        confirmed = _time(current['confirmed_at'])
        status = current['status']
        if (origin_id == current_id or {origin_id, current_id} & seen or prior['status'] != 'OBSOLETE'
                or prior['confirmed_at'] is not None or current['replaces_proposal'] != origin_id
                or type(current['proposal_replacement_revision']) is not int
                or not proof_before.revision < proof_after.revision <= current['proposal_replacement_revision']
                or status not in ('USER_CONFIRMED', 'SUPERSEDED', 'WITHDRAWN', 'UNKNOWN', 'CONFLICT', 'INCOMPARABLE')):
            raise ValueError('Invalid observation replacement identity or chronology')
        for endpoint, proof, role in ((prior, proof_before, 'open_quantity'), (current, proof_after, 'revision')):
            ClaimInput(kind='fact', role=role, **scope, value=endpoint['value'], source=proof.anchor.source,
                       metadata={'channel': 'user_self_report', 'observation_source': proof})
        if status == 'WITHDRAWN':
            if (type(current.get('withdrawn_revision')) is not int
                    or current['withdrawn_revision'] <= proof_after.revision or _time(current.get('withdrawn_at')) < confirmed):
                raise ValueError('Invalid observation withdrawal')
        elif _WITHDRAWAL_FIELDS.intersection(current):
            raise ValueError('Unexpected observation withdrawal')
        expected = {**scope, 'id': current_id, 'value': current['value'], 'confirmed_at': current['confirmed_at'],
                    'source': proof_after.anchor.source, 'source_revision': proof_after.revision}
        if (origin_id in open_by_id or status == 'USER_CONFIRMED' and open_by_id.get(current_id) != expected
                or status != 'USER_CONFIRMED' and current_id in open_by_id):
            raise ValueError('Observation history does not match currently authorized readback')
        seen.update((origin_id, current_id))


def _validate_exported_record(record):
    if not isinstance(record, dict) or set(record) != {'decision_id', 'snapshots', 'action', 'reviews'}:
        raise ValueError('The export contains an invalid decision record')
    decision_id = _decision_id(record['decision_id'])
    snapshots, action, reviews = record['snapshots'], record['action'], record['reviews']
    if not isinstance(snapshots, list) or not snapshots or not isinstance(reviews, list):
        raise ValueError('The export contains incomplete decision history')
    schedule_only = False
    for revision, snapshot in enumerate(snapshots, 1):
        base_fields = {
            'decision_id', 'revision', 'state', 'analysis', 'analysis_status', 'confirmed_at',
        }
        if not isinstance(snapshot, dict) or set(snapshot) - _SNAPSHOT_AUDITS not in (base_fields, base_fields | _RESOURCE_FIELDS):
            raise ValueError('The export contains an invalid decision snapshot')
        if revision == 1:
            schedule_only = _audit_only(snapshot)
        elif schedule_only != _audit_only(snapshot):
            raise ValueError('The saved decision kind cannot change across revisions')
        if _state_identity(snapshot['state']) != (decision_id, revision) or (
            snapshot['decision_id'], snapshot['revision']
        ) != (decision_id, revision) or type(snapshot['revision']) is not int:
            raise ValueError('The export contains mismatched decision identities')
        _check_origin(snapshots[0]['state'], snapshot['state'])
        _time(snapshot['confirmed_at'])
        if 'phase_audit' in snapshot:
            _check_phase_audit(snapshot['phase_audit'])
        if 'phase_provenance' in snapshot:
            check_phase_provenance(snapshot['phase_provenance'], snapshot.get('phase_audit'), snapshot['state'])
        if 'open_quantity_sources' in snapshot:
            _check_open_quantity_receipts(snapshot['open_quantity_sources'])
        if 'tardiness_history' in snapshot:
            _check_tardiness_history(snapshot['tardiness_history'], snapshot.get('open_quantity_sources', ()))
        if 'route_sources' in snapshot:
            _check_route_source_receipts(snapshot['route_sources'])
        if 'route_replacements' in snapshot:
            _check_route_replacements(snapshot['route_replacements'], snapshot.get('route_sources', ()))
        if 'numeric_qualifications' in snapshot:
            _check_numeric_qualifications(snapshot['numeric_qualifications'])
        if 'observation_replacements' in snapshot:
            _check_observation_replacements(snapshot['observation_replacements'], snapshot.get('open_quantity_sources', ()))
        check_calendar_sources(snapshot.get('calendar_sources'), snapshot.get('tardiness_history', ()))
        if 'resource_state' in snapshot:
            _check_resource(snapshot['resource_state'], snapshot['state'])
            if not isinstance(snapshot['resource_prediction'], dict):
                raise ValueError('The export contains an invalid resource prediction')
        if 'funding_schedule' in snapshot:
            check_funding_schedule_audit(snapshot['funding_schedule'], snapshot.get('resource_state'), snapshot['state'])
        if 'decision_query_audit' in snapshot:
            if 'resource_state' in snapshot or 'funding_schedule' in snapshot:
                raise ValueError('A historical trial cannot carry live resource state')
            replay_archive(snapshot['decision_query_audit'], snapshot['state']['question'])
    if action is None:
        if reviews:
            raise ValueError('The export contains observations without an actual action')
        return decision_id
    if not isinstance(action, dict) or set(action) != {'option_id', 'revision', 'coverage', 'occurred_at', 'recorded_at'}:
        raise ValueError('The export contains an invalid actual action')
    latest = snapshots[-1]
    if schedule_only:
        raise ValueError('A scheduling receipt cannot attest to an actual decision action')
    options, chosen = _options(latest['state']), action['option_id']
    if type(action['revision']) is not int or action['revision'] != latest['revision'] or chosen not in options:
        raise ValueError('The export contains an action unrelated to the latest revision')
    if action['coverage'] != _coverage(options, chosen):
        raise ValueError('The export contains invalid observation coverage')
    _event_times(action['occurred_at'], latest['confirmed_at'], _time(action['recorded_at']))
    fields = {'option_id', 'observation', 'kind', 'observed_at', 'recorded_at'}
    superseded = set()
    for index, review in enumerate(reviews, 1):
        if not isinstance(review, dict) or not fields <= set(review) <= fields | {'hindsight', 'adopted_preferences', 'supersedes_review', 'withdrawn_at'}:
            raise ValueError('The export contains an invalid observation')
        if review['option_id'] != chosen or review['kind'] not in ('real', 'synthetic') or (
            not isinstance(review['observation'], str) or not review['observation'].strip()
        ):
            raise ValueError('The export contains an observation unrelated to the actual action')
        if 'supersedes_review' in review:
            prior = review['supersedes_review']
            if type(prior) is not int or not 1 <= prior < index or prior in superseded or reviews[prior - 1]['kind'] != review['kind']:
                raise ValueError('The export contains invalid review lineage')
            if 'withdrawn_at' in reviews[prior - 1]:
                raise ValueError('The export contains a correction of a withdrawn review')
            superseded.add(prior)
        _event_times(review['observed_at'], action['occurred_at'], _time(review['recorded_at']))
        if 'withdrawn_at' in review and _time(review['withdrawn_at']) < _time(review['recorded_at']):
            raise ValueError('The export contains invalid withdrawal timing')
        if 'hindsight' in review and Hindsight.model_validate(review['hindsight']).model_dump(mode='json') != review['hindsight']:
            raise ValueError('The export contains an invalid hindsight entry')
        if 'adopted_preferences' in review:
            _check_adoption(review['adopted_preferences'], review, decision_id, index)
    return decision_id


def _check_resource(resource, decision_state):
    model = ResourceState.model_validate(resource)
    if {option.option_id for option in model.options} - set(_options(decision_state)):
        raise ValueError('Resource inputs must reference options from the same decision revision')
    return model


class DecisionRecords:
    """User-private SQLite files with a separately retained consent and deletion ledger."""

    def __init__(self, root):
        self.root = checked_path(root)
        self._ledger = self.root / 'consent.sqlite3'
        self._records = self.root / 'records.sqlite3'
        self._legacy_sessions = self.root / 'legacy-session-ids.sqlite3'

    def _check_root(self):
        checked_path(self.root)
        if any((directory / 'metadata.sqlite').exists() for directory in (self.root, *self.root.parents)):
            raise ValueError('Personal decisions require a separate directory from research storage')
        if self.root.exists():
            info = self.root.stat()
            if not stat.S_ISDIR(info.st_mode) or info.st_uid != os.getuid() or info.st_mode & 0o077:
                raise ValueError('Personal decisions require an owner-only directory')

    def _check_file(self, path):
        for entry in (path, *(path.with_name(path.name + suffix) for suffix in ('-journal', '-wal', '-shm'))):
            checked_path(entry)
            try:
                info = entry.stat()
            except FileNotFoundError:
                continue
            if not stat.S_ISREG(info.st_mode) or info.st_uid != os.getuid() or info.st_mode & 0o077 or info.st_nlink != 1:
                raise ValueError('Personal storage files must be private regular files')

    def _create_file(self, path):
        self._check_file(path)
        try:
            fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
        except FileExistsError:
            return
        os.close(fd)
        fsync_directory(self.root)

    @contextmanager
    def _database(self, *, write=False, path=None):
        self._check_root()
        path = self._ledger if path is None else path
        self._check_file(path)
        mode = 'rw' if write else 'ro'
        db = sqlite3.connect(path.as_uri() + f'?mode={mode}', uri=True, timeout=10)
        try:
            if write:
                self._write_settings(db, 'main')
                db.execute('PRAGMA main.synchronous=EXTRA')
            db.execute('BEGIN IMMEDIATE' if write else 'BEGIN')
            yield db
            db.commit()
        finally:
            db.close()

    def reserve_legacy_session(self, session_id):
        """Retain only a bounded hash of a v6/v7 client-minted control identifier."""
        digest = sha256(_decision_id(session_id).encode("ascii")).digest()
        self.root.mkdir(parents=True, exist_ok=True, mode=0o700)
        self._check_root()
        self._create_file(self._legacy_sessions)
        with self._database(write=True, path=self._legacy_sessions) as db:
            db.execute("CREATE TABLE IF NOT EXISTS used (digest BLOB PRIMARY KEY) WITHOUT ROWID")
            count, = db.execute("SELECT COUNT(*) FROM used").fetchone()
            if count >= MAX_LEGACY_SESSION_IDS:
                raise ValueError("旧版会话标识容量已满，请使用 v0.8。")
            inserted = db.execute("INSERT OR IGNORE INTO used VALUES (?)", (digest,))
            if inserted.rowcount != 1:
                raise KeyError("Session invalidated")

    @staticmethod
    def _write_settings(db, schema):
        if db.execute(f'PRAGMA {schema}.journal_mode').fetchone()[0] != 'delete':
            raise ValueError('Personal storage requires SQLite rollback journals')
        db.execute(f'PRAGMA {schema}.secure_delete=ON')

    @staticmethod
    def _authorization(db):
        version = db.execute('PRAGMA main.user_version').fetchone()[0]
        if version == 0:
            if db.execute('SELECT 1 FROM main.sqlite_master').fetchone():
                raise ValueError('Unrecognized personal consent ledger')
            return None, None
        if version != _SCHEMA:
            raise ValueError('Unrecognized personal consent ledger')
        row = db.execute('SELECT epoch, signing_key FROM main.consent').fetchone()
        if row is None or (row[0] is None) != (row[1] is None):
            raise ValueError('Unrecognized personal consent ledger')
        if row[0] is not None and (not isinstance(row[1], bytes) or len(row[1]) != 32):
            raise ValueError('Unrecognized personal consent ledger')
        return row

    @contextmanager
    def _authorized(self, epoch, *, write=False):
        self._check_root()
        self._check_file(self._ledger)
        if not self._ledger.exists():
            raise PermissionError('Active personal storage consent is required')
        with self._database(write=write) as db:
            active, key = self._authorization(db)
            if active is None or not isinstance(epoch, str) or active != epoch:
                raise PermissionError('Active personal storage consent is required')
            yield db, key

    def status(self):
        self._check_root()
        self._check_file(self._ledger)
        if not self._ledger.exists():
            return {'authorized': False, 'epoch': None}
        with self._database() as db:
            epoch, _ = self._authorization(db)
            return {'authorized': epoch is not None, 'epoch': epoch}

    def grant(self):
        self._check_root()
        self._check_file(self._records)
        if self._records.exists() and not self._ledger.exists():
            raise ValueError('Existing personal records require their original consent ledger')
        self.root.mkdir(parents=True, exist_ok=True, mode=0o700)
        self._check_root()
        self._create_file(self._ledger)
        with self._database(write=True) as db:
            epoch, _ = self._authorization(db)
            if db.execute('PRAGMA main.user_version').fetchone()[0] == 0:
                if self._records.exists():
                    raise ValueError('Existing personal records require their original consent ledger')
                db.execute('CREATE TABLE consent (id INTEGER PRIMARY KEY CHECK (id=1), epoch TEXT, signing_key BLOB)')
                db.execute('''CREATE TABLE history (
                    identity TEXT PRIMARY KEY, revision INTEGER NOT NULL, events INTEGER NOT NULL,
                    deleted INTEGER NOT NULL, content_hash TEXT
                )''')
                db.execute('INSERT INTO consent VALUES (1, NULL, NULL)')
                db.execute('PRAGMA main.user_version=1')
            if epoch is None:
                epoch = uuid4().hex
                db.execute('UPDATE consent SET epoch=?, signing_key=?', (epoch, secrets.token_bytes(32)))
            return {'authorized': True, 'epoch': epoch}

    def _content(self, db, *, write=False, create=False):
        self._check_file(self._records)
        if not self._records.exists():
            if not create:
                return False
            self._create_file(self._records)
        if not any(row[1] == 'personal' for row in db.execute('PRAGMA database_list')):
            mode = 'rw' if write else 'ro'
            db.execute('ATTACH DATABASE ? AS personal', (self._records.as_uri() + f'?mode={mode}',))
            if write:
                # SQLite commits the attached records and consent ledger together in
                # rollback-journal mode. Apply secure deletion to both files.
                self._write_settings(db, 'personal')
        version = db.execute('PRAGMA personal.user_version').fetchone()[0]
        if version == 0 and db.execute('SELECT 1 FROM personal.sqlite_master').fetchone() is None:
            if not create:
                return False
            db.execute('CREATE TABLE personal.records (decision_id TEXT PRIMARY KEY, payload TEXT NOT NULL)')
            db.execute('PRAGMA personal.user_version=1')
        elif version != _SCHEMA:
            raise ValueError('Unrecognized personal record store')
        return True

    @staticmethod
    def _history(db, decision_id):
        identity = _digest(decision_id)
        return db.execute(
            'SELECT revision, events, deleted, content_hash FROM main.history WHERE identity=?', (identity,),
        ).fetchone()

    @staticmethod
    def _record(db, decision_id):
        row = db.execute('SELECT payload FROM personal.records WHERE decision_id=?', (decision_id,)).fetchone()
        return json.loads(row[0]) if row else None

    @staticmethod
    def _write_record(db, record):
        decision_id = record['decision_id']
        db.execute('INSERT OR REPLACE INTO personal.records VALUES (?,?)', (decision_id, canonical(record)))
        db.execute('INSERT OR REPLACE INTO main.history VALUES (?,?,?,0,?)', (
            _digest(decision_id), *_checkpoints(record), _record_digest(record),
        ))

    @staticmethod
    def _matches_record(record, expected):
        try:
            return _checkpoints(record) == expected[:2] and _record_digest(record) == expected[3]
        except (TypeError, KeyError, ValueError):
            return False

    @classmethod
    def _verify_record(cls, record, expected):
        if not cls._matches_record(record, expected):
            raise ValueError('Personal history is incomplete or corrupted. Restore the latest authenticated export.')
        return record

    def _get_record(self, db, decision_id, *, write=False):
        history = self._history(db, _decision_id(decision_id))
        if history is None or history[2]:
            raise KeyError('Unknown decision')
        record = self._record(db, decision_id) if self._content(db, write=write) else None
        return self._verify_record(record, history)

    @staticmethod
    def _render(record, *, include_source_audits=False):
        return {**record, 'snapshots': [_present(item, include_source_audits=include_source_audits)
                                        for item in record['snapshots']]}

    def _all(self, db, *, write=False):
        expected = {key: tuple(history) for key, *history in db.execute(
            'SELECT identity, revision, events, deleted, content_hash FROM main.history WHERE deleted=0'
        )}
        records = []
        if self._content(db, write=write):
            for decision_id, payload in db.execute('SELECT decision_id,payload FROM personal.records ORDER BY decision_id'):
                counts = expected.pop(_digest(decision_id), None)
                if counts is None:
                    raise ValueError('Personal record is not authorized by the local ledger')
                records.append(self._verify_record(json.loads(payload), counts))
        if expected:
            raise ValueError('Personal history is incomplete. Restore the latest authenticated export.')
        return records

    def _adoptions(self, db, *, write=False):
        return [
            review['adopted_preferences'] for record in self._all(db, write=write)
            for review in record['reviews'] if 'adopted_preferences' in review
        ]

    def _check_preference_version(self, db, snapshot, previous=None):
        if snapshot is None or snapshot == previous or not snapshot.get('adopted_version_id'):
            return
        version_id = snapshot['adopted_version_id']
        for adoption in self._adoptions(db, write=True):
            if adoption['version_id'] == version_id and snapshot == {**adoption['preferences'], 'adopted_version_id': version_id}:
                return
        raise ValueError('The selected preference version is unavailable or its values or applicability were edited')

    def revoke(self, epoch):
        with self._authorized(epoch, write=True) as (db, _):
            if self._content(db, write=True):
                db.execute('DELETE FROM personal.records')
                db.execute('DROP TABLE IF EXISTS personal.entity_log')
            db.execute('DROP TABLE IF EXISTS main.entity_head')
            db.execute('UPDATE main.history SET revision=0, events=0, deleted=1, content_hash=NULL')
            if self._resource_reuse_exists(db):
                db.execute('DELETE FROM main.resource_reuse')
            if self._route_withdrawals_exist(db):
                db.execute('DELETE FROM main.route_withdrawals')
            if self._has_cash_reservations(db):
                db.execute('DELETE FROM main.cash_reservations')
            db.execute('UPDATE main.consent SET epoch=NULL, signing_key=NULL')
        return {'authorized': False, 'epoch': None, 'scope': 'local_store', 'external_backups': _EXTERNAL_BACKUPS}

    def save(self, epoch, state, analysis, *, resource_state=None, phase_audit=None, open_quantity_sources=None,
             phase_provenance=None, funding_schedule=None, decision_query_audit=None):
        with self._authorized(epoch, write=True) as (db, _):
            state = json.loads(canonical(state))
            analysis = json.loads(canonical(analysis))
            decision_id, revision = _state_identity(state)
            if not _valid_analysis(state, analysis):
                raise ValueError('Analysis does not match the confirmed decision revision')
            if decision_query_audit is not None:
                if resource_state is not None or funding_schedule is not None:
                    raise ValueError('A historical trial cannot carry live resource state')
                decision_query_audit = json.loads(canonical(decision_query_audit))
                replay_archive(decision_query_audit, state['question'])
            if phase_audit is not None:
                _check_phase_audit(phase_audit)
                phase_audit = json.loads(canonical(phase_audit))
            if phase_provenance is not None:
                check_phase_provenance(phase_provenance, phase_audit, state)
                phase_provenance = json.loads(canonical(phase_provenance))
            if open_quantity_sources is not None:
                _check_open_quantity_receipts(open_quantity_sources)
                if open_quantity_sources != open_quantity_receipts(analysis):
                    raise ValueError('Open quantity sources do not match the saved analysis')
                open_quantity_sources = json.loads(canonical(open_quantity_sources))
            tardiness_history = _tardiness_history(analysis)
            if tardiness_history:
                _check_tardiness_history(tardiness_history, open_quantity_sources or ())
            calendar = calendar_sources(analysis)
            check_calendar_sources(calendar, tardiness_history)
            route_sources = _route_source_receipts(analysis)
            if route_sources:
                _check_route_source_receipts(route_sources)
            route_replacements = _route_replacements(analysis)
            if route_replacements:
                _check_route_replacements(route_replacements, route_sources)
            numeric_qualifications = _numeric_qualifications(analysis)
            if numeric_qualifications:
                _check_numeric_qualifications(numeric_qualifications)
            observation_replacements = _observation_replacements(analysis)
            if observation_replacements:
                _check_observation_replacements(observation_replacements, open_quantity_sources or ())
            resource = _check_resource(resource_state, state) if resource_state is not None else None
            resource_data = resource.model_dump(mode='json') if resource is not None else None
            if funding_schedule is not None:
                check_funding_schedule_audit(funding_schedule, resource_data, state)
                funding_schedule = json.loads(canonical(funding_schedule))
            schedule_only = _schedule_only({'funding_schedule': funding_schedule})
            history = self._history(db, decision_id)
            preferences = state.get('preferences')
            if history is None:
                if revision != 1:
                    raise ValueError('The first saved decision revision must be 1')
                if not schedule_only and FUNDING_SCHEDULE_OPTION in _options(state):
                    raise ValueError('That option identity is reserved for a tracked funding schedule')
                self._check_preference_version(db, preferences)
                self._content(db, write=True, create=True)
                if self._record(db, decision_id) is not None:
                    raise ValueError('Decision has no active ledger entry')
                record = {'decision_id': decision_id, 'snapshots': [], 'action': None, 'reviews': []}
            else:
                if history[2]:
                    raise ValueError('Deleted decision identities cannot be reused')
                record = self._get_record(db, decision_id, write=True)
                original = record['snapshots'][0]
                if (schedule_only != _schedule_only(original)
                        or (decision_query_audit is not None) != ('decision_query_audit' in original)):
                    raise ValueError('The saved decision kind cannot change across revisions')
                if (not schedule_only and FUNDING_SCHEDULE_OPTION in _options(state)
                        and not any(FUNDING_SCHEDULE_OPTION in _options(item['state']) for item in record['snapshots'])):
                    raise ValueError('That option identity is reserved for a tracked funding schedule')
                _check_origin(record['snapshots'][0]['state'], state)
                if revision <= history[0]:
                    existing = record['snapshots'][revision - 1]
                    if (state == existing['state'] and existing.get('resource_state') == resource_data
                            and existing.get('phase_audit') == phase_audit
                            and ('phase_provenance' not in existing or existing['phase_provenance'] == phase_provenance)
                            and existing.get('funding_schedule') == funding_schedule
                            and existing.get('decision_query_audit') == decision_query_audit
                            and ('tardiness_history' not in existing or existing['tardiness_history'] == tardiness_history)
                            and ('calendar_sources' not in existing or existing['calendar_sources'] == calendar)
                            and ('route_sources' not in existing or existing['route_sources'] == route_sources)
                            and ('route_replacements' not in existing or existing['route_replacements'] == route_replacements)
                            and existing.get('numeric_qualifications', []) == numeric_qualifications
                            and existing.get('observation_replacements', []) == observation_replacements
                            and ('open_quantity_sources' not in existing
                                 or existing['open_quantity_sources'] == open_quantity_sources)):
                        return _present(existing)
                    raise ValueError('A saved revision cannot be replaced')
                if record['action'] is not None:
                    raise ValueError('Predecision snapshots are closed after recording the actual action')
                if revision != history[0] + 1:
                    raise ValueError('Revisions must be saved in consecutive order')
                latest = record['snapshots'][-1]['state']
                if latest.get('workflow_version') == _V05_WORKFLOW and state.get('workflow_version') != _V05_WORKFLOW:
                    raise ValueError('Use the v0.5 workbench to revise this decision')
                self._check_preference_version(db, preferences, latest.get('preferences'))
            snapshot = {
                'decision_id': decision_id, 'revision': revision, 'state': state, 'analysis': analysis,
                'analysis_hash': _digest(analysis), 'confirmed_at': datetime.now(UTC).isoformat(),
            }
            if resource is not None:
                snapshot['resource_state'] = resource_data
                snapshot['resource_prediction'] = evaluate_resources(resource)
            if phase_audit is not None:
                snapshot['phase_audit'] = phase_audit
            if phase_provenance is not None:
                snapshot['phase_provenance'] = phase_provenance
            if funding_schedule is not None:
                snapshot['funding_schedule'] = funding_schedule
            if decision_query_audit is not None:
                snapshot['decision_query_audit'] = decision_query_audit
            if open_quantity_sources:
                snapshot['open_quantity_sources'] = open_quantity_sources
            if tardiness_history:
                snapshot['tardiness_history'] = tardiness_history
            if calendar:
                snapshot['calendar_sources'] = calendar
            if route_sources or (record['snapshots'] and 'route_sources' in record['snapshots'][-1]):
                snapshot['route_sources'] = route_sources
            if route_replacements:
                snapshot['route_replacements'] = route_replacements
            if numeric_qualifications:
                snapshot['numeric_qualifications'] = numeric_qualifications
            if observation_replacements:
                snapshot['observation_replacements'] = observation_replacements
            record['snapshots'].append(snapshot)
            self._write_record(db, record)
            self._remove_resource_reuse(db, decision_id)
            return _present(snapshot)

    def list(self, epoch):
        with self._authorized(epoch) as (db, _):
            result = []
            for record in self._all(db):
                latest = record['snapshots'][-1]
                item = {key: latest['state'][key] for key in ('decision_id', 'question', 'revision')}
                if _schedule_only(latest):
                    item['scope'] = 'SCHEDULE_ONLY'
                result.append(item)
            return result

    def get(self, epoch, decision_id):
        with self._authorized(epoch) as (db, _):
            return self._render(self._get_record(db, decision_id))

    def saved_open_quantity(self, epoch, decision_id, subject, field):
        """Read an exact open quantity under the current local record grant."""
        with self._authorized(epoch) as (db, _):
            latest = self._get_record(db, decision_id)['snapshots'][-1]
            sources = latest.get('open_quantity_sources')
            if sources is None:
                sources = open_quantity_receipts(_present(latest)['analysis'])
            values = [item for item in sources if item.get('subject') == subject and item.get('field') == field]
            return {'status': 'HISTORICAL_READBACK' if values else 'NO_CONFIRMED_MATCH',
                    'authority': 'NONE', 'values': values, 'record_id': decision_id,
                    'record_revision': latest['revision']}

    @staticmethod
    def _route_withdrawals_exist(db):
        return db.execute(
            "SELECT 1 FROM main.sqlite_master WHERE type='table' AND name='route_withdrawals'"
        ).fetchone() is not None

    def saved_route_source(self, epoch, decision_id, claim_id, *, withdraw=False):
        """Read or withdraw one route source under the local record grant."""
        return self._saved_route_source(epoch, decision_id, claim_id=_decision_id(claim_id), withdraw=withdraw)

    def saved_route_by_scope(self, epoch, decision_id, target):
        return self._saved_route_source(epoch, decision_id, target=target)

    def _saved_route_source(self, epoch, decision_id, *, claim_id=None, target=None, withdraw=False):
        record_key = _digest(_decision_id(decision_id))
        with self._authorized(epoch, write=withdraw) as (db, _):
            latest = self._get_record(db, decision_id, write=withdraw)['snapshots'][-1]
            status = {"record_id": decision_id, "record_revision": latest["revision"], "authority": "NONE"}
            if claim_id is not None and self._route_source_withdrawn(db, record_key, claim_id):
                return {**status, "status": "WITHDRAWN"}
            if claim_id is None:
                if target is None:
                    return {**status, "status": "UNSUPPORTED_QUERY"}
                destination, timing, all_options = target
                if timing is None:
                    return {**status, "status": "NEEDS_TIME_SCOPE"}
            matches = latest.get('route_sources')
            if matches is None:
                analysis = _present(latest)['analysis']
                if claim_id is None and analysis is None:
                    return {**status, "status": "RECOMPUTE_REQUIRED"}
                matches = _route_source_receipts(analysis)
            if claim_id is None:
                fields = {f"route_walk_max:{timing}:任何一套都"}
                if not all_options:
                    fields.add(f"route_walk_max:{timing}:")
                matches = [item for item in matches if item["subject"] == destination and item["field"] in fields]
                if len(matches) > 1:
                    return {**status, "status": "AMBIGUOUS_SOURCE"}
            else:
                matches = [item for item in matches if item["id"] == claim_id]
            if len(matches) != 1:
                if withdraw:
                    raise ValueError("请选择最新保存记录中已确认的路线依据。")
                return {**status, "status": "NO_CONFIRMED_MATCH"}
            claim = matches[0]
            if not withdraw:
                if claim_id is None and self._route_source_withdrawn(db, record_key, claim["id"]):
                    return {**status, "status": "WITHDRAWN"}
                return {**status, "status": "HISTORICAL_READBACK", "claim": claim}

            db.execute("""CREATE TABLE IF NOT EXISTS main.route_withdrawals (
                record_key TEXT NOT NULL, claim_key TEXT NOT NULL, PRIMARY KEY (record_key, claim_key)
            ) WITHOUT ROWID""")
            db.execute("INSERT INTO main.route_withdrawals VALUES (?, ?)", (record_key, _digest(claim_id)))
            return {**status, "status": "WITHDRAWN"}

    def _route_source_withdrawn(self, db, record_key, claim_id):
        return self._route_withdrawals_exist(db) and db.execute(
            "SELECT 1 FROM main.route_withdrawals WHERE record_key=? AND claim_key=?",
            (record_key, _digest(claim_id)),
        ).fetchone() is not None

    @staticmethod
    def _resource_reuse_exists(db):
        return db.execute('SELECT 1 FROM main.sqlite_master WHERE type=? AND name=?', ('table', 'resource_reuse')).fetchone() is not None

    @staticmethod
    def _resource_reuse(db, decision_id):
        if DecisionRecords._resource_reuse_exists(db):
            return db.execute('SELECT token, revision FROM main.resource_reuse WHERE identity=?', (_digest(decision_id),)).fetchone()
        return None

    @staticmethod
    def _remove_resource_reuse(db, decision_id):
        if DecisionRecords._resource_reuse_exists(db):
            db.execute('DELETE FROM main.resource_reuse WHERE identity=?', (_digest(decision_id),))

    def grant_resource_reuse(self, epoch, decision_id, *, confirmed):
        if confirmed is not True:
            raise PermissionError('Explicit permission is required for cross-session resource reuse')
        with self._authorized(epoch, write=True) as (db, _):
            latest = self._get_record(db, decision_id, write=True)['snapshots'][-1]
            if 'resource_state' not in latest:
                raise ValueError('No confirmed resource snapshot is available for reuse')
            token = uuid4().hex
            db.execute('''CREATE TABLE IF NOT EXISTS main.resource_reuse (
                identity TEXT PRIMARY KEY, token TEXT NOT NULL, revision INTEGER NOT NULL
            )''')
            db.execute('INSERT OR REPLACE INTO main.resource_reuse VALUES (?,?,?)',
                       (_digest(decision_id), _digest(token), latest['revision']))
            return {'decision_id': decision_id, 'revision': latest['revision'], 'reuse_epoch': token, 'authorized': True}

    def revoke_resource_reuse(self, epoch, decision_id, reuse_epoch=None, *, confirmed=False):
        with self._authorized(epoch, write=True) as (db, _):
            if reuse_epoch is not None:
                self._require_resource_reuse(db, decision_id, reuse_epoch)
            elif confirmed is True:
                self._get_record(db, decision_id, write=True)
            else:
                raise PermissionError("请明确确认撤回共享资源授权。")
            self._remove_resource_reuse(db, decision_id)
            return {'decision_id': decision_id, 'reuse_epoch': None, 'authorized': False}

    def _require_resource_reuse(self, db, decision_id, reuse_epoch):
        grant = self._resource_reuse(db, _decision_id(decision_id))
        if (grant is None or not isinstance(reuse_epoch, str) or not _ID.fullmatch(reuse_epoch)
                or not hmac.compare_digest(grant[0], _digest(reuse_epoch))):
            raise PermissionError('Active cross-session resource permission is required')
        return grant[1]

    def resource_for_reuse(self, epoch, decision_id, reuse_epoch):
        """Return shared inputs only. A new decision must confirm its own option inputs."""
        with self._authorized(epoch) as (db, _):
            revision = self._require_resource_reuse(db, decision_id, reuse_epoch)
            latest = self._get_record(db, decision_id)['snapshots'][-1]
            if latest['revision'] != revision or 'resource_state' not in latest:
                raise PermissionError('The permitted resource revision is unavailable')
            resource = ResourceState.model_validate({**latest['resource_state'], 'options': []})
            if resource.cash is not None:
                held = self._reserved_cash(db, decision_id, resource.cash.currency)
                if held:
                    if resource.reserve is None:
                        raise PermissionError('The local cash reservations need a current explicit reserve')
                    resource = ResourceState.model_validate({**resource.model_dump(), 'reserve': resource.reserve + held})
            return resource

    @staticmethod
    def _has_cash_reservations(db):
        return db.execute("SELECT 1 FROM main.sqlite_master WHERE type='table' AND name='cash_reservations'").fetchone()

    @classmethod
    def _reserved_cash(cls, db, decision_id, currency):
        if not cls._has_cash_reservations(db):
            return Decimal(0)
        minor, = db.execute(
            'SELECT coalesce(sum(amount_minor), 0) FROM main.cash_reservations WHERE identity=? AND currency=? AND released=0',
            (_digest(decision_id), currency),
        ).fetchone()
        return Decimal(minor).scaleb(-2)

    def reserve_cash(self, epoch, decision_id, reuse_epoch, *, scope, label, amount_minor, currency, now,
                     confirmation=None, confirmed=False):
        """Reserve local shared cash and consume its readback in one SQLite transaction."""
        if (type(amount_minor) is not int or not 0 < amount_minor <= 10**12 or currency not in {'CNY', 'USD', 'EUR'}
                or not isinstance(label, str) or not label.strip() or len(label) > 120
                or type(confirmed) is not bool or confirmed != (confirmation is not None)):
            raise ValueError('An exact positive two-decimal amount and a named commitment are required')
        with self._authorized(epoch, write=confirmed) as (db, key):
            from .local_history import read_log, project
            if self._entity_head(db) and project(read_log(self, db, key, confirmed))["held"]:
                raise PermissionError("请先核对工作台预留，避免重复占用")
            revision = self._require_resource_reuse(db, decision_id, reuse_epoch)
            record = self._get_record(db, decision_id, write=confirmed)
            latest = record['snapshots'][-1]
            if latest['revision'] != revision or 'resource_state' not in latest:
                raise PermissionError('The permitted resource revision is unavailable')
            resource = ResourceState.model_validate(latest['resource_state'])
            _, cash = _cash_position(resource, now.date())
            if (cash is None or resource.cash.currency != currency or not resource.cash.source
                    or resource.reserve is None):
                raise ValueError('A current, same-currency cash source and reserve are required')
            held = self._reserved_cash(db, decision_id, currency)
            available = cash - resource.reserve - held
            amount = Decimal(amount_minor).scaleb(-2)
            binding = {'contract': 'cash-reservation/1', 'scope': scope, 'decision_id': decision_id,
                       'resource_revision': revision, 'source_sha256': _digest(latest['resource_state']),
                       'as_of': resource.as_of.isoformat(), 'object': label, 'currency': currency,
                       'unit': 'minor_2', 'amount_minor': amount_minor,
                       'available': format(available, 'f')}
            if amount > available:
                return {'status': 'INSUFFICIENT_LOCAL_CASH', 'authority': 'NONE',
                        'available': format(available, 'f'), 'currency': currency}
            if not confirmed:
                expires = (now + timedelta(minutes=2)).isoformat()
                return {**binding, 'status': 'NEEDS_CONFIRMATION', 'authority': 'NONE', 'expires': expires,
                        'readback_sha256': _signature(canonical([binding, expires, reuse_epoch]), key)}
            expires, digest = confirmation
            if (_time(expires) <= now or _time(expires) > now + timedelta(minutes=2)
                    or not hmac.compare_digest(digest, _signature(canonical([binding, expires, reuse_epoch]), key))):
                raise PermissionError('The local reservation readback is stale or belongs to another context')
            db.execute('''CREATE TABLE IF NOT EXISTS main.cash_reservations (
                id TEXT PRIMARY KEY, identity TEXT NOT NULL, currency TEXT NOT NULL,
                amount_minor INTEGER NOT NULL CHECK(amount_minor > 0),
                binding TEXT NOT NULL, released INTEGER NOT NULL DEFAULT 0 CHECK(released IN (0,1))
            )''')
            reservation_id = uuid4().hex
            db.execute('INSERT INTO main.cash_reservations VALUES (?,?,?,?,?,0)',
                       (reservation_id, _digest(decision_id), currency, amount_minor, canonical(binding)))
            self._remove_resource_reuse(db, decision_id)
            return {'reservation_id': reservation_id, 'status': 'LOCAL_CASH_RESERVED', 'authority': 'NONE',
                    'currency': currency, 'remaining': format(available - amount, 'f')}

    def release_cash_reservation(self, epoch, decision_id, reservation_id, *, confirmed):
        if confirmed is not True:
            raise PermissionError('Explicit confirmation is required to release local cash')
        with self._authorized(epoch, write=True) as (db, _):
            self._get_record(db, decision_id, write=True)
            if not self._has_cash_reservations(db) or db.execute(
                'UPDATE main.cash_reservations SET released=1 WHERE id=? AND identity=? AND released=0',
                (reservation_id, _digest(decision_id)),
            ).rowcount != 1:
                raise KeyError('No active local cash reservation matches this record')
            self._remove_resource_reuse(db, decision_id)
            return {'status': 'RELEASED', 'authority': 'NONE'}

    def cash_reservations(self, epoch, decision_id):
        with self._authorized(epoch) as (db, _):
            self._get_record(db, decision_id)
            if not self._has_cash_reservations(db):
                return []
            return [{**json.loads(binding), 'reservation_id': key, 'status': 'RELEASED' if released else 'RESERVED'}
                    for key, binding, released in db.execute(
                        'SELECT id,binding,released FROM main.cash_reservations WHERE identity=? ORDER BY rowid',
                        (_digest(decision_id),),
                    )]

    def compare_plans(self, epoch, decision_id, revision, other_id, other_revision, confirmed):
        """One transaction. Caller confirms that codes share a namespace for this comparison only."""
        from .joint_plan import history_index
        if confirmed is not True or decision_id == other_id:
            raise ValueError("请确认两个不同记录使用同一套任务编号")
        with self._authorized(epoch) as (db, _):
            indexes = []
            for key, rev in ((decision_id, revision), (other_id, other_revision)):
                snapshots = self._get_record(db, key)["snapshots"]
                if type(rev) is not int or rev != len(snapshots):
                    raise ValueError("请重新核对最新版本")
                item = snapshots[-1]
                audit = item.get("decision_query_audit", {})
                if audit.get("version") not in ("1.3.0", "1.4.0", "1.5.0"):
                    raise ValueError("仅支持联合规划记录")
                replay_archive(audit, item["state"]["question"])
                indexes.append(history_index(audit))
            left, right = indexes
            return dict(scope="HISTORICAL_AUDIT_ONLY", authority="NONE",
                        shared=[dict(code=k, before=left[k], after=right[k])
                                for k in sorted(left.keys() & right.keys())])

    def query_replay(self, epoch, decision_id, revision):
        with self._authorized(epoch) as (db, _):
            record = self._get_record(db, decision_id)
            if type(revision) is not int or not 1 <= revision <= len(record['snapshots']):
                raise ValueError('Select an existing historical trial revision')
            snapshot = record['snapshots'][revision - 1]
            if 'decision_query_audit' not in snapshot:
                raise ValueError('This revision does not contain a historical trial')
            return replay_archive(snapshot['decision_query_audit'], snapshot['state']['question'])

    def resource_replay(self, epoch, decision_id, *, revision=None):
        """Replay original inputs and keep actual observations separate from the prediction."""
        with self._authorized(epoch) as (db, _):
            record = self._get_record(db, decision_id)
            snapshots = record['snapshots']
            if revision is None:
                revision = len(snapshots)
            if type(revision) is not int or not 1 <= revision <= len(snapshots):
                raise ValueError('Select an existing confirmed revision for replay')
            snapshot = snapshots[revision - 1]
            if 'resource_state' not in snapshot:
                raise ValueError('No confirmed resource prediction is available for replay')
            submitted = ResourceState.model_validate(snapshot['resource_state'])
            original = snapshot['resource_prediction']
            replayed = evaluate_resources(submitted, current_date=date.fromisoformat(original['evaluated_on']))
            action = record['action']
            if action is not None and action['revision'] != revision:
                action = None
            history = record['reviews'] if action is not None else []
            superseded = _superseded_reviews(history)
            reviews = [review for index, review in enumerate(history, 1) if index not in superseded and 'withdrawn_at' not in review]
            outcomes = {option: 'UNOBSERVED' for option in _options(snapshot['state'])}
            if action is not None:
                outcomes[action['option_id']] = ('USER_REPORTED' if any(review['kind'] == 'real' for review in reviews)
                                                 else 'NO_REAL_REVIEW')
            return {
                'status': 'REPLAYED', 'decision_id': decision_id, 'revision': revision,
                'original_prediction': original, 'replayed_prediction': replayed, 'matches_original': original == replayed,
                'actual_action': action, 'reviews': reviews, 'outcome_coverage': outcomes, 'training': 'DISABLED',
                **({'review_history': history} if len(reviews) != len(history) else {}),
            }

    def action(self, epoch, decision_id, option_id, occurred_at, revision, *, allow_v05=True):
        with self._authorized(epoch, write=True) as (db, _):
            record = self._get_record(db, decision_id, write=True)
            if not allow_v05 and _uses_v05(record):
                raise ValueError('Use the v0.5 workbench to record this action')
            latest = record['snapshots'][-1]
            if _audit_only(latest):
                raise ValueError('A scheduling receipt cannot attest to an actual decision action')
            if type(revision) is not int or revision != latest['revision']:
                raise ValueError('The action must name the latest confirmed revision')
            options = _options(latest['state'])
            if option_id not in options:
                raise ValueError('Choose an option from the latest confirmed revision')
            recorded = datetime.now(UTC)
            occurred = _event_times(occurred_at, latest['confirmed_at'], recorded)
            action = record['action']
            if action is not None:
                if action['option_id'] == option_id and action['occurred_at'] == occurred:
                    return action
                raise ValueError('The recorded actual action is immutable')
            action = {
                'option_id': option_id, 'occurred_at': occurred, 'recorded_at': recorded.isoformat(),
                'revision': revision,
                'coverage': _coverage(options, option_id),
            }
            record['action'] = action
            self._write_record(db, record)
            return action

    def correct_review(self, epoch, decision_id, observation, observed_at, kind, *, review_index, action_revision,
                       confirmed):
        if confirmed is not True:
            raise PermissionError('Explicit confirmation is required to correct a review')
        return self.review(epoch, decision_id, observation, observed_at, kind,
                           correction=(review_index, action_revision))

    def review(self, epoch, decision_id, observation, observed_at, kind, *, hindsight=None, allow_v05=True,
               correction=None):
        with self._authorized(epoch, write=True) as (db, _):
            record = self._get_record(db, decision_id, write=True)
            if not allow_v05 and (hindsight is not None or _uses_v05(record)):
                raise ValueError('Use the v0.5 workbench to record this review')
            action = record['action']
            if action is None:
                raise ValueError('Record the actual action before reviewing it')
            if not isinstance(kind, str) or kind.lower() not in ('real', 'synthetic'):
                raise ValueError('Specify whether the review is real or synthetic')
            if not isinstance(observation, str) or not observation.strip():
                raise ValueError('An observation is required')
            recorded = datetime.now(UTC)
            review = {
                'option_id': action['option_id'], 'observation': observation, 'kind': kind.lower(),
                'observed_at': _event_times(observed_at, action['occurred_at'], recorded),
                'recorded_at': recorded.isoformat(),
            }
            if hindsight is not None:
                review['hindsight'] = Hindsight.model_validate(hindsight).model_dump(mode='json')
            if correction is not None:
                target, revision = correction
                if (type(revision) is not int or revision != action['revision'] or type(target) is not int
                        or not 1 <= target <= len(record['reviews']) or record['reviews'][target - 1]['kind'] != review['kind']):
                    raise ValueError('Select a review of the same kind and actual action revision')
                review['supersedes_review'] = target
            dedup = ('observation', 'kind', 'observed_at', 'hindsight', 'supersedes_review')
            for existing in record['reviews']:
                if all(existing.get(field) == review.get(field) for field in dedup):
                    return existing
            if correction is not None and (
                target in _superseded_reviews(record['reviews']) or 'withdrawn_at' in record['reviews'][target - 1]
            ):
                raise ValueError('Select a current review to correct')
            record['reviews'].append(review)
            self._write_record(db, record)
            return review

    def withdraw_review(self, epoch, decision_id, *, review_index, action_revision, confirmed):
        if confirmed is not True:
            raise PermissionError('Explicit confirmation is required to withdraw a review')
        with self._authorized(epoch, write=True) as (db, _):
            record = self._get_record(db, decision_id, write=True)
            action, reviews = record['action'], record['reviews']
            if (action is None or type(action_revision) is not int or action_revision != action['revision']
                    or type(review_index) is not int or not 1 <= review_index <= len(reviews)):
                raise ValueError('Select a review from the actual action revision')
            review = reviews[review_index - 1]
            if review_index in _superseded_reviews(reviews):
                raise ValueError('Select a current review to withdraw')
            if 'withdrawn_at' not in review:
                review['withdrawn_at'] = datetime.now(UTC).isoformat()
                self._write_record(db, record)
            return {'review_index': review_index, 'action_revision': action_revision,
                    'withdrawn_at': review['withdrawn_at']}

    def feedback_projection(self, epoch, decision_id, *, at=None):
        """Rebuild UTC microsecond evidence from authenticated local history only."""
        from .decision_event_projection import Event, project

        def tick(value):
            delta = _time(value) - datetime(1970, 1, 1, tzinfo=UTC)
            return (delta.days * 86400 + delta.seconds) * 1000000 + delta.microseconds

        with self._authorized(epoch) as (db, _):
            record = self._get_record(db, decision_id)
            action = record['action']
            instant = tick(datetime.now(UTC).isoformat() if at is None else at)
            if not action or tick(action['recorded_at']) > instant:
                return {'schema': 'feedback/1', 'status': 'UNKNOWN', 'authority': 'NONE'}
            snapshot = record['snapshots'][action['revision'] - 1]
            events, roots = [], {}
            for index, review in enumerate(record['reviews'], 1):
                if review['kind'] != 'real':
                    continue
                root = roots[index] = roots.get(review.get('supersedes_review'), index)
                event = Event(decision_id, str(root), action['option_id'], str(index),
                              _digest(review['observation']), 0, index,
                              tick(review['observed_at']), tick(review['recorded_at']))
                events.append(event)
                if 'withdrawn_at' in review:
                    when = tick(review['withdrawn_at'])
                    events.append(Event(decision_id, str(root), action['option_id'], f'withdraw:{index}',
                                        _digest(review['withdrawn_at']), 0, index + 1, when, when, withdrawn=True))
            evidence = project(events, session=decision_id, at=instant, host_receipts={e.receipt() for e in events})
            return {'schema': 'feedback/1', 'authority': 'NONE', 'training_allowed': False,
                    'prediction_sha256': _digest(snapshot['analysis']), 'action': action,
                    'selection': snapshot['analysis'].get('conversation', {}).get('selection'),
                    'observations': evidence, 'error': None, 'baseline': None,
                    'candidate': snapshot['analysis'].get('hub_version'), 'fallback': 'NO_CALIBRATED_TARGET'}

    def preferences(self, epoch):
        with self._authorized(epoch) as (db, _):
            return sorted(self._adoptions(db), key=lambda version: (version['adopted_at'], version['version_id']), reverse=True)

    def adopt_preferences(self, epoch, decision_id, review_index, confirmed):
        with self._authorized(epoch, write=True) as (db, _):
            if confirmed is not True:
                raise ValueError('Explicit confirmation is required to adopt future preferences')
            record = self._get_record(db, decision_id, write=True)
            if type(review_index) is not int or not 1 <= review_index <= len(record['reviews']):
                raise ValueError('Select an existing review')
            review = record['reviews'][review_index - 1]
            preferences = review.get('hindsight', {}).get('current_preferences')
            if preferences is None:
                raise ValueError('The selected review has no current preference statement')
            if 'adopted_preferences' not in review:
                if review_index in _superseded_reviews(record['reviews']) or 'withdrawn_at' in review:
                    raise ValueError('Select a current review to adopt preferences')
                review['adopted_preferences'] = {
                    'version_id': uuid4().hex, 'adopted_at': datetime.now(UTC).isoformat(),
                    'decision_id': decision_id, 'review_index': review_index,
                    'source_kind': review['kind'], 'preferences': preferences,
                }
                self._write_record(db, record)
            return review['adopted_preferences']

    def delete(self, epoch, decision_id):
        with self._authorized(epoch, write=True) as (db, _):
            history = self._history(db, _decision_id(decision_id))
            if history is None:
                raise KeyError('Unknown decision')
            if self._content(db, write=True):
                db.execute('DELETE FROM personal.records WHERE decision_id=?', (decision_id,))
            self._remove_resource_reuse(db, decision_id)
            if self._route_withdrawals_exist(db):
                db.execute("DELETE FROM main.route_withdrawals WHERE record_key=?", (_digest(decision_id),))
            if self._has_cash_reservations(db):
                db.execute('DELETE FROM main.cash_reservations WHERE identity=?', (_digest(decision_id),))
            db.execute('UPDATE main.history SET revision=0,events=0,deleted=1,content_hash=NULL WHERE identity=?',
                       (_digest(decision_id),))
        return {'decision_id': decision_id, 'deleted': True, 'external_backups': _EXTERNAL_BACKUPS}

    @staticmethod
    def _entity_head(db):
        if db.execute("SELECT 1 FROM main.sqlite_master WHERE type='table' AND name='entity_head'").fetchone():
            return db.execute("SELECT signature FROM main.entity_head WHERE id=1").fetchone()

    def export(self, epoch):
        with self._authorized(epoch) as (db, key):
            records = [self._render(record, include_source_audits=True) for record in self._all(db)]
            version = _backup_version(records)
            coverage = {**_COVERAGE, 'analysis': all(
                item['analysis'] is not None for record in records for item in record['snapshots']
            )}
            if version != _BACKUP_VERSION:
                coverage.update(plans=True, hindsight=True, preference_versions=True)
            if any('resource_state' in item for record in records for item in record['snapshots']):
                coverage.update(resource_snapshots=True, resource_predictions=True)
            if any('phase_audit' in item for record in records for item in record['snapshots']):
                coverage['phase_audit'] = True
            if any('open_quantity_sources' in item for record in records for item in record['snapshots']):
                coverage['open_quantity_sources'] = True
            if any('tardiness_history' in item for record in records for item in record['snapshots']):
                coverage['tardiness_history'] = True
            if any('route_sources' in item for record in records for item in record['snapshots']):
                coverage['route_sources'] = True
            if any('numeric_qualifications' in item for record in records for item in record['snapshots']):
                coverage['numeric_qualifications'] = True
            if any('observation_replacements' in item for record in records for item in record['snapshots']):
                coverage['observation_replacements'] = True
            if any('calendar_sources' in item for record in records for item in record['snapshots']):
                coverage['calendar_sources'] = True
            if any('route_replacements' in item for record in records for item in record['snapshots']):
                coverage['route_replacements'] = True
            if any('phase_provenance' in item for record in records for item in record['snapshots']):
                coverage['phase_provenance'] = True
            if any('funding_schedule' in item for record in records for item in record['snapshots']):
                coverage['funding_schedule'] = True
            if any(item.get('funding_schedule', {}).get('version') == SHARED_FUNDING_AUDIT_VERSION
                   for record in records for item in record['snapshots']):
                coverage['shared_funding_schedule'] = True
            if any(item.get('funding_schedule', {}).get('version') == INDEPENDENT_FUNDING_AUDIT_VERSION
                   for record in records for item in record['snapshots']):
                coverage['independent_funding_schedule'] = True
            if version == _QUERY_BACKUP_VERSION:
                coverage['decision_query_audit'] = True
            data = {
                'backup_version': version, 'epoch': _digest(epoch),
                'exported_at': datetime.now(UTC).isoformat(), 'decisions': records,
                'coverage': coverage,
                'external_backups': _EXTERNAL_BACKUPS,
            }
            if head := self._entity_head(db):
                if not self._content(db) or not db.execute(
                    "SELECT 1 FROM personal.sqlite_master WHERE type='table' AND name='entity_log'"
                ).fetchone():
                    raise ValueError("Missing authorized entity history")
                row = db.execute("SELECT payload FROM personal.entity_log WHERE id=1").fetchone()
                if not row or not hmac.compare_digest(head[0], _signature(row[0], key)):
                    raise ValueError("Entity history integrity")
                version = _ENTITY_BACKUP_VERSION
                data.update(backup_version=version, entity_log=row[0])
                coverage["entity_log"] = True
            # Sign the text rather than a JSON object whose numbers a browser
            # may reserialize differently (for example, 0.0 as 0).
            payload = canonical(data)
            return {'backup_version': version, 'payload': payload, 'signature': _signature(payload, key)}

    def _restore_records(self, db, epoch, key, backup):
        if not isinstance(backup, dict) or backup.get('backup_version') not in (
            _BACKUP_VERSION, _V05_BACKUP_VERSION, _RESOURCE_BACKUP_VERSION, _PHASE_AUDIT_BACKUP_VERSION,
            _OPEN_QUANTITY_BACKUP_VERSION, _TARDINESS_HISTORY_BACKUP_VERSION, _ROUTE_SOURCE_BACKUP_VERSION,
            _NUMERIC_QUALIFICATION_BACKUP_VERSION, _SCOPED_REPLACEMENT_BACKUP_VERSION, _OBSERVATION_REPLACEMENT_BACKUP_VERSION,
            _CALENDAR_SOURCE_BACKUP_VERSION, _ROUTE_REPLACEMENT_BACKUP_VERSION, _PHASE_PROVENANCE_BACKUP_VERSION,
            _FUNDING_SCHEDULE_BACKUP_VERSION, _SHARED_FUNDING_BACKUP_VERSION, _INDEPENDENT_FUNDING_BACKUP_VERSION,
            _QUERY_BACKUP_VERSION, _ENTITY_BACKUP_VERSION,
        ):
            raise ValueError('Unrecognized personal export format')
        version = backup['backup_version']
        payload = backup.get('payload')
        signature = backup.get('signature')
        if not isinstance(payload, str) or not isinstance(signature, str) or not re.fullmatch(r'[0-9a-f]{64}', signature):
            raise ValueError('The export is missing its signed payload')
        try:
            authenticated = hmac.compare_digest(signature, _signature(payload, key))
        except UnicodeError as exc:
            raise ValueError('The signed payload is invalid UTF-8') from exc
        if not authenticated:
            raise ValueError('The export could not be authenticated by the current consent grant')

        # Authentication limits the supported format to data emitted by export().
        # Current ledger checkpoints prevent rollback when an authentic copy is old.
        data = json.loads(payload)
        if not isinstance(data, dict) or data.get('backup_version') != version or data.get('epoch') != _digest(epoch):
            raise ValueError('The export belongs to a different format or consent grant')
        records = data.get('decisions')
        if not isinstance(records, list):
            raise ValueError('The export does not contain decision records')
        expected = db.execute('SELECT COUNT(*) FROM main.history WHERE deleted=0').fetchone()[0]
        if len(records) != expected:
            raise ValueError('The export does not cover the current personal history')
        current_history = {}
        for record in records:
            decision_id = _validate_exported_record(record)
            history = self._history(db, decision_id)
            if history is None or history[2] or decision_id in current_history:
                raise ValueError('The export contains deleted or unrecognized decisions')
            current_history[decision_id] = history
        head = self._entity_head(db)
        entity_log = data.get("entity_log")
        if head:
            if (version != _ENTITY_BACKUP_VERSION or not isinstance(entity_log, str)
                    or not hmac.compare_digest(head[0], _signature(entity_log, key))):
                raise ValueError("Backup does not cover the latest entity revision")
        elif entity_log is not None or _backup_version(records) != version:
            raise ValueError('The export version does not match its decision records')
        for record in records:
            history = current_history[record['decision_id']]
            legacy_match = self._matches_record(record, history)
            for snapshot in record['snapshots']:
                if recovered := _recover_tardiness_history(snapshot):
                    snapshot['tardiness_history'] = recovered
            # A retry of the same signed export may match the checkpoint after recovery.
            if not legacy_match:
                self._verify_record(record, history)
        return records, entity_log

    def restore(self, epoch, backup, confirm=False):
        if type(confirm) is not bool:
            raise ValueError('Restore requires an explicit confirmation')
        with self._authorized(epoch, write=confirm) as (db, key):
            try:
                records, entity_log = self._restore_records(db, epoch, key, backup)
            except ValueError as error:
                if confirm:
                    raise
                return {'mode': 'preview', 'isolated': True, 'eligible': False, 'decision_count': 0, 'reason': str(error)}
            if not confirm:
                return {'mode': 'preview', 'isolated': True, 'eligible': True, 'decision_count': len(records), 'reason': None}
            restored = 0
            if entity_log is not None:
                self._content(db, write=True, create=True)
                db.execute("CREATE TABLE IF NOT EXISTS personal.entity_log (id INTEGER PRIMARY KEY, payload TEXT)")
                db.execute("INSERT OR REPLACE INTO personal.entity_log VALUES(1,?)", (entity_log,))
            if records:
                self._content(db, write=True, create=True)
                for record in records:
                    decision_id = record['decision_id']
                    try:
                        current = self._record(db, decision_id)
                    except json.JSONDecodeError:
                        current = None
                    checkpoint = self._history(db, decision_id)
                    if self._matches_record(current, checkpoint):
                        if _record_digest(record) == checkpoint[3]:
                            continue
                        for saved, imported in zip(current['snapshots'], record['snapshots'], strict=True):
                            if 'tardiness_history' in imported and 'tardiness_history' not in saved:
                                saved['tardiness_history'] = imported['tardiness_history']
                        record = current
                    else:
                        for snapshot in record['snapshots']:
                            snapshot['analysis'] = None
                            snapshot.pop('analysis_status', None)
                    self._write_record(db, record)
                    restored += 1
            return {'mode': 'restored', 'isolated': False, 'decision_count': restored}
