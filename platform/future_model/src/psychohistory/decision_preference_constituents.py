"""Compose positive stated preferences while preserving anchored scope and quantity."""

import re

from .decision_clause_units import _AVERAGED_PERIOD, _compatible_unit, _unresolved_named_source
from .decision_language import _GUARD_OPENERS, _SCOPE_ONLY, single_sentence_clauses
from .decision_relational_predicates import _DOUBT_OR_DENIAL, _OPTATIVE, _REPORT_HEADER, _REPORT_OWNERSHIP
from .decision_scope_boundaries import QUALIFIED_TOTAL, _CONDITIONAL_ATTACHMENT, _EVENT_GUARD, _EVENT_SUFFIX, measure_nominal_head
from .decision_semantics import COUNTERFACTUAL_CUE, _DIRECTIVE_NEGATION, comparison_modality
from .decision_sequence_language import _anchor, _quantity_span
from .decision_structured_language import _ESTIMATE, _HARD_MODAL, _HYPOTHESIS, _POSSESSIVE, _REF, _UNKNOWN


_NOMINAL = re.compile(r"[\w· -]{2,54}")
_COMPETING = re.compile(r"或|还是|及|和|与|與|二者|各自|分别|其中|且")
_EVENT = re.compile(r"(?:曲|乐章|演出|环节|行程|活动|课程|讨论|节目|通话|录音)$")
_PROHIBITED_TARGET = re.compile(
    rf"^(?:(?:我|我们|我們|本人)\s*)?(?:{_DIRECTIVE_NEGATION}|绝不|絕不|反对|反對|拒绝|拒絕|"
    r"(?:不|未)(?:赞成|贊成|支持|认可|认同|赞同))"
)
_SOURCE_LABEL = re.compile(
    r"^(?:(?:按(?:照)?|依(?:据|照)?|根据|根據)[^，。；：:]{0,20}(?:确认|確認|说明|說明|批复|回执|回執|日志|记录|記錄|纪要|紀要|文档|文檔)|"
    r"[^，。；：:]{1,16}?(?:坦言|直言|自述|写称|寫稱|推荐|推薦|留言)|"
    r"(?:纪要|紀要|备忘录|備忘錄|记录|記錄|报告|報告|(?:口播)?台词|臺詞)(?:原文|原话|原話|中|里)?(?:是|为|為|写着|寫着))"
)
_SCRIPTED_CONTEXT = re.compile(r"(?:样例|樣例|示例|脚本|腳本|剧本|劇本|台词|臺詞|演练|演練)")
_NONASSERTIVE_HEAD = re.compile(
    r"^(?:请问|請問|请教|(?:想|需(?:要)?|要|待)(?:问|確認|确认|核对)|本例|此例|以下示例|"
    r"(?:只|仅|僅)(?:作|为|為|供)(?:演示|示例|对照|對照|参考|參考|练习))"
)
_SCOPE_PREFIX = re.compile(
    r"^(?:(?:上|下|本)(?:个|個)?(?:月|周|年|星期)|今[天日年]|昨天|昨日|明天|明年|去年|周末|工作日|(?:仅|僅|只)(?:当|當|若|在))"
)
_EVENT_TRANSITION = re.compile(r"[\w· -]{0,32}(?:通电|通電|复电|復電|开机|關機|关机|開機|开门|关门|上班|下班|上课|下课|交付)")
_POSITIVE_EVALUATION = re.compile(
    r"\s*(?P<evaluation>(?:就|倒(?:是)?|也|会|便)?\s*(?:挺(?:好|合适)|不错|更(?:好|合适|称心|理想)))\s*"
)
_SELF_WRAP = re.compile(
    r"(?P<actor>我们|我們|我|本人)\s*(?P<modal>最想|更希望|希望|更愿意|更願意|愿意|願意|偏好|想要)\s*(?:把|将|將)\s*"
)
_PLACEMENT = re.compile(r"(?:放|设|設|定|保持|维持|維持|控制|安排)在\s*$")
_APPROXIMATE = re.compile(r"\s*(?P<approximation>左右|附近|上下)\s*")


