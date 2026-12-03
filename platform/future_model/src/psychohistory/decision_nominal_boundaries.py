"""Resolve complete material roles at competing time and speech-act boundaries."""

import re

from .decision_civil_times import _CIVIL_PERIOD
from .decision_clause_units import _unresolved_named_source
from .decision_equality_predicates import _exact_nominal
from .decision_language import _COUNT, _COUNTED_PERIOD, _DATE, _GUARD_OPENERS, _PERIODS, single_sentence_clauses
from .decision_scope_boundaries import _EVENT_SUFFIX, _GUARD_COMPARISONS, _WEEKDAY, _WINDOW_DURATION
from .decision_sequence_language import _anchor, _quantity_span, complete_scalar_bridge
from .decision_sequence_roles import _SUBJECT_OPENERS
from .decision_structured_language import _CONDITION, _HYPOTHESIS, _TEMPORAL


_TIME_EDGE = re.compile(
    rf"^(?:清晨|黎明|黄昏|黃昏|深夜|午夜|夜间|夜間|白天|[早晚夜白]班|"
    rf"今[天日年]|昨[天日晚]|明[天日年晚]|[次翌]日|前天|后天|後天|去年|当[日晚]|當[日晚]|"
    rf"周末|工作日|[本上下](?:周|週|月|季度?|年)|(?:月|年|季)[初末底]|过去|過去|近来|近來|"
    rf"春节|春節|中秋|国庆|國慶|元旦|端午|(?:第|上|下|新)\s*{_COUNT}\s*(?:轮|輪|期|季)|{_DATE})"
)
_TIME_MODIFIER_END = re.compile(r"当天|當天|之际|之際|当时|當時|时候|時候|时$|時$|起$")
_TIME_CONTINUATION = re.compile(r"时(?!间|长|段|刻)|時(?!間|長|段|刻)|当天|當天|之际|之際|时候|時候")
_ASSUMPTION = re.compile(rf"(?:(?:让)?(?:我(?:们|們)?|咱(?:们|們)?|本人)\s*)?"
                         rf"(?P<scope>(?:(?:先|暂且|暫且|姑且|权且|權且)\s*)?(?:{_HYPOTHESIS.pattern}))\s*")
_EXISTENTIAL_HEAD = re.compile(r"(?:存在|具有|设有|設有|已有|有|没有|沒有|缺少)")
_ASSERTION_ACT = re.compile(r"断言|斷言|声称|聲稱|宣称|宣稱|主张|主張|宣布|宣佈|证实|證實|强调|強調")


def _explicit_time(prefix, nominal):
    return (_TIME_EDGE.match(nominal) or _TEMPORAL.match(nominal) or _WEEKDAY.match(nominal) or _CIVIL_PERIOD.match(nominal)
            or _WINDOW_DURATION.match(nominal) or _COUNTED_PERIOD.match(nominal) or _PERIODS.match(nominal)
            or _EVENT_SUFFIX.search(prefix) or _TIME_MODIFIER_END.search(prefix)
            or _TIME_CONTINUATION.match(nominal, len(prefix)))


def _closed_metric(text, row, frame, clauses):
    parts = row["parts"]
    full = frame.parts.get("metric")
    prefix, metric, operator = (parts.get(role) for role in ("time", "metric", "operator"))
    if not all((full, prefix, metric, operator)) or len(clauses) != 2:
        return row
    (condition, condition_start), (clause, first) = clauses
    guard = _anchor(text, condition_start, condition_start + len(condition))
    scopes = {item["kind"]: item for item in row["scopes"]}
    if (row["kind"] not in _GUARD_COMPARISONS or frame.cue != row["kind"] or scopes.keys() != {"guard", "time"}
            or frame.scope != "conditional" or not (_CONDITION.match(condition) or _GUARD_OPENERS.match(condition))
            or frame.parts.get("guard") != guard or parts.get("guard") != guard or frame.parts.get("operator") != operator
            or any(role in frame.parts or role in parts for role in ("subject", "reference", "speaker", "owner"))
            or scopes["time"] != {"kind": "time", **prefix} or scopes["guard"] != {"kind": "guard", **guard}):
        return row
    if (first != full["start"] or first != prefix["start"] or prefix["end"] != metric["start"]
            or full["end"] != metric["end"] or full["end"] != operator["start"]
            or _explicit_time(prefix["source"], full["source"])
            or not complete_scalar_bridge(text, first, first + len(clause), operator, frame.parts["quantity"])):
        return row
    if _unresolved_named_source(clause) or not _exact_nominal(text, first, operator["start"], frame.quantity["unit"],
                                                           frame.parts, None, require_nominal_head=False):
        return row
    roles = {key: value for key, value in parts.items() if key != "time"}
    return {**row, "parts": {**roles, "metric": full}, "scopes": [scopes["guard"]]}


def _assumed_owner(text, row, frame, clauses):
    if len(clauses) != 1 or row["kind"] != "none" or frame.scope != "hypothetical":
        return row
    [(clause, first)] = clauses
    intro = _ASSUMPTION.match(clause)
    if intro is None:
        return row
    body = clause[intro.end():]
    if (not body or body[0] in _SUBJECT_OPENERS + "给" or _GUARD_OPENERS.match(body) or _CONDITION.match(body)
            or _EXISTENTIAL_HEAD.match(body) or _HYPOTHESIS.search(body) or _ASSERTION_ACT.search(body)
            or _unresolved_named_source(body)):
        return row
    parts = row["parts"]
    if any(role in parts for role in ("reference", "speaker", "owner", "negation", "guard", "time")):
        return row
    if any(scope["kind"] != "hypothesis" for scope in row["scopes"]):
        return row
    operator = frame.parts.get("operator")
    if (not operator or operator != parts.get("operator") or not parts.get("subject")
            or text[operator["end"]:frame.parts["quantity"]["start"]].strip()):
        return row
    nominal = _exact_nominal(text, first + intro.end(), operator["start"], frame.quantity["unit"],
                             {key: part for key, part in frame.parts.items() if key != "subject"}, None,
                             require_nominal_head=False)
    if (nominal is None or "subject" not in nominal or nominal["metric"] != parts.get("metric")
            or parts["subject"]["end"] != nominal["subject"]["end"] or nominal["subject"]["start"] < row["start"]):
        return row
    start, end = intro.span("scope")
    return {**row, "parts": {**parts, **nominal},
            "scopes": [{"kind": "hypothesis", **_anchor(text, first + start, first + end)}]}


def reconcile_nominal_boundaries(text, rows, frames):
    if len(rows) != 1 or any(char in text for char in "？?"):
        return rows
    [row] = rows
    frame = frames.get(_quantity_span(row))
    if frame is None or frame.quantity["kind"] != "scalar" or row["reading"] not in {"conditional", "hypothetical"}:
        return rows
    clauses = single_sentence_clauses(text)
    reconcile = _closed_metric if row["reading"] == "conditional" else _assumed_owner
    return [reconcile(text, row, frame, clauses)]
