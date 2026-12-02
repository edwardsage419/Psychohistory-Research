"""Compose comparisons whose predicates govern the same anchored quantity."""

import re

from .decision_cognition import _REFUSAL_ACTION, _RESPONSE_HEAD
from .decision_language import _unquoted_boundaries
from .decision_semantics import ELSE_MARKERS, comparison_modality
from .decision_sequence_language import _anchor


_LOWER_BOUND = {"至少", "最少", "最低", "起码", "最起码", ">=", "≥"}
_UPPER_BOUND = {"最多", "至多", "顶多", "最高", "<=", "≤"}
_BOUND = "|".join(sorted(_LOWER_BOUND | _UPPER_BOUND, key=lambda term: (-len(term), term)))
_GREATER = r"[多大高长長贵貴重](?:于|於|过|過)|超过|超過"
_LESS = r"[少小低短轻輕](?:于|於|过|過)|不到"
_STRICT = re.compile(rf"(?P<greater>{_GREATER})|(?P<less>{_LESS})")
_BOUND_CHAIN = re.compile(
    rf"(?<![不没沒未非])(?P<bound>{_BOUND})\s*(?:必须|務必|务必|得|要|需(?:要)?)?\s*"
    rf"(?P<strict>{_GREATER}|{_LESS})\s*$"
)
_ATTRIBUTIVE_PREDICATE = re.compile(
    r"以为|认为|觉得|猜想|设想|举例|示例|反例|演示|比如|例如|譬如|假设|假定|假装|"
    r"传言|传闻|写道|记载道|转发|模拟(?:对话|场景)|角色扮演"
)
_SCOPED_REFUSAL = re.compile(r"的时候|情况下|情形下|去年|前年|当年|当时|曾经|往年|以往|从前|[：:]")


def _ordered_limits(text, candidate, operator, quantity):
    parts = candidate["parts"]
    comparison = _BOUND_CHAIN.search(text, candidate["start"], quantity["start"])
    if comparison is None or text[quantity["end"]:candidate["end"]].strip():
        return None
    first, last = comparison.start("bound"), comparison.end("strict")
    if not first <= operator["start"] < operator["end"] <= last:
        return None
    if "negation" in parts or any(anchor["end"] > first for role in ("subject", "reference")
                                  if (anchor := parts.get(role))):
        return None
    greater = _STRICT.fullmatch(comparison["strict"]).lastgroup == "greater"
    # The scalar intersection and the reading as a minimum requirement agree
    # on the strict direction only when both adverbs point the same way.
    compatible = (comparison["bound"] in _LOWER_BOUND) == greater
    parts = {**parts, "operator": _anchor(text, first, last)}
    metric = parts.get("metric")
    if metric and metric["start"] < first < metric["end"]:
        parts["metric"] = _anchor(text, metric["start"], first)
    if not compatible:
        return {**candidate, "kind": "none", "reading": "unknown", "parts": parts}
    return {**candidate, "kind": "lower_strict" if greater else "upper_strict", "parts": parts}


def _compose_comparison(text, unquoted, candidate):
    if candidate["reading"] not in {"direct", "conditional"} or comparison_modality(candidate["source"]):
        return candidate
    parts = candidate["parts"]
    operator = parts.get("operator")
    quantity = parts["quantity"]
    if operator is None or operator["end"] > quantity["start"]:
        return candidate
    if (text[candidate["end"]:].strip(" \t\r\n。.!！")
            or unquoted[operator["start"]:candidate["end"]] != text[operator["start"]:candidate["end"]]
            or _ATTRIBUTIVE_PREDICATE.search(unquoted, 0, operator["start"])):
        return candidate
    if limits := _ordered_limits(text, candidate, operator, quantity):
        return limits
    if (candidate["reading"] != "direct" or text[:candidate["start"]].strip()
            or _SCOPED_REFUSAL.search(unquoted, candidate["start"], operator["start"])
            or text[operator["end"]:quantity["start"]].strip()):
        return candidate
    if (negation := parts.get("negation")) and negation["start"] < quantity["start"]:
        return candidate
    strict = _STRICT.fullmatch(operator["source"])
    response = text[quantity["end"]:candidate["end"]].strip()
    head = _RESPONSE_HEAD.match(response)
    plain_refusal = _REFUSAL_ACTION.fullmatch(response, head.end()) or response[head.end():] == "谢绝"
    if (strict and plain_refusal and (head["actor"] or head["connector"])
            and head["connector"] not in ELSE_MARKERS and "才" not in response):
        # Refusal for an open range makes staying outside that range necessary.
        return {**candidate, "kind": "upper_inclusive" if strict.lastgroup == "greater" else "lower_inclusive"}
    return candidate


def compose_comparisons(text, candidates):
    """Keep explicit order, conflict and refusal interpretations descriptive."""
    unquoted = _unquoted_boundaries(text)
    return [_compose_comparison(text, unquoted, candidate) for candidate in candidates]
