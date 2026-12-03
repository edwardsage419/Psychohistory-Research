"""Opt-in quantity proposals that reconcile two frozen local language models."""

from dataclasses import dataclass
import json
from pathlib import Path
import re

from .decision_civil_times import civil_time_candidates
from .decision_clause_topics import attach_clause_topics
from .decision_clause_units import attach_clause_units
from .decision_comparison_composition import compose_comparisons
from .decision_documentary_sources import compose_documentary_sources
from .decision_equality_predicates import compose_equality_constituents
from .decision_estimate_roles import reconcile_estimate_roles
from .decision_language import _report_source_for_span, _reported_complements
from .decision_nominal_boundaries import reconcile_nominal_boundaries
from .decision_parser_registry import ParserSpec
from .decision_preference_constituents import compose_preference_constituents
from .decision_quantity_roles import complete_quantity_roles, qualify_exact_quantity_frames
from .decision_relational_predicates import compose_relational_predicates
from .decision_revision_discourse import compose_revision_discourse
from .decision_scope_boundaries import compose_scope_boundaries, reconcile_guard_speakers
from .decision_sequence_language import MAX_INPUT_BYTES, SequenceModel, _NUMERALS, _quantity_span, load_sequence
from .decision_sequence_roles import complete_nominal_parts, load_role_weights, rank_role_parts, reconcile_role_boundaries
from .decision_structured_language import (
    MAX_MODEL_BYTES, StructuredModel, _ESTIMATE, _load_structured, _verified_model_bytes, hypotheses,
)


SCHEMA = "decision-sequence-fusion-zh-v1"
SCOPE_SCHEMA = "decision-sequence-fusion-zh-v2"
ROLE_SCHEMA = "decision-sequence-fusion-zh-v3"
REPORT_SCOPE_SCHEMA = "decision-sequence-fusion-zh-v4"
UNIT_TAIL_SCHEMA = "decision-sequence-fusion-zh-v5"
DIMENSION_SCHEMA = "decision-sequence-fusion-zh-v6"
TEMPORAL_SCHEMA = "decision-sequence-fusion-zh-v7"
COMPARISON_SCHEMA = "decision-sequence-fusion-zh-v8"
QUANTITY_FRAME_SCHEMA = "decision-sequence-fusion-zh-v9"
CIVIL_TIME_SCHEMA = "decision-sequence-fusion-zh-v10"
PREDICATE_SCHEMA = "decision-sequence-fusion-zh-v11"
JOINT_ROLE_SCHEMA = "decision-sequence-fusion-zh-v12"
CLAUSE_TOPIC_SCHEMA = "decision-sequence-fusion-zh-v13"
DECLARED_UNIT_SCHEMA = "decision-sequence-fusion-zh-v14"
ESTIMATE_ROLE_SCHEMA = "decision-sequence-fusion-zh-v15"
CLOSED_UNIT_SCHEMA = "decision-sequence-fusion-zh-v16"
GUARD_SOURCE_SCHEMA = "decision-sequence-fusion-zh-v17"
REVISION_DISCOURSE_SCHEMA = "decision-sequence-fusion-zh-v18"
EQUALITY_CONSTITUENT_SCHEMA = "decision-sequence-fusion-zh-v19"
PREFERENCE_CONSTITUENT_SCHEMA = "decision-sequence-fusion-zh-v20"
DOCUMENTARY_SOURCE_SCHEMA = "decision-sequence-fusion-zh-v21"
COMPETING_NOMINAL_SCHEMA = "decision-sequence-fusion-zh-v22"
SCHEMAS = (SCHEMA, SCOPE_SCHEMA, ROLE_SCHEMA, REPORT_SCOPE_SCHEMA, UNIT_TAIL_SCHEMA, DIMENSION_SCHEMA,
           TEMPORAL_SCHEMA, COMPARISON_SCHEMA, QUANTITY_FRAME_SCHEMA, CIVIL_TIME_SCHEMA, PREDICATE_SCHEMA,
           JOINT_ROLE_SCHEMA, CLAUSE_TOPIC_SCHEMA, DECLARED_UNIT_SCHEMA, ESTIMATE_ROLE_SCHEMA, CLOSED_UNIT_SCHEMA,
           GUARD_SOURCE_SCHEMA, REVISION_DISCOURSE_SCHEMA, EQUALITY_CONSTITUENT_SCHEMA, PREFERENCE_CONSTITUENT_SCHEMA,
           DOCUMENTARY_SOURCE_SCHEMA, COMPETING_NOMINAL_SCHEMA)


def _separate_from_fields(anchor, parts):
    return all(anchor["end"] <= part["start"] or part["end"] <= anchor["start"]
               for role, part in parts.items() if role in {"subject", "metric", "quantity", "operator"})


