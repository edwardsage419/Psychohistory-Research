"""Bounded deterministic grammar for provisional Chinese decision readings."""

from decimal import Decimal
from hashlib import sha256
import re

from .decision_cognition import METRICS
from .decision_language import _lexical_candidates, _parts
from .decision_parser_registry import ParserSpec, RawTurn
from .decision_quantities import quantity_expression


SPEC = ParserSpec(
    "compositional_zh", "0.12.0", "psychohistory.decision_language_candidate",
    ("typed_measurement", "strict_and_inclusive_bounds", "conjunction", "shared_guard"),
)

_OPERATORS = {
    "为": "measurement", "是": "measurement",
    "低于": "upper_strict", "少于": "upper_strict", "<": "upper_strict", "＜": "upper_strict",
    "最多": "upper_inclusive", "不超过": "upper_inclusive", "≤": "upper_inclusive",
    "高于": "lower_strict", "大于": "lower_strict", ">": "lower_strict", "＞": "lower_strict",
    "至少": "lower_inclusive", "不低于": "lower_inclusive", "≥": "lower_inclusive",
    "<=": "upper_inclusive", ">=": "lower_inclusive",
}
_OPERATOR = "|".join(re.escape(word) for word in sorted(_OPERATORS, key=len, reverse=True))
_METRIC = re.compile("|".join(f"(?P<{key}>{words})(?:时间|时长)?" for key, (_, _, _, words) in METRICS.items()))
_CLAUSE = re.compile(
    rf"(?:(?P<subject>方案[甲乙丙丁戊己庚辛壬癸A-Z0-9]{{1,4}})\s*的?)?\s*"
    r"(?P<owner>我的|本人的)?\s*"
    rf"(?P<metric>{_METRIC.pattern})\s*(?P<modal>必须|务必)?\s*"
    rf"(?P<operator>{_OPERATOR})\s*(?P<quantity>[^\n]+)"
)
_GUARDED = re.compile(r"(?P<guard>如果[\u4e00-\u9fff]{1,40})\s*[,，]\s*就\s*(?P<body>.+)")
# A guard is preserved verbatim and has no truth value. Exclude cues whose
# internal scope could compete with the explicit conditional construction.
_GUARD_CONFLICT = re.compile(r"如果|假如|要是|除非|否则|就|才|说|称")
_SENTENCE_ENDS = "。！？!?"


def _anchor(source, start):
    return {"source": source, "start": start, "end": start + len(source)}


def _clause(source, start, guard):
    if len(source) > 400 or not (match := _CLAUSE.fullmatch(source)):
        return None
    kind = _OPERATORS[match["operator"]]
    if kind == "measurement" and (not match["subject"] or match["modal"]):
        return None
    if match["subject"] and match["owner"]:
        return None
    quantity = match["quantity"]
    digest = sha256(quantity.encode("utf-8")).hexdigest()
    quanta = quantity_expression(quantity, 0, _lexical_candidates(quantity, digest, compose=True), digest)
    metric_key = _METRIC.fullmatch(match["metric"]).lastgroup
    if (not quanta or quanta["anchor"]["source"] != quantity or quanta["period"]
            or quanta["unit"] != METRICS[metric_key][1]
            or kind != "measurement" and quanta["kind"] == "range"
            or not 0 <= Decimal(quanta["lower"]) <= Decimal(quanta["upper"]) <= 10**8):
        return None
    parts = {role: _anchor(match[role], start + match.start(role))
             for role in ("subject", "owner", "metric", "modal", "operator", "quantity") if match[role]}
    if guard is not None:
        parts["guard"] = guard
    return {**_anchor(source, start), "kind": kind, "parts": parts}


def parse(raw: RawTurn) -> list[dict]:
    """Return exact source slices for fully recognized sentence-level groups."""
    candidates = []
    for sentence, origin in _parts(raw.text, _SENTENCE_ENDS):
        if raw.text[origin + len(sentence):].lstrip().startswith(("？", "?")):
            continue
        guard = None
        if match := _GUARDED.fullmatch(sentence):
            if _GUARD_CONFLICT.search(match["guard"][2:]):
                continue
            guard = _anchor(match["guard"], origin)
            sentence, origin = match["body"], origin + match.start("body")
        # re.split preserves empty arms so malformed conjunctions fail closed.
        group = []
        start = origin
        for arm in sentence.split("且"):
            stripped = arm.strip()
            result = _clause(stripped, start + len(arm) - len(arm.lstrip()), guard)
            if not result:
                break
            if group:
                result["parts"]["conjunction"] = _anchor("且", start - 1)
            group.append(result)
            start += len(arm) + 1
        else:
            candidates.extend(group)
            if len(candidates) > 96:
                return []
    return candidates
