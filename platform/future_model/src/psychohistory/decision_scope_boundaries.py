"""Reconcile roles at explicit temporal and modal boundaries in candidate frames."""

import re

from .decision_cognition import NOTICE_SOURCE, _CONCEPT_WORD, _METRIC_WORD, dependent_source_qualifier, unresolved_source_attribution
from .decision_comparison_composition import _ATTRIBUTIVE_PREDICATE
from .decision_language import _COUNT, _GUARD_OPENERS, _SCOPE_ONLY, _unquoted_boundaries, single_sentence_clauses
from .decision_relational_predicates import _DOUBT_OR_DENIAL, _INLINE_REPORT, _REPORT_HEADER, _REPORT_OWNERSHIP
from .decision_semantics import COUNTERFACTUAL_CUE, comparison, comparison_modality
from .decision_sequence_language import _anchor, _quantity_span, complete_scalar_bridge
from .decision_structured_language import _CONDITION, _ESTIMATE, _HARD_MODAL, _HYPOTHESIS, _REPORT, _UNKNOWN


_WEEKDAY = re.compile(
    r"(?:(?:从|到|截至|截止到|直到)\s*)?(?:周|星期|礼拜)[一二三四五六日天]"
    r"(?P<day_part>凌晨|早上|上午|中午|下午|傍晚|晚上|夜间|白天)?(?:之前|之后|以前|以后|当天|起|前|后)?"
)
_EVENT_SUFFIX = re.compile(r"之前|之后|以前|以后|期间|前|后")
_NOMINAL_COMPOUNDS = {"前台", "后台", "后方", "前方", "后门", "前门", "后卫", "前卫", "后备", "前沿", "后援", "前端", "后端", "后勤"}
_HYPOTHESIS_MODIFIER = re.compile(r"(?:^|[，,；;：:。\n])(?P<modifier>暂且|姑且|权且|先)$")
_FUTURE_MODAL = re.compile(r"\s*(?P<modal>将会|会|将)\s*")
_WINDOW_DIRECTION = {"往后", "今后", "未来", "接下来", "过去", "此前", "往前"}
_WINDOW_DURATION = re.compile(rf"{_COUNT}(?:天|日|周|星期|个月|月)")
_WINDOW_SUFFIX = re.compile(r"\s*(?:半|前|后|内|起|整|之前|之后|以内|之内|以来|左右|以上|以下)")
_GUARD_COMPARISONS = {"upper_inclusive": "<=", "upper_strict": "<", "lower_inclusive": ">=", "lower_strict": ">"}
_EVENT_GUARD = re.compile(
    r"[\w· -]{1,40}?(?:延后|延期|延误|失效|到期|逾期|取消|完成|通过|开始|结束|"
    r"中断|中止|恢复|停止|启动|关闭|开放|停用|停机|停运|冻结|停电|断电|"
    r"损坏|破损|开封|分流|满载|离线|到场|签收|上涨|下降|增加|减少)"
)
_SHARED_CONSEQUENT = re.compile(r"(?:同时|同時|并且|並且|而且|以及)\s*")
_CONDITIONAL_ATTACHMENT = re.compile(r"(?:只|仅)(?:在|限|供)|不适用|不生效|暂作")
QUALIFIED_TOTAL = re.compile(r"不(?:计|含|包括|包含)|除外|另计|另算|(?:参考|参照|沿用)(?=上|前|去|历|既|原|当|本)")
_METRIC_NOUN_TAIL = re.compile(r"(?:时长|时间|等待|等候|间隔|路程|距离|高度|宽度|金额|成本|费用|量|率|值|度|重|额|价|费)$")


def measure_nominal_head(name):
    return bool(_METRIC_NOUN_TAIL.search(name) or any(
        hit.end() == len(name) for lexicon in (_METRIC_WORD, _CONCEPT_WORD) for hit in lexicon.finditer(name)
    ))