def align_scopes(text, reading, *, time=True, uncertainty=True):
    """Reconcile supported roles without changing the relation or speech act."""
    parts = dict(reading["parts"])
    scopes = {node["kind"]: node for node in reading["scopes"]}
    if time and (point := parts.get("time")) and (prior := scopes.get("time")):
        if (point["start"] <= prior["start"] and prior["end"] <= point["end"]
                and _separate_from_fields(point, parts)):
            scopes["time"] = {"kind": "time", **point}
    if uncertainty and reading["reading"] == "estimated" and "uncertainty" not in scopes:
        markers = list(_ESTIMATE.finditer(text, reading["start"], parts["quantity"]["start"]))
        if len(markers) == 1:
            [mark] = markers
            cue = {"source": mark[0], "start": mark.start(), "end": mark.end()}
            revised_parts = parts
            if (metric := parts.get("metric")) and metric["start"] < cue["start"] and metric["end"] == cue["end"]:
                retained = text[metric["start"]:cue["start"]].rstrip()
                if retained:
                    revised_parts = {**parts, "metric": {
                        **metric, "source": retained, "end": metric["start"] + len(retained),
                    }}
            if _separate_from_fields(cue, revised_parts):
                parts = revised_parts
                scopes["uncertainty"] = {"kind": "uncertainty", **cue}
    return {**reading, "parts": parts, "scopes": sorted(scopes.values(), key=lambda node: node["start"])}


def _attach_speaker(reading, reports):
    start, end = _quantity_span(reading)
    source = _report_source_for_span(reports, start, end)
    if source is None:
        return reading
    actor, actor_start, _ = source
    speaker = {"source": actor, "start": actor_start, "end": actor_start + len(actor)}
    scopes = [node for node in reading["scopes"] if node["kind"] != "speaker"]
    scopes.append({"kind": "speaker", **speaker})
    status = reading["reading"]
    if status in {"direct", "conditional"}:
        status = "reported"
    return {**reading, "kind": "none", "reading": status, "parts": {**reading["parts"], "speaker": speaker},
            "scopes": sorted(scopes, key=lambda node: node["start"])}


