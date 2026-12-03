"""Compose a cited record, a distinct object, and a closed scalar assertion."""

import re

from .decision_clause_units import _unresolved_named_source
from .decision_equality_predicates import _EQUALITY, _exact_nominal
from .decision_language import _GUARD_OPENERS, single_sentence_clauses
from .decision_semantics import COMPARATORS, comparison, documentary_header
from .decision_sequence_language import _anchor, _quantity_span, complete_scalar_bridge


_COPULA = re.compile(r"(?:确[实實]?|实际|實際)?[为為是]\s*$")
_NONOBSERVATIONAL_CONTENT = re.compile(
    r"(?:未|没有|不)(?:认可|认同|接受|承认|确认|核实|采纳)|虚构|虛構|虚拟|虛擬|"
    r"(?:仅|只)(?:供|用于|作)(?:比较|参考|演示|试算|举例)"
)
_CITED_DIRECT = {"none", "measurement", "upper_inclusive", "upper_strict", "lower_inclusive", "lower_strict"}


def _compose_statement(text, row, frame, source, content, first, header_start):
    end = first + len(content)
    if (frame is None or frame.quantity["kind"] != "scalar" or frame.scope not in {"direct", "estimated"}
            or row["kind"] not in _CITED_DIRECT or row["reading"] not in {"direct", "conditional", "estimated", "reported"}
            or end - header_start > 400):
        return None
    quantity = frame.parts["quantity"]
    if not first < quantity["start"] < quantity["end"] <= end:
        return None
    scope = row["scopes"]
    if any(part["kind"] != "uncertainty" and (part["kind"] not in {"speaker", "guard"} or part["end"] > first)
           for part in scope):
        return None
    if any(part["end"] > first for role, part in row["parts"].items() if role in {"speaker", "guard"}):
        return None

    prefix = text[first:quantity["start"]]
    compare = comparison(prefix)
    exact = _EQUALITY.search(text, first, quantity["start"])
    approximate = exact is not None and exact.lastgroup == "estimate"
    if compare in {"<", "<=", ">", ">="} and not approximate:
        match = COMPARATORS.search(text, first, quantity["start"])
        kind, reading = "none", "reported"
    elif compare is None and (exact is None or exact.lastgroup in {"exact", "estimate"}):
        match = exact or _COPULA.search(text, first, quantity["start"])
        kind, reading = ("none", "estimated") if approximate else ("measurement", "direct")
    else:
        return None
    if match is None or (not approximate and (frame.scope == "estimated" or any(
        part["kind"] == "uncertainty" and part["end"] > first for part in scope
    ))):
        return None
    operator = _anchor(text, match.start(), match.start() + len(match[0].rstrip()))
    if not complete_scalar_bridge(text, first, end, operator, quantity):
        return None
    nominal = _exact_nominal(text, first, operator["start"], frame.quantity["unit"], frame.parts, None,
                             require_nominal_head=False)
    if nominal is None:
        return None
    scopes = [{"kind": "uncertainty", **_anchor(text, *match.span("estimate"))}] if approximate else []
    return {**_anchor(text, header_start, end), "kind": kind, "reading": reading,
            "parts": {**nominal, "source_document": source, "operator": operator, "quantity": quantity},
            "scopes": scopes}


def compose_documentary_sources(text, rows, frames):
    if len(rows) != 1 or any(char in text for char in "？?"):
        return rows
    clauses = single_sentence_clauses(text, documentary=True)
    if len(clauses) != 2:
        return rows
    (header, header_start), (content, first) = clauses
    span = documentary_header(header, observational=True)
    if (span is None or _GUARD_OPENERS.match(content) or _unresolved_named_source(content)
            or _NONOBSERVATIONAL_CONTENT.search(content)):
        return rows
    source = _anchor(text, header_start + span[0], header_start + span[1])
    [row] = rows
    description = _compose_statement(text, row, frames.get(_quantity_span(row)), source, content, first, header_start)
    return [description] if description else rows