def _time_and_nominal(text, row, parts, time):
    start, end = time["start"], time["end"]
    if start != row["start"]:
        return time
    adjacent = [(role, part) for role in ("subject", "metric")
                if (part := parts.get(role)) and part["start"] == end]
    if len(adjacent) != 1:
        return time
    [(role, following)] = adjacent
    known = _WEEKDAY.match(text, start)
    if known:
        boundary = known.end()
        if (boundary < end and (role != "subject" or text[following["end"]:following["end"] + 1] != "的"
                                or text[boundary:boundary + 1] in {"早", "中", "晚"})):
            return time
        if known.start("day_part") == end and text[known.end("day_part"):known.end("day_part") + 1] == "班":
            return time
    else:
        suffix = _EVENT_SUFFIX.match(text, end)
        if suffix is None:
            return time
        boundary = suffix.end()
    if boundary == end or boundary + 1 >= following["end"]:
        return time
    if boundary > end and text[boundary - 1:boundary + 1] in _NOMINAL_COMPOUNDS:
        return time
    parts[role] = _anchor(text, boundary, following["end"])
    parts["time"] = _anchor(text, start, boundary)
    return parts["time"]


def _window_fragment(text, row):
    parts = row["parts"]
    return (row["kind"] == "none" and row["reading"] == "direct" and not row["scopes"]
            and set(parts) == {"metric", "quantity"} and parts["metric"]["source"] in _WINDOW_DIRECTION
            and parts["metric"]["start"] == row["start"] and parts["quantity"]["end"] == row["end"]
            and not text[parts["metric"]["end"]:parts["quantity"]["start"]].strip()
            and _WINDOW_DURATION.fullmatch(parts["quantity"]["source"]))


def compose_scope_boundaries(text, readings):
    """Keep descriptive scope provenance and avoid treating a period as its governed value."""
    output = []
    pending_window = None
    for row in readings:
        parts = dict(row["parts"])
        scopes = {anchor["kind"]: {key: anchor[key] for key in ("start", "end", "source")} for anchor in row["scopes"]}
        nominal = parts.get("subject") or parts.get("metric")
        if pending_window and nominal and not scopes.keys() & {"time", "speaker"}:
            end = pending_window["end"]
            gap = text[end:nominal["start"]]
            if end <= row["start"] and not gap.strip() and "\n" not in gap and not _WINDOW_SUFFIX.match(text, end):
                scopes["time"] = _anchor(text, pending_window["start"], end)
                output.pop()
        pending_window = row if _window_fragment(text, row) else None
        if "time" in scopes:
            scopes["time"] = _time_and_nominal(text, row, parts, scopes["time"])
        if row["reading"] == "hypothetical" and (hypothesis := scopes.get("hypothesis")):
            modifier = _HYPOTHESIS_MODIFIER.search(text, 0, hypothesis["start"])
            if modifier:
                scopes["hypothesis"] = _anchor(text, modifier.start("modifier"), hypothesis["end"])
        if (row["reading"] == "estimated" and (uncertainty := scopes.get("uncertainty"))
                and (operator := parts.get("operator"))):
            modifier = _FUTURE_MODAL.fullmatch(text, uncertainty["end"], operator["start"])
            if modifier:
                parts["operator"] = _anchor(text, modifier.start("modal"), operator["end"])
        output.append({**row, "parts": parts, "scopes": [
            {"kind": role, **anchor} for role, anchor in sorted(scopes.items(), key=lambda item: item[1]["start"])
        ]})
    return output


