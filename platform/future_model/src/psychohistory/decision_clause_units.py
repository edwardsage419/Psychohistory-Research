"""Bind a declared unit to the unique adjacent amount and its original period."""

import re
from unicodedata import normalize

from .decision_clause_topics import _declared_topic, attach_clause_topics
from .decision_cognition import METRICS, _CONCEPT_WORD, _METRIC_WORD
from .decision_language import (
    _COMPOSED_NUMERAL, _COST, _COUNTED_PERIOD, _CURRENCY_PREFIX, _CYCLE, _EXTENDED_UNITS, _PERIODS, _qualified_number,
    _unquoted_boundaries, quantity_scope_issue, single_sentence_clauses,
)
from .decision_quantities import _COUNT_UNITS, _CURRENCY_NAMES, _SCALES, _SIGN_PREFIX, currency_unit
from .decision_sequence_language import _anchor
from .decision_structured_language import _REPORT


_UNIT_DECLARATION = re.compile(r"(?P<label>计量单位|单位|币种)\s*(?:为|是|用|按)\s*(?P<unit>[^，。,\s]{1,16})")
_CURRENCIES = frozenset(_CURRENCY_NAMES)
_UNSPECIFIED_CURRENCIES = {"元", "块", "块钱", "¥", "￥"}
_MONEY_CONCEPTS = {"cost", "income", "rent", "parking"}
_UNIT_EDGE = " \t\u3000\"'“”‘’「」『』《》"
_PER = re.compile(r"(?:每|按|[/／])\s*")
_DENOMINATOR = re.compile(rf"{_CYCLE}|户|份|组|件|张|台|箱|单|笔|桶")


def _declared_unit(clause):
    heading = _UNIT_DECLARATION.fullmatch(clause)
    if heading is None:
        return None
    token = heading["unit"]
    match = _EXTENDED_UNITS.fullmatch(token)
    unit = match.lastgroup if match else None
    currency = currency_unit(token)
    if currency in _CURRENCIES and token not in _UNSPECIFIED_CURRENCIES:
        return currency, heading.span("unit")
    if heading["label"] == "币种" or not unit or unit in {"currency", "quarter_hour"}:
        return None
    return _COUNT_UNITS.get(token, unit), heading.span("unit")


def _compatible_unit(metric, unit):
    nominal = _PERIODS.sub("", metric).strip()
    monetary = (re.search(_COST, nominal) or any(hit.lastgroup in _MONEY_CONCEPTS for hit in _CONCEPT_WORD.finditer(nominal))
                or len(nominal) > 2 and nominal.endswith("费") and not nominal.endswith("耗费"))
    if monetary or unit in _CURRENCIES:
        return bool(monetary) and unit in _CURRENCIES
    axes = {METRICS[hit.lastgroup][1] for hit in _METRIC_WORD.finditer(metric)}
    canonical, _ = _SCALES.get(unit, (unit, 1))
    return not axes or axes == {canonical}


def _named_currency(source):
    return any(hit.lastgroup == "currency" and hit[0] not in _UNSPECIFIED_CURRENCIES
               for hit in _EXTENDED_UNITS.finditer(normalize("NFKC", source)))


def _complete_scalar(amount, source, start, end):
    if source[start:end] != amount[start:end] or quantity_scope_issue(source):
        return False
    left = normalize("NFKC", amount[:start]).rstrip(_UNIT_EDGE)
    right = normalize("NFKC", amount[end:]).lstrip(_UNIT_EDGE)
    if _SIGN_PREFIX.search(left) or _CURRENCY_PREFIX.search(left) or _EXTENDED_UNITS.match(right):
        return False
    return any((hit.start(), hit.start() + len(hit[0].rstrip())) == (start, end)
               for hit in _COMPOSED_NUMERAL.finditer(source))


def _period_source(text, originals):
    periods = []
    for clause, start in originals:
        visible = _unquoted_boundaries(clause)
        stated = list(_PERIODS.finditer(clause))
        if _COUNTED_PERIOD.search(clause) or any(visible[hit.start():hit.end()] != hit[0] for hit in stated):
            return None
        for prefix in _PER.finditer(clause):
            first = prefix.start()
            if _PERIODS.match(clause, first):
                continue
            if _EXTENDED_UNITS.match(clause, prefix.end()) or _DENOMINATOR.match(clause, prefix.end()):
                return None
        periods.extend((hit.lastgroup, _anchor(text, start + hit.start(), start + hit.end()))
                       for hit in stated)
    if len(periods) > 1:
        return None
    return periods[0] if periods else (None, None)


def _binding(text, frame, clauses):
    parts = frame["parts"]
    amount, amount_start = clauses[-2]
    statement, unit_start = clauses[-1]
    quantity = parts["quantity"]
    metric = parts.get("metric")
    value = _qualified_number(quantity["source"])
    unit_reading = _declared_unit(statement)
    if (not unit_reading or not value or not metric or "operator" not in parts
            or frame.get("reading") not in {"direct", "estimated"} or "speaker" in parts
            or not amount_start <= quantity["start"] < quantity["end"] <= amount_start + len(amount)):
        return None
    source = _unquoted_boundaries(amount)
    start, end = (quantity[key] - amount_start for key in ("start", "end"))
    unit, unit_span = unit_reading
    if (_REPORT.search(source) or not _complete_scalar(amount, source, start, end)
            or any(_named_currency(clause) for clause, _ in clauses[:-1])
            or not _compatible_unit(metric["source"], unit)):
        return None
    if len(clauses) == 3:
        topic, first = clauses[0]
        source_topic = _declared_topic(text, topic, first)
        if (not source_topic or quantity_scope_issue(_unquoted_boundaries(topic))
                or parts.get("topic") != _anchor(text, first, first + len(topic))
                or any(parts.get(role) != source_topic[0].get(role) for role in ("subject", "metric"))):
            return None
    period = _period_source(text, clauses[:-1])
    if period is None:
        return None
    period_name, period_anchor = period
    anchors = {"unit_declaration": _anchor(text, unit_start, unit_start + len(statement)),
               "unit": _anchor(text, *(unit_start + pos for pos in unit_span))}
    if period_anchor:
        anchors["period"] = period_anchor
    return {"value": value, "unit": unit, "period": period_name}, anchors


def attach_clause_units(text, frames):
    if len(frames) != 1 or not any(label in text for label in ("单位", "币种")):
        return frames
    clauses = single_sentence_clauses(text)
    if len(clauses) not in {2, 3}:
        return frames
    statement, end_at = clauses[-1]
    first, end = clauses[0][1], end_at + len(statement)
    if end - first > 400 or not _declared_unit(statement):
        return frames
    [frame] = frames
    if len(clauses) == 3:
        prefix, prefix_at = clauses[-2]
        [frame] = attach_clause_topics(text[:prefix_at + len(prefix)], frames)
    result = _binding(text, frame, clauses)
    if result is None:
        return frames
    quantity, anchors = result
    return [{**frame, **_anchor(text, first, end), "parts": {**frame["parts"], **anchors},
             "qualified_quantity": quantity}]


def validate_clause_unit(text, frame):
    clauses = single_sentence_clauses(text)
    result = _binding(text, frame, clauses) if len(clauses) in {2, 3} else None
    if result is None:
        raise ValueError("A qualified quantity requires its source and declared unit")
    quantity, anchors = result
    if (frame["qualified_quantity"] != quantity
            or any(frame["parts"].get(role) != source for role, source in anchors.items())
            or "period" in frame["parts"] and "period" not in anchors):
        raise ValueError("The declaration does not match the anchored value, unit and period")
    return quantity
