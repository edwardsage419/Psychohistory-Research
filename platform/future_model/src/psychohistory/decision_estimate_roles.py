"""Separate explicit estimation predicates from nominal quantity-frame roles."""

import re

from .decision_cognition import leading_source_qualifier, other_attribution
from .decision_comparison_composition import _ATTRIBUTIVE_PREDICATE
from .decision_language import _unquoted_boundaries, single_sentence_clauses
from .decision_sequence_language import _anchor, _quantity_span, tagged_spans
from .decision_sequence_roles import overlaps
from .decision_structured_language import _CONDITION, _ESTIMATE, _OPERATOR


_DEGREE = {"大约", "大約", "大概", "或许"}
_ASPECT = {"着", "著"}
_NOMINAL = re.compile(r"[\w· -]{2,24}")
_METRIC_HEAD = re.compile(r"(?:量|值|重|率|数|度|额|费|价|长|时|间隔|费用|成本|支出|消耗|工期|速度)$")
_SOURCE_CONNECTOR = re.compile(r"(?<![数數凭憑证證依])据|根據|按照|依照|听说|聽說|转述|轉述")


def _qualify_partition(frame, metric, cue, operator):
    parts = frame["parts"]
    current = next((scope for scope in frame["scopes"] if scope["kind"] == "uncertainty"), None)
    if ("的" in metric["source"] or not _NOMINAL.fullmatch(metric["source"])
            or current is not None and (current["start"] != cue["start"] or current["end"] > cue["end"])
            or any(overlaps(cue, value) for key, value in parts.items() if key not in {"metric", "operator"})
            or any(overlaps(cue, node) for node in frame["scopes"] if node["kind"] != "uncertainty")):
        return frame
    scopes = [scope for scope in frame["scopes"] if scope["kind"] != "uncertainty"] + [{"kind": "uncertainty", **cue}]
    return {**frame, "parts": {**parts, "metric": metric, "operator": operator},
            "scopes": sorted(scopes, key=lambda node: node["start"])}


def _estimate_partition(text, unquoted, clause, clause_start, frame, sequence):
    parts = frame["parts"]
    metric = parts.get("metric")
    if (frame["kind"] != "none" or frame["reading"] != "estimated" or not metric
            or {"speaker", "guard", "reference", "negation", "revision_marker"} & parts.keys()):
        return frame
    quantity = parts["quantity"]
    lo, hi = quantity["start"], quantity["end"]
    clause_end = clause_start + len(clause)
    if not clause_start <= lo < hi <= clause_end or text[hi:clause_end].strip() or unquoted[lo:hi] != text[lo:hi]:
        return frame
    prefix = unquoted[clause_start:lo]
    if (leading_source_qualifier(prefix.strip()) or other_attribution(prefix) or _ATTRIBUTIVE_PREDICATE.search(prefix)
            or _SOURCE_CONNECTOR.search(prefix) or _CONDITION.match(prefix.strip())):
        return frame
    first, end = metric["start"], metric["end"]
    marks = list(_ESTIMATE.finditer(unquoted, clause_start, lo))
    if len(marks) != 1:
        return frame
    [mark] = marks
    operator = parts.get("operator")
    if (operator and operator["start"] == end and first < mark.start() < mark.end() < end
            and _METRIC_HEAD.search(text[first:mark.start()])
            and text[mark.end():end] in _ASPECT and unquoted[mark.end():end] == text[mark.end():end]):
        return _qualify_partition(frame, _anchor(text, first, mark.start()), _anchor(text, mark.start(), end), operator)

    if mark[0] not in _DEGREE or mark.start() != first or first != frame["start"] or "subject" in parts:
        return frame
    origin = mark.end()
    if operator and operator["start"] == end:
        typed = _OPERATOR.fullmatch(operator["source"])
        if typed and typed.lastgroup in {"floor", "ceiling", "high", "low"}:
            return _qualify_partition(frame, _anchor(text, origin, end), _anchor(text, first, origin), operator)
        return frame

    # Resolve a fused metric/operator only if an intact path covers the whole suffix.
    for _, path in sequence.tag_variants(text, [_quantity_span(frame)]):
        tags = list(tagged_spans(path))
        for left, right in zip(tags, tags[1:]):
            role, lo, hi = left
            next_role, pos, stop = right
            term = text[pos:stop]
            if (role == "metric" and next_role == "operator" and origin == lo < hi == pos < stop == end == quantity["start"]
                    and unquoted[pos:stop] == term and (_OPERATOR.fullmatch(term) or term == "只要")):
                return _qualify_partition(frame, _anchor(text, lo, hi), _anchor(text, first, origin), _anchor(text, pos, stop))
    return frame


def reconcile_estimate_roles(text, frames, sequence):
    """Project separable scope and nominal spans without changing factual status."""
    if len(frames) != 1 or not _ESTIMATE.search(text):
        return frames
    clauses = single_sentence_clauses(text)
    if len(clauses) != 1:
        return frames
    [frame] = frames
    [(clause, start)] = clauses
    return [_estimate_partition(text, _unquoted_boundaries(text), clause, start, frame, sequence)]