def _property(text, first, end, unit, existing, opener):
    name = text[first:end].rstrip()
    if (not _NOMINAL.fullmatch(name) or _unresolved_named_source(name) or comparison_modality(name) is not None
            or any(marker.search(name) for marker in (_COMPETING, _ESTIMATE, _HARD_MODAL, _HYPOTHESIS, _UNKNOWN,
                    _DOUBT_OR_DENIAL, _SCOPE_ONLY, _CONDITIONAL_ATTACHMENT, _REPORT_HEADER, _REPORT_OWNERSHIP,
                    _PROHIBITED_TARGET, _SOURCE_LABEL, _NONASSERTIVE_HEAD, _SCOPE_PREFIX, _AVERAGED_PERIOD, QUALIFIED_TOTAL))):
        return None
    for edge in _EVENT_SUFFIX.finditer(name):
        prefix = name[:edge.start()]
        if _EVENT_GUARD.fullmatch(prefix) or _EVENT_TRANSITION.fullmatch(prefix):
            return None
    if not ((measure_nominal_head(name) and _compatible_unit(name, unit, terminal=True))
            or unit == "minute" and _EVENT.search(name)):
        return None
    end = first + len(name)
    parts = {"owner": _anchor(text, *opener.span("actor"))} if opener is not None else {}
    if pair := _POSSESSIVE.fullmatch(name):
        if any(particle.end() == len(pair["subject"]) for particle in _EVENT_SUFFIX.finditer(pair["subject"])):
            return None
        role = "reference" if _REF.fullmatch(pair["subject"]) else "subject"
        parts[role] = _anchor(text, first + pair.start("subject"), first + pair.end("subject"))
        first += pair.start("metric")
    elif "的" in name:
        return None
    for role in ("subject", "reference", "owner"):
        previous, recovered = existing.get(role), parts.get(role)
        if previous is not None and previous != recovered:
            if not (role == "subject" and recovered and opener and previous["end"] == recovered["end"]
                    and opener.start() <= previous["start"] < opener.end() == recovered["start"]):
                return None
    return {**parts, "metric": _anchor(text, first, end)}


def _preference_shape(text, start, end, amount):
    value_start, value_end = amount["start"], amount["end"]
    self_wrap = _SELF_WRAP.match(text, start, value_start)
    if self_wrap:
        predicate = _PLACEMENT.search(text, self_wrap.end(), value_start)
        tail = _APPROXIMATE.fullmatch(text, value_end, end)
        if predicate is None or (tail is None and text[value_end:end].strip()):
            return None
        modal = _anchor(text, *self_wrap.span("modal"))
        approximation = _anchor(text, *tail.span("approximation")) if tail else None
        first, opener = self_wrap.end(), self_wrap
    else:
        predicate = _OPTATIVE.search(text, start, value_start)
        evaluation = _POSITIVE_EVALUATION.fullmatch(text, value_end, end)
        if predicate is None or evaluation is None:
            return None
        modal = _anchor(text, *evaluation.span("evaluation"))
        first, opener, approximation = start, None, None
    operator = _anchor(text, predicate.start(), predicate.start() + len(predicate[0].rstrip()))
    return first, operator, modal, opener, approximation


def _is_within(anchor, larger):
    return larger["start"] <= anchor["start"] < anchor["end"] <= larger["end"]


def _compose_preference(text, row, frame, start, end, guard):
    if (frame is None or frame.quantity["kind"] != "scalar" or frame.scope not in {"direct", "conditional"}
            or row["kind"] not in {"none", "preference", "measurement"}
            or row["reading"] not in {"direct", "conditional"}):
        return row
    amount = frame.parts["quantity"]
    if not start < amount["start"] < amount["end"] <= end:
        return row
    shape = _preference_shape(text, start, end, amount)
    if shape is None:
        return row
    first, operator, modal, opener, approximation = shape
    if text[operator["end"]:amount["start"]].strip():
        return row
    existing = row["parts"]
    if existing.keys() & {"speaker", "time", "revision_marker", "revision_target"}:
        return row
    if guard and frame.parts.get("guard") != guard:
        return row
    scopes = {item["kind"]: item for item in row["scopes"]}
    if scopes.keys() - {"guard", "uncertainty"}:
        return row
    for condition in (scopes.get("guard"), existing.get("guard")):
        if condition and not (guard and _is_within(condition, guard) or not opener and _is_within(condition, operator)):
            return row
    suffix = approximation or modal
    for qualified in (scopes.get("uncertainty"), existing.get("negation")):
        if qualified and (qualified["start"] < amount["end"] or not _is_within(qualified, suffix)):
            return row
    parts = _property(text, first, operator["start"], frame.quantity["unit"], existing, opener)
    if parts is None:
        return row
    parts.update(quantity=amount, operator=operator, modal=modal)
    active_scopes = []
    if guard:
        parts["guard"] = guard
        active_scopes.append({"kind": "guard", **guard})
    if approximation:
        active_scopes.append({"kind": "uncertainty", **approximation})
    return {**row, **_anchor(text, start, end), "kind": "preference", "reading": "conditional" if guard else "direct",
            "parts": parts, "scopes": active_scopes}


def compose_preference_constituents(text, rows, frames):
    if not rows or any(mark in text for mark in "？?"):
        return rows
    clauses = single_sentence_clauses(text)
    guard = None
    if len(clauses) == 2:
        condition, offset = clauses[0]
        opening = _GUARD_OPENERS.match(condition)
        event = condition[opening.end():].strip() if opening else ""
        if (not _EVENT_GUARD.fullmatch(event) or _GUARD_OPENERS.search(event) or _SCRIPTED_CONTEXT.search(event)
                or _SOURCE_LABEL.search(condition)
                or _unresolved_named_source(condition) or COUNTERFACTUAL_CUE.search(condition)):
            return rows
        guard = _anchor(text, offset, offset + len(condition))
    elif len(clauses) != 1:
        return rows
    body, start = clauses[-1]
    end = start + len(body)
    if end - start > 400:
        return rows
    return [_compose_preference(text, row, frames.get(_quantity_span(row)), start, end, guard) for row in rows]
