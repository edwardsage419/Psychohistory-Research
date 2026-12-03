"""Align whole scalar predicates with their nominal and temporal constituents."""

import re

from .decision_clause_units import _AVERAGED_PERIOD, _compatible_unit, _unresolved_named_source
from .decision_language import _COUNT, _GUARD_OPENERS, _SCOPE_ONLY, _qualified_number, single_sentence_clauses
from .decision_relational_predicates import _DOUBT_OR_DENIAL, _INLINE_REPORT, _REPORT_OWNERSHIP
from .decision_scope_boundaries import _CONDITIONAL_ATTACHMENT, _EVENT_SUFFIX, _WINDOW_DIRECTION, measure_nominal_head
from .decision_semantics import comparison_modality
from .decision_sequence_language import _anchor, _quantity_span, complete_scalar_bridge
from .decision_structured_language import _ESTIMATE, _HYPOTHESIS, _POSSESSIVE, _REF, _UNKNOWN


_EQUALITY = re.compile(
    r"(?:(?P<estimate>大约|大約|约|約)(?:为|為|是)?|"
    r"(?P<exact>恰好(?:为|為|是)?|恰(?:为|為|是)|正好(?:为|為|是)?|实测(?:为|是)?|實測(?:為|是)?)|"
    r"(?P<assignment>(?:设定|設定|核定|定|订|訂)(?:为|為)))\s*$"
)
_EFFECTIVE_PERIOD = re.compile(
    rf"(?:从|從|自)\s*(?:(?P<month>{_COUNT})月(?:份)?|(?:本|下|上)(?:月|周|年)|"
    rf"{_COUNT}(?:天|日|周|个月)(?:之)?[后後]|今[天日]|明[天日]|后天|後天)\s*(?:开始|開始|起)"
)
_NOMINAL = re.compile(r"[\w· -]{2,54}")
_COMPETING = re.compile(r"或|还是|及|和|与|與|二者|各自|分别|其中|且")
_QUALIFIED_TOTAL = re.compile(r"不(?:计|含|包括|包含)|除外|另计|另算|(?:参考|参照|沿用)(?=上|前|去|历|既|原|当|本)")


def _exact_nominal(text, first, end, unit, existing, temporal):
    name = text[first:end].rstrip()
    if (not _NOMINAL.fullmatch(name) or comparison_modality(name) is not None
            or any(mark.search(name) for mark in (
                _COMPETING, _ESTIMATE, _HYPOTHESIS, _UNKNOWN, _DOUBT_OR_DENIAL, _INLINE_REPORT,
                _REPORT_OWNERSHIP, _SCOPE_ONLY, _CONDITIONAL_ATTACHMENT, _AVERAGED_PERIOD, _QUALIFIED_TOTAL,
            )) or not measure_nominal_head(name) or not _compatible_unit(name, unit, terminal=True)):
        return None
    end = first + len(name)
    parts = {}
    if pair := _POSSESSIVE.fullmatch(name):
        role = "reference" if _REF.fullmatch(pair["subject"]) else "subject"
        parts[role] = _anchor(text, first + pair.start("subject"), first + pair.end("subject"))
        first += pair.start("metric")
    elif "的" in name:
        return None
    for role in ("subject", "reference", "owner"):
        previous, recovered = existing.get(role), parts.get(role)
        if previous is not None and previous != recovered:
            if not (role == "subject" and temporal and recovered and previous["end"] == recovered["end"]
                    and temporal["start"] <= previous["start"] < temporal["end"] == recovered["start"]):
                return None
    old_metric = existing.get("metric")
    if old_metric and (old_metric["end"] <= first or old_metric["start"] >= end):
        return None
    return {**parts, "metric": _anchor(text, first, end)}


def _scope_parts(text, clauses):
    clause, start = clauses[0]
    separate = len(clauses) == 2
    period = _EFFECTIVE_PERIOD.fullmatch(clause) if separate else _EFFECTIVE_PERIOD.match(clause)
    if period is None:
        return None if separate else (start, None)
    if period["month"] is not None:
        month = _qualified_number(period["month"])
        if month is None or not month.isdecimal() or not 1 <= int(month) <= 12:
            return None
    if _EVENT_SUFFIX.match(clause, period.end()) or any(clause.startswith(suffix, period.end())
                                                      for suffix in _WINDOW_DIRECTION | {"以来"}):
        return None
    first = start + period.end()
    return (clauses[-1][1] if separate else first), _anchor(text, start, first)


def _reconcile_predicate(text, row, frame, clauses, first, temporal):
    if (frame is None or frame.quantity["kind"] != "scalar" or frame.cue not in {None, "measurement"}
            or frame.scope not in {"direct", "estimated"} or row["kind"] not in {"none", "measurement"}
            or row["reading"] not in {"direct", "estimated"}):
        return row
    quantity = frame.parts["quantity"]
    end = clauses[-1][1] + len(clauses[-1][0])
    if not first < quantity["start"] < quantity["end"] <= end:
        return row
    predicate = _EQUALITY.search(text, first, quantity["start"])
    if predicate is None:
        return row
    operator = _anchor(text, predicate.start(), predicate.start() + len(predicate[0].rstrip()))
    if not complete_scalar_bridge(text, first, end, operator, quantity):
        return row
    approx = predicate.lastgroup == "estimate"
    if not approx and (row["kind"], row["reading"], frame.scope) != ("measurement", "direct", "direct"):
        return row
    existing = row["parts"]
    if existing.keys() & {"speaker", "guard", "negation", "revision_target"}:
        return row
    marker = existing.get("revision_marker")
    if marker is not None and not (predicate.lastgroup == "assignment"
                                   and operator["start"] <= marker["start"] < marker["end"] <= operator["end"]):
        return row
    nominal = _exact_nominal(text, first, operator["start"], frame.quantity["unit"], existing, temporal)
    if nominal is None:
        return row
    parts = {**existing, **nominal, "operator": operator}
    parts.pop("revision_marker", None)
    scopes = {anchor["kind"]: anchor for anchor in row["scopes"]}
    if scopes.keys() - {"time", "uncertainty"} or ("uncertainty" in scopes and not approx):
        return row
    if temporal:
        time_scope = {"kind": "time", **temporal}
        if (prior_time := scopes.get("time")) and not (
                prior_time["start"] == temporal["start"] and prior_time["end"] <= temporal["end"]):
            return row
        scopes["time"] = time_scope
        parts["time"] = temporal
    elif "time" in scopes or "time" in parts:
        return row
    start = clauses[0][1]
    if end - start > 400:
        return row
    if approx:
        scopes["uncertainty"] = {"kind": "uncertainty", **_anchor(text, *predicate.span("estimate"))}
    return {**row, **_anchor(text, start, end), "parts": parts,
            "kind": "none" if approx else row["kind"], "reading": "estimated" if approx else row["reading"],
            "scopes": sorted(scopes.values(), key=lambda anchor: anchor["start"])}


def compose_equality_constituents(text, rows, frames):
    if not rows or any(char in text for char in "？?"):
        return rows
    clauses = single_sentence_clauses(text)
    if len(clauses) not in {1, 2} or any(_unresolved_named_source(clause) or _GUARD_OPENERS.match(clause)
                                         for clause, _ in clauses):
        return rows
    scope = _scope_parts(text, clauses)
    if scope is None:
        return rows
    first, temporal = scope
    return [_reconcile_predicate(text, row, frames.get(_quantity_span(row)), clauses, first, temporal) for row in rows]