@dataclass(frozen=True)
class SequenceFusionModel:
    sequence: SequenceModel
    structured: StructuredModel
    digest: str
    aligned_scopes: bool = False
    role_weights: dict | None = None
    reported_complements: bool = False
    qualify_unit_tails: bool = False
    extended_dimensions: bool = False
    compose_temporal_scopes: bool = False
    compose_ordered_limits: bool = False
    complete_quantity_frames: bool = False
    describe_civil_times: bool = False
    compose_predicate_roles: bool = False
    joint_role_boundaries: bool = False
    clause_topics: bool = False
    declared_units: bool = False
    estimate_role_boundaries: bool = False
    closed_unit_sources: bool = False
    guard_source_boundaries: bool = False
    revision_discourse: bool = False
    equality_constituents: bool = False
    preference_constituents: bool = False
    documentary_sources: bool = False
    competing_nominals: bool = False

    @property
    def version(self):
        if self.competing_nominals:
            return "0.15.22"
        if self.documentary_sources:
            return "0.15.21"
        if self.preference_constituents:
            return "0.15.20"
        if self.equality_constituents:
            return "0.15.19"
        if self.revision_discourse:
            return "0.15.18"
        if self.guard_source_boundaries:
            return "0.15.17"
        if self.closed_unit_sources:
            return "0.15.16"
        if self.estimate_role_boundaries:
            return "0.15.15"
        if self.declared_units:
            return "0.15.14"
        if self.clause_topics:
            return "0.15.13"
        if self.joint_role_boundaries:
            return "0.15.12"
        if self.compose_predicate_roles:
            return "0.15.11"
        if self.describe_civil_times:
            return "0.15.10"
        if self.complete_quantity_frames:
            return "0.15.9"
        if self.compose_ordered_limits:
            return "0.15.8"
        if self.compose_temporal_scopes:
            return "0.15.7"
        if self.extended_dimensions:
            return "0.15.6"
        if self.qualify_unit_tails:
            return "0.15.5"
        if self.reported_complements:
            return "0.15.4"
        if self.role_weights is not None:
            return "0.15.3"
        return "0.15.2" if self.aligned_scopes else "0.15.1"

    def parse(self, raw):
        if len(raw.text.encode()) > MAX_INPUT_BYTES:
            return []
        dimensions = {"qualify_unit_tails": self.qualify_unit_tails, "extended_dimensions": self.extended_dimensions,
                      "complete_quantity_frames": self.complete_quantity_frames}
        readings = self.sequence.hybrid_readings(raw.text, **dimensions)
        clocks = civil_time_candidates(raw.text) if self.describe_civil_times else []
        if not readings and not clocks:
            return []
        frames = {(frame.parts["quantity"]["start"], frame.parts["quantity"]["end"]): frame
                  for frame in hypotheses(raw.text, **dimensions)}
        reports = _reported_complements(raw.text) if self.reported_complements else {}
        output = []
        for reading in readings:
            frame = frames.get(_quantity_span(reading))
            if frame is None:
                source = reading["parts"]["quantity"]["source"]
                if not any(char.isdecimal() or char in _NUMERALS for char in source):
                    continue
            elif reading["kind"] == "none" and reading["reading"] == "direct":
                ranked, status = self.structured.rank(frame)
                if status == "direct" and ranked[0] == "measurement":
                    reading = {**reading, "kind": "measurement"}
            if self.aligned_scopes:
                reading = align_scopes(raw.text, reading)
            if frame and self.role_weights is not None:
                reading = rank_role_parts(raw.text, reading, frame.parts, self.role_weights)
            if self.extended_dimensions and frame:
                unit = frame.quantity["unit"]
                if unit == "liter" or unit in {"meter", "gram"} and "半" in frame.quantity["anchor"]["source"]:
                    reading = complete_nominal_parts(raw.text, reading, frame.parts)
            if reports:
                reading = _attach_speaker(reading, reports)
            if self.complete_quantity_frames:
                reading = complete_quantity_roles(raw.text, reading)
            output.append(reading)
        if self.compose_temporal_scopes:
            output = compose_scope_boundaries(raw.text, output)
        if self.complete_quantity_frames:
            output = qualify_exact_quantity_frames(raw.text, output)
        if self.compose_ordered_limits:
            output = compose_comparisons(raw.text, output)
        for clock in clocks:
            lo, hi = _quantity_span(clock)
            spans = [_quantity_span(item) for item in output]
            if any(first < hi and lo < end and not lo <= first < end <= hi for first, end in spans):
                continue
            output = [item for item, (first, end) in zip(output, spans, strict=True) if not lo <= first < end <= hi]
            output.append(_attach_speaker(clock, reports) if reports else clock)
        if clocks:
            output = sorted(output, key=_quantity_span) if len(output) <= 96 else []
        if self.compose_predicate_roles:
            output = compose_relational_predicates(raw.text, output)
        if self.joint_role_boundaries:
            output = reconcile_role_boundaries(raw.text, output, frames, self.sequence)
        if self.clause_topics:
            output = attach_clause_topics(raw.text, output)
        if self.estimate_role_boundaries:
            output = reconcile_estimate_roles(raw.text, output, self.sequence)
        if self.guard_source_boundaries:
            output = reconcile_guard_speakers(raw.text, output, frames)
        if self.revision_discourse:
            output = compose_revision_discourse(raw.text, output, frames)
        if self.equality_constituents:
            output = compose_equality_constituents(raw.text, output, frames)
        if self.preference_constituents:
            output = compose_preference_constituents(raw.text, output, frames)
        if self.documentary_sources:
            output = compose_documentary_sources(raw.text, output, frames)
        if self.competing_nominals:
            output = reconcile_nominal_boundaries(raw.text, output, frames)
        return attach_clause_units(raw.text, output, closed_scalar=self.closed_unit_sources) if self.declared_units else output


def _weight_bytes(directory, reference):
    if (not isinstance(reference, dict) or set(reference) != {"file", "sha256"}
            or not isinstance(reference["file"], str) or not isinstance(reference["sha256"], str)
            or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,119}\.json", reference["file"])
            or not re.fullmatch(r"[a-f0-9]{64}", reference["sha256"])):
        raise ValueError("Fusion components must identify sibling model files with SHA-256")
    path = (directory / reference["file"]).resolve()
    if path.parent != directory or not path.is_file():
        raise ValueError("A fusion component must be a local sibling model file")
    return _verified_model_bytes(path, reference["sha256"])