def _guard_consequent(text, row, frame, guard, opener_end):
    parts = row["parts"]
    scopes = {node["kind"]: _anchor(text, node["start"], node["end"]) for node in row["scopes"]}
    speaker = scopes.get("speaker")
    if (frame is None or frame.scope != "conditional" or frame.cue not in _GUARD_COMPARISONS
            or frame.parts.get("guard") != guard or parts.get("guard") != guard or scopes.get("guard") != guard
            or not speaker or not guard["start"] <= speaker["start"] < speaker["end"] <= opener_end
            or scopes.keys() & {"question", "uncertainty", "hypothesis"}
            or (parts.get("speaker") is not None and parts["speaker"] != speaker)):
        return row
    if any(parts.get(role) != frame.parts.get(role) for role in ("subject", "metric", "reference", "operator")):
        return row
    if comparison(text[row["start"]:row["end"]]) != _GUARD_COMPARISONS[frame.cue]:
        return row
    return {**row, "kind": frame.cue, "reading": "conditional",
            "parts": {role: part for role, part in parts.items() if role != "speaker"},
            "scopes": [node for node in row["scopes"] if node["kind"] != "speaker"]}


def _closed_consequent(text, clause, start, row, frame, guard, *, later):
    end = start + len(clause)
    if (frame is None or frame.scope != "conditional" or frame.cue not in _GUARD_COMPARISONS
            or frame.quantity["kind"] != "scalar"
            or frame.parts.get("guard") != guard or (row["start"], row["end"]) != (start, end)
            or _unresolved_consequent(clause, frame.parts)):
        return False
    parts = frame.parts
    metric = parts.get("metric")
    operator = parts.get("operator")
    if not metric or not operator or not complete_scalar_bridge(text, start, end, operator, parts["quantity"]):
        return False
    name = metric["source"]
    if not measure_nominal_head(name):
        return False
    if later:
        join = _SHARED_CONSEQUENT.match(clause)
        if join is None:
            return False
        start += join.end()
    subject = parts.get("subject")
    if subject:
        if subject["start"] != start or text[subject["end"]:metric["start"]].strip() != "的":
            return False
        start = metric["start"]
    if metric["start"] != start:
        return False
    remaining = text[metric["end"]:operator["start"]].strip()
    return not remaining or bool(_HARD_MODAL.fullmatch(remaining))


def _unresolved_consequent(clause, parts):
    return (bool({"reference", "speaker", "revision_marker"} & parts.keys())
            or comparison_modality(clause) is not None
            or any(pattern.search(clause) for pattern in (_GUARD_OPENERS, _SCOPE_ONLY, _CONDITIONAL_ATTACHMENT,
                                                          _DOUBT_OR_DENIAL, NOTICE_SOURCE)))


def reconcile_guard_speakers(text, readings, frames):
    """Resolve a learned speaker span fully occupied by a verified guard opener."""
    if not any(row["kind"] == "none" and row["reading"] == "reported" for row in readings):
        return readings
    clauses = single_sentence_clauses(text)
    if len(clauses) < 2 or len(readings) != len(clauses) - 1 or _unquoted_boundaries(text) != text:
        return readings
    clause, start = clauses[0]
    opener = _CONDITION.match(clause)
    if opener is None or not 2 <= opener.end() < len(clause):
        return readings
    event = clause[opener.end():].strip()
    if COUNTERFACTUAL_CUE.search(clause) or _GUARD_OPENERS.search(event) or not _EVENT_GUARD.fullmatch(event):
        return readings
    if (unresolved_source_attribution(text)
            or any(pattern.search(text) for pattern in (_REPORT, _ATTRIBUTIVE_PREDICATE, _HYPOTHESIS, _ESTIMATE, _UNKNOWN))
            or any(dependent_source_qualifier(body) or _INLINE_REPORT.match(body)
                   or _REPORT_HEADER.fullmatch(body) or _REPORT_OWNERSHIP.fullmatch(body) for body, _ in clauses)):
        return readings
    guard = _anchor(text, start, start + len(clause))
    if any(not _closed_consequent(text, clause, start, row, frames.get(_quantity_span(row)), guard, later=index > 0)
           for index, ((clause, start), row) in enumerate(zip(clauses[1:], readings, strict=True))):
        return readings
    return [
        _guard_consequent(text, row, frames.get(_quantity_span(row)), guard, start + opener.end())
        if row["kind"] == "none" and row["reading"] == "reported" else row for row in readings
    ]
