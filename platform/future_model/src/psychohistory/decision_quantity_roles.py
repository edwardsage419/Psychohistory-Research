"""Attach complete source roles around a qualified quantity expression."""

import re

from .decision_cognition import _CONCEPT_WORD
from .decision_comparison_composition import _ATTRIBUTIVE_PREDICATE
from .decision_language import _SUFFIX_GUARD, _unquoted_boundaries
from .decision_quantities import POSTFIX_QUANTITY_BOUND
from .decision_sequence_language import _anchor


_BEFORE_QUANTITY = re.compile(r"(?<![可难難所得予足不非未])(?:以|按)\s*$")
_INCLUSIVE_PREDICATE = re.compile(
    r"(?:(?P<lower>至少|最少|最低)|(?P<upper>最多|至多|顶多))\s*"
    r"(?:得|要|必须|需要)?\s*(?:有|达到|為|为)\s*$"
)
_PRESENTATION = re.compile(r"台词|举(?:个|一个|几条)?例(?:子)?|(?:只是|是|纯属)(?:个|一个)?例子|仅供(?:举例|参考)|"
                           r"未核实|没有核实|没核实|尚未确认|未确认|不能确认")
_UNATTACHED_CONTEXT = re.compile(r"的时候|期间|情况下|情形下")
_SUFFIX_WINDOW = re.compile(r"(?:仅限|只限).{1,80}(?:时|期间)")
_INDEPENDENT_ADDITION = re.compile(r"^(?:另外|此外|另有)")
_HARD = {"upper_inclusive", "upper_strict", "lower_inclusive", "lower_strict"}


def _replace_operator(text, parts, first, end):
    parts = {**parts, "operator": _anchor(text, first, end)}
    metric = parts.get("metric")
    if metric and metric["end"] > first and metric["start"] < end:
        metric_end = len(text[:first].rstrip())
        if metric["start"] < metric_end:
            parts["metric"] = _anchor(text, metric["start"], metric_end)
        else:
            parts.pop("metric")
    return parts


def complete_quantity_roles(text, candidate):
    if candidate["reading"] not in {"direct", "conditional"} or "negation" in candidate["parts"]:
        return candidate
    parts = candidate["parts"]
    operator, quantity = parts.get("operator"), parts["quantity"]
    if operator is None:
        return candidate
    if operator["start"] >= quantity["end"]:
        suffix = POSTFIX_QUANTITY_BOUND.fullmatch(text, quantity["end"], candidate["end"])
        prefix = _BEFORE_QUANTITY.search(text, candidate["start"], quantity["start"])
        if suffix and prefix and candidate["kind"] == f"{suffix.lastgroup}_inclusive":
            boundary = prefix.start()
            parts = _replace_operator(text, parts, boundary, boundary + 1)
            first = suffix.start() + len(suffix[0]) - len(suffix[0].lstrip())
            parts["postfix_operator"] = _anchor(text, first, suffix.start() + len(suffix[0].rstrip()))
            return {**candidate, "parts": parts}
    elif predicate := _INCLUSIVE_PREDICATE.search(text, candidate["start"], quantity["start"]):
        if (candidate["kind"] == f"{predicate.lastgroup}_inclusive"
                and predicate.start() <= operator["start"] < operator["end"] <= predicate.end()):
            end = predicate.start() + len(predicate[0].rstrip())
            return {**candidate, "parts": _replace_operator(text, parts, predicate.start(), end)}
    return candidate


def _independent_next(text, candidate, following):
    if following is None or following["reading"] != "direct" or following["kind"] == "none":
        return False
    between = text[candidate["end"]:following["start"]].strip(" \t，,")
    parts = following["parts"]
    metric = (parts.get("metric") or {}).get("source", "")
    current = (candidate["parts"].get("metric") or {}).get("source", "")
    if not metric or metric == current or "operator" not in parts:
        return False
    return bool(_INDEPENDENT_ADDITION.match(between or following["source"]) or (
        not between and _CONCEPT_WORD.fullmatch(metric) and not _CONCEPT_WORD.search(current)
    ))


def qualify_exact_quantity_frames(text, candidates):
    """Keep genuinely new quantity coverage descriptive when assertion scope is uncertain."""
    unquoted = _unquoted_boundaries(text)
    output = []
    for index, candidate in enumerate(candidates):
        quantity = candidate["parts"]["quantity"]
        covered = "exact_quantity" in candidate or (
            quantity["source"].endswith("半") and POSTFIX_QUANTITY_BOUND.fullmatch(text, quantity["end"], candidate["end"])
        )
        if not covered or candidate["reading"] not in {"direct", "conditional"}:
            output.append(candidate)
            continue
        earlier = unquoted[:quantity["start"]]
        later = unquoted[candidate["end"]:]
        has_guard = any(item["kind"] == "guard" for item in candidate["scopes"])
        uncertain_context = (unquoted[quantity["start"]:quantity["end"]] != quantity["source"]
                             or _ATTRIBUTIVE_PREDICATE.search(earlier) or _PRESENTATION.search(earlier)
                             or _PRESENTATION.search(unquoted, quantity["end"])
                             or not has_guard and _UNATTACHED_CONTEXT.search(earlier))
        content = later.strip(" \t\r\n，,。.!！")
        suffix_scope = (content and not any(mark in content for mark in "，,。；;\n")
                        and (_SUFFIX_GUARD.fullmatch(content) or _SUFFIX_WINDOW.fullmatch(content)))
        if uncertain_context:
            candidate = {**candidate, "kind": "none", "reading": "unknown"}
        elif suffix_scope:
            if has_guard:
                candidate = {**candidate, "kind": "none", "reading": "unknown"}
            else:
                first = candidate["end"] + later.index(content)
                guard = _anchor(text, first, first + len(content))
                candidate = {**candidate, "reading": "conditional", "parts": {**candidate["parts"], "guard": guard},
                             "scopes": [*candidate["scopes"], {"kind": "guard", **guard}]}
        elif candidate["kind"] in _HARD and content and later.lstrip().startswith(("，", ",")):
            following = candidates[index + 1] if index + 1 < len(candidates) else None
            if not _independent_next(text, candidate, following):
                candidate = {**candidate, "kind": "none", "reading": "unknown"}
        output.append(candidate)
    return output