def load_fusion(path, payload, digest):
    schema = payload["schema"]
    level = SCHEMAS.index(schema)
    ranked_roles = level >= SCHEMAS.index(ROLE_SCHEMA)
    fields = {"schema", "sequence", "structured"}
    if ranked_roles:
        fields.add("role_ranker")
    if set(payload) != fields:
        raise ValueError("Invalid sequence fusion manifest")
    directory = Path(path).absolute().parent.resolve()
    sequence_data, sequence_digest = _weight_bytes(directory, payload["sequence"])
    structured_data, structured_digest = _weight_bytes(directory, payload["structured"])
    ranker_data = _weight_bytes(directory, payload["role_ranker"])[0] if ranked_roles else b""
    if len(sequence_data) + len(structured_data) + len(ranker_data) > MAX_MODEL_BYTES:
        raise ValueError("Fusion model exceeds the combined size limit")
    return SequenceFusionModel(load_sequence(sequence_data, sequence_digest),
                               _load_structured(json.loads(structured_data), structured_digest), digest,
                               aligned_scopes=schema != SCHEMA,
                               role_weights=load_role_weights(ranker_data) if ranked_roles else None,
                               reported_complements=level >= SCHEMAS.index(REPORT_SCOPE_SCHEMA),
                               qualify_unit_tails=level >= SCHEMAS.index(UNIT_TAIL_SCHEMA),
                               extended_dimensions=level >= SCHEMAS.index(DIMENSION_SCHEMA),
                               compose_temporal_scopes=level >= SCHEMAS.index(TEMPORAL_SCHEMA),
                               compose_ordered_limits=level >= SCHEMAS.index(COMPARISON_SCHEMA),
                               complete_quantity_frames=level >= SCHEMAS.index(QUANTITY_FRAME_SCHEMA),
                               describe_civil_times=level >= SCHEMAS.index(CIVIL_TIME_SCHEMA),
                               compose_predicate_roles=level >= SCHEMAS.index(PREDICATE_SCHEMA),
                               joint_role_boundaries=level >= SCHEMAS.index(JOINT_ROLE_SCHEMA),
                               clause_topics=level >= SCHEMAS.index(CLAUSE_TOPIC_SCHEMA),
                               declared_units=level >= SCHEMAS.index(DECLARED_UNIT_SCHEMA),
                               estimate_role_boundaries=level >= SCHEMAS.index(ESTIMATE_ROLE_SCHEMA),
                               closed_unit_sources=level >= SCHEMAS.index(CLOSED_UNIT_SCHEMA),
                               guard_source_boundaries=level >= SCHEMAS.index(GUARD_SOURCE_SCHEMA),
                               revision_discourse=level >= SCHEMAS.index(REVISION_DISCOURSE_SCHEMA),
                               equality_constituents=level >= SCHEMAS.index(EQUALITY_CONSTITUENT_SCHEMA),
                               preference_constituents=level >= SCHEMAS.index(PREFERENCE_CONSTITUENT_SCHEMA),
                               documentary_sources=level >= SCHEMAS.index(DOCUMENTARY_SOURCE_SCHEMA),
                               competing_nominals=schema == COMPETING_NOMINAL_SCHEMA)


def register_fusion(registry, model):
    capabilities = ("raw_character_roles", "composed_scopes", "open_frame_proposals", "aligned_measurement_relations")
    if model.role_weights is not None:
        capabilities += ("ranked_role_spans",)
    if model.reported_complements:
        capabilities += ("reported_complement_scopes",)
    if model.qualify_unit_tails:
        capabilities += ("complete_quantity_anchors",)
    if model.extended_dimensions:
        capabilities += ("explicit_subunits_and_nominal_boundaries",)
    if model.compose_temporal_scopes:
        capabilities += ("temporal_and_modal_boundaries",)
    if model.compose_ordered_limits:
        capabilities += ("ordered_comparison_composition",)
    if model.complete_quantity_frames:
        capabilities += ("exact_duration_and_postfix_quantities",)
    if model.describe_civil_times:
        capabilities += ("civil_event_time_frames",)
    if model.compose_predicate_roles:
        capabilities += ("desirability_and_postposed_revision_roles",)
    if model.joint_role_boundaries:
        capabilities += ("joint_material_role_boundaries",)
    if model.clause_topics:
        capabilities += ("adjacent_explicit_topics",)
    if model.declared_units:
        capabilities += ("declared_unit_and_period_sources",)
    if model.estimate_role_boundaries:
        capabilities += ("joint_estimation_constituents",)
    if model.closed_unit_sources:
        capabilities += ("closed_unit_sources",)
    if model.guard_source_boundaries:
        capabilities += ("distinct_guard_and_speaker_sources",)
    if model.revision_discourse:
        capabilities += ("anchored_quantity_replacement_intent",)
    if model.equality_constituents:
        capabilities += ("anchored_exact_and_approximate_predicates",)
    if model.preference_constituents:
        capabilities += ("anchored_positive_preference_constituents",)
    if model.documentary_sources:
        capabilities += ("documentary_scalar_sources",)
    if model.competing_nominals:
        capabilities += ("competing_nominal_time_and_hypothesis_roles",)
    spec = ParserSpec("sequence_fusion_zh", model.version, "sha256:" + model.digest, capabilities, MAX_INPUT_BYTES)
    registry.register(spec, model.parse)
    registry.enable(spec.key)
