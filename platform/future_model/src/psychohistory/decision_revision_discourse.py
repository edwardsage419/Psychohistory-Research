"""Compose a replacement value with its target and explicit revision evidence."""

import re

from .decision_clause_units import _AVERAGED_PERIOD, _compatible_unit, _unresolved_named_source, named_currencies
from .decision_language import _GUARD_OPENERS, _SCOPE_ONLY, single_sentence_clauses
from .decision_relational_predicates import _DOUBT_OR_DENIAL, _INLINE_REPORT, _REPORT_OWNERSHIP
from .decision_scope_boundaries import _CONDITIONAL_ATTACHMENT, _METRIC_NOUN_TAIL
from .decision_semantics import _MODAL_QUESTION, comparison_modality
from .decision_sequence_language import _anchor, _quantity_span
from .decision_structured_language import _ESTIMATE, _HYPOTHESIS, _REF, _UNKNOWN


_NOMINAL = re.compile(r"[\w· -]{2,54}")
_COMPETING = re.compile(r"或|还是|以及|二者|各自|分别|其中|且")
_JOINT_NOMINAL = re.compile(r"与|與|和|及|跟")
_PENDING_AUTHORITY = re.compile(r"(?:等待|待|须经|需经)(?:复?核|审|審|确认|確認|证实|批准|批复)")
_OLD_VALUE = r"(?:原先(?:的)?|原来(?:的)?|先前(?:的)?|之前(?:的)?|原|旧|前)(?:数(?:值|字|据)?|值|额度|阈值|金额|用量)"
_RETIREMENT = re.compile(rf"(?:不是\s*{_OLD_VALUE}|{_OLD_VALUE}\s*(?:作废|无效|失效|撤回|取消))$")
_SELECTION = re.compile(r"(?P<operator>以|用|拿|把)\s*$")
_AUTHORITATIVE_SELECTION = re.compile(r"\s*(?P<effect>为准)\s*")
_NEW_VALUE = re.compile(
    r"\s*(?P<effect>作为|作|当)\s*(?P<marker>(?:新|更新(?:后)?|替代|替换(?:后)?)(?:数值|数字|金额|额度|值))\s*"
)
_REPLACEMENT = re.compile(
    r"(?:请\s*)?(?P<marker>(?:替换|更换|调换|换|改|调整|更新|更正|修正)(?:成|为|為|到))\s*"
)


def _target(text, start, end, unit):
    name = text[start:end].rstrip()
    currencies = named_currencies(name)
    if (not _NOMINAL.fullmatch(name) or comparison_modality(name) is not None or _MODAL_QUESTION.match(name)
            or any(pattern.search(name) for pattern in (_COMPETING, _DOUBT_OR_DENIAL, _INLINE_REPORT,
                    _REPORT_OWNERSHIP, _SCOPE_ONLY, _CONDITIONAL_ATTACHMENT, _AVERAGED_PERIOD, _PENDING_AUTHORITY))
            or not _METRIC_NOUN_TAIL.search(name)
            or (currencies and currencies != {unit}) or not _compatible_unit(name, unit, require_axis=True)):
        return None
    parts = {"revision_target": _anchor(text, start, start + len(name))}
    subject, linker, metric = name.partition("的")
    if linker:
        if not subject or not metric or _JOINT_NOMINAL.search(subject):
            return None
        role = "reference" if _REF.fullmatch(subject) else "subject"
        parts[role] = _anchor(text, start, start + len(subject))
        start += len(subject) + len(linker)
    parts["metric"] = _anchor(text, start, parts["revision_target"]["end"])
    return parts


def _selection_parts(text, clause, start, amount, retirement=None):
    amount_start, amount_end = amount["start"] - start, amount["end"] - start
    pick = _SELECTION.search(clause, 0, amount_start)
    if pick is None:
        return None
    if retirement is None:
        effect = _NEW_VALUE.fullmatch(clause, amount_end)
        if effect is None:
            return None
        marker = _anchor(text, start + effect.start("marker"), start + effect.end("marker"))
    else:
        old_clause, old_start = retirement
        effect = _AUTHORITATIVE_SELECTION.fullmatch(clause, amount_end)
        if pick["operator"] != "以" or effect is None or not _RETIREMENT.fullmatch(old_clause):
            return None
        marker = _anchor(text, old_start, old_start + len(old_clause))
    return start + pick.start(), {"operator": _anchor(text, start + pick.start("operator"), start + pick.end("operator")),
                                  "postfix_operator": _anchor(text, start + effect.start("effect"), start + effect.end("effect")),
                                  "revision_marker": marker}


def _imperative_parts(text, prior, current, amount, reading):
    old, start = prior
    clause, offset = current
    retired = _RETIREMENT.search(old)
    edit = _REPLACEMENT.fullmatch(clause, 0, amount["start"] - offset)
    if retired is None or edit is None or clause[amount["end"] - offset:].strip():
        return None
    covers = {"guard": (start, start + len(old)), "time": (offset, amount["start"])}
    for scope in reading["scopes"]:
        span = covers.get(scope["kind"])
        if span is None or not span[0] <= scope["start"] < scope["end"] <= span[1]:
            return None
    return start + retired.start(), {
        "topic": _anchor(text, start + retired.start(), start + retired.end()),
        "revision_marker": _anchor(text, offset + edit.start("marker"), offset + edit.end("marker")),
    }


def compose_revision_discourse(text, readings, frames):
    if (len(readings) != 1 or any(char in text for char in "？?")
            or not any(token in text for token in ("为准", "更新", "替", "旧", "原", "新", "无效", "作废"))):
        return readings
    [reading] = readings
    frame = frames.get(_quantity_span(reading))
    if (frame is None or frame.scope != "direct" or frame.quantity["kind"] != "scalar"
            or frame.quantity["period"] is not None or reading["kind"] not in {"none", "revision"}
            or reading["reading"] not in {"direct", "conditional"}):
        return readings
    clauses = single_sentence_clauses(text)
    if len(clauses) not in {1, 2} or any(
            _unresolved_named_source(clause) or _GUARD_OPENERS.match(clause)
            or any(pattern.search(clause) for pattern in (_ESTIMATE, _HYPOTHESIS, _UNKNOWN))
            for clause, _ in clauses):
        return readings
    amount = frame.parts["quantity"]
    first, start = clauses[0]
    last, end_start = clauses[-1]
    if start <= amount["start"] < amount["end"] <= start + len(first) and not reading["scopes"]:
        parsed = _selection_parts(text, first, start, amount, retirement=clauses[1] if len(clauses) == 2 else None)
    elif len(clauses) == 2 and end_start <= amount["start"] < amount["end"] <= end_start + len(last):
        parsed = _imperative_parts(text, clauses[0], clauses[1], amount, reading)
    else:
        return readings
    end = end_start + len(last)
    if parsed is None or end - start > 400:
        return readings
    target_end, marks = parsed
    parts = _target(text, start, target_end, frame.quantity["unit"])
    if parts is None or any(parts.get(role) != reading["parts"][role]
                            for role in ("subject", "reference", "owner") if role in reading["parts"]):
        return readings
    return [{**reading, **_anchor(text, start, end), "kind": "revision", "reading": "direct", "scopes": [],
             "parts": {**parts, **marks, "quantity": amount}}]
