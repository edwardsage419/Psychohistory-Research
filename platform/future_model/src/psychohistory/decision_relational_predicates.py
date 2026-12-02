"""Compose quantity predicates with the whole speech act and its raw roles."""

from decimal import Decimal
import re

from .decision_cognition import _RESPONSE_MOOD, dependent_source_qualifier, leading_source_qualifier
from .decision_comparison_composition import _ATTRIBUTIVE_PREDICATE
from .decision_language import _COUNT, _SENTENCE_ENDS, _SUFFIX_GUARD, _parts, _qualified_number, _unquoted_boundaries
from .decision_sequence_language import _anchor
from .decision_structured_language import _ESTIMATE, _HARD_MODAL, _REF, _REPORT, _UNKNOWN


_DIRECT = {"direct", "conditional"}
_OPTATIVE = re.compile(
    r"(?<![不没未非别])(?:(?:如果|若是|若|要是|倘若|假如|如)\s*)?(?:能够|能|可以|可)\s*"
    r"(?:保持|维持|达到|做到|控制在|落在|变成|缩短到|延长到|有)\s*$"
)
_DESIRABILITY = re.compile(
    r"\s*(?:就|会|也|才)?\s*(?:更|比较)(?:合意|称心|合适|理想|适合|妥当|方便|顺手|好)\s*$"
)
_HALF_BASE = re.compile(rf"(?P<count>{_COUNT})(?:千米|公里|米|公斤|千克|克|升)")
_REPORT_HEADER = re.compile(r"[^，,。！？：:；;]{1,28}(?:回复|答复|回信|讲|写着|写道|说过|传达|反馈)[：:]?")
_INLINE_REPORT = re.compile(
    r"^(?:(?:我|他|她|我们|他们|她们)|[\u4e00-\u9fff]{1,16}?(?:人|员|方|组|团队|机构|公司|店))"
    r"(?:回复|答复|写着|写道|讲|回信|传达|反馈)"
)
_REPORT_OWNERSHIP = re.compile(r"[^，,。！？：:；;]{1,24}的(?:原话|说法|答复|转述|来信)")
_DOUBT_OR_DENIAL = re.compile(r"也许|似乎|恐怕|未必|不接受|不同意|不认为|不想|不愿|不希望|不要|否认|不是")
_SOURCE_TRAILING_CONNECTOR = re.compile(r"^(?:但|不过)?(?:还|仍|已经|尚且)?")
_NOMINAL_LOCATION = re.compile(r"(?:方案|版本|样本|模型|记录|报告|表格|配置)(?:之中|当中|中|里|内).+")
_POSTPOSED_PREFIX = re.compile(r"(?:现在|目前|实际|确实|最终)?\s*")
_POSTPOSED_EDIT = re.compile(
    r"\s*(?P<operator>(?:才|就)?是|为|為)\s*"
    r"(?:(?P<owner>[\w· -]{1,24}?)的\s*)?"
    r"(?P<marker>(?:更新|重新|再次|刚刚?|已经)?(?:修正|更正|订正|更改|校正|改定|修订)后的)\s*"
    r"(?P<nominal>[\w· -]{2,36})\s*$"
)


def _within(part, start, end):
    return start <= part["start"] < part["end"] <= end


def _with_complete_quantity(text, quantity, end):
    edge = quantity["end"]
    if _DESIRABILITY.fullmatch(text, edge, end):
        return quantity, edge
    if edge + 1 >= end or not _DESIRABILITY.fullmatch(text, edge + 1, end):
        return quantity, None
    if text[edge] == "人" and quantity["source"].endswith("个"):
        return _anchor(text, quantity["start"], edge + 1), edge + 1
    if text[edge] == "半" and (base := _HALF_BASE.fullmatch(quantity["source"])):
        number = _qualified_number(base["count"])
        if number is not None and Decimal(number) == Decimal(number).to_integral():
            return _anchor(text, quantity["start"], edge + 1), edge + 1
    return quantity, None


def _qualified_context(text, item, masked, predicate_start):
    start, end = item["start"], item["end"]
    if text[predicate_start:end] != masked[predicate_start:end]:
        return True
    earlier = list(_parts(text[:start], _SENTENCE_ENDS + ",，", protect_groups=True))
    later = next(_parts(text[end:], _SENTENCE_ENDS + ",，", protect_groups=True), None)
    prior = earlier[-1][0] if earlier else ""
    following = later[0] if later else ""
    unbound_restriction = _SUFFIX_GUARD.fullmatch(prior) and not any(node["kind"] == "guard" for node in item["scopes"])
    return bool(leading_source_qualifier(prior) or _REPORT_HEADER.fullmatch(prior)
                or _ATTRIBUTIVE_PREDICATE.match(prior) or _DOUBT_OR_DENIAL.fullmatch(prior)
                or unbound_restriction or dependent_source_qualifier(following)
                or _REPORT_HEADER.fullmatch(following) or _REPORT_OWNERSHIP.fullmatch(following))


def _preference(text, item, masked):
    parts = dict(item["parts"])
    quantity, tail = _with_complete_quantity(text, parts["quantity"], item["end"])
    start, end = item["start"], item["end"]
    if tail is None or item["kind"] not in {"none", "measurement", "preference"}:
        return None
    head = _OPTATIVE.search(text, start, quantity["start"])
    if not head or _qualified_context(text, item, masked, head.start()):
        return None
    before = text[start:head.start()]
    if (_HARD_MODAL.search(before) or _DOUBT_OR_DENIAL.search(before) or _ESTIMATE.search(before)
            or _UNKNOWN.search(before) or _ATTRIBUTIVE_PREDICATE.search(before) or _INLINE_REPORT.match(before)):
        return None
    reading = item["reading"]
    if reading == "reported" and "speaker" not in parts and (report := _REPORT.search(text, start, end)):
        if report.end("source") >= tail:
            reading = "conditional" if any(node["kind"] == "guard" for node in item["scopes"]) else "direct"
    if reading not in _DIRECT:
        return None
    metric = parts.get("metric")
    if not metric or metric["start"] >= head.start():
        return None
    metric_end = min(head.start(), metric["end"])
    metric_name = text[metric["start"]:metric_end].rstrip()
    if not metric_name:
        return None
    parts["metric"] = _anchor(text, metric["start"], metric["start"] + len(metric_name))
    def local_guard(part):
        return _within(part, head.start(), quantity["start"])

    local_guards = [node for node in item["scopes"] if node["kind"] == "guard" and local_guard(node)]
    scopes = [node for node in item["scopes"] if node not in local_guards]
    if (guard := parts.get("guard")) and local_guard(guard):
        parts.pop("guard")
    if reading == "conditional" and local_guards and not any(node["kind"] == "guard" for node in scopes):
        reading = "direct"
    for role in ("negation", "revision_marker", "revision_target"):
        if (part := parts.get(role)) and (_within(part, head.start(), quantity["start"]) or _within(part, tail, end)):
            parts.pop(role)
    parts["quantity"] = quantity
    parts["operator"] = _anchor(text, head.start(), len(text[:head.end()].rstrip()))
    evaluation = tail + len(text[tail:end]) - len(text[tail:end].lstrip())
    parts["modal"] = _anchor(text, evaluation, len(text[:end].rstrip()))
    return {**item, "parts": parts, "scopes": scopes, "reading": reading, "kind": "preference"}


def postposed_edit_predicate(text, start, end, value_start, value_end):
    """Recognize an operand before a corrective predicate and its nominal target."""
    if not _POSTPOSED_PREFIX.fullmatch(text, start, value_start):
        return None
    predicate = _POSTPOSED_EDIT.fullmatch(text, value_end, end)
    if predicate is None:
        return None
    nominal = predicate["nominal"].rstrip()
    if ("的" in nominal or _RESPONSE_MOOD.search(nominal) or _NOMINAL_LOCATION.search(nominal)
            or any(dependent_source_qualifier(_SOURCE_TRAILING_CONNECTOR.sub("", nominal[index:], count=1))
                   for index in range(len(nominal)))):
        return None
    return predicate


def _postposed_revision(text, item, masked):
    if item["reading"] not in _DIRECT or item["kind"] not in {"none", "measurement", "revision"}:
        return None
    parts = dict(item["parts"])
    quantity = parts["quantity"]
    predicate = postposed_edit_predicate(text, item["start"], item["end"], quantity["start"], quantity["end"])
    if predicate is None or _qualified_context(text, item, masked, quantity["start"]):
        return None
    nominal_start = predicate.start("nominal")
    nominal = predicate["nominal"].rstrip()
    nominal_end = nominal_start + len(nominal)
    for role in ("subject", "reference", "metric", "negation"):
        if (part := parts.get(role)) and _within(part, quantity["end"], item["end"]):
            parts.pop(role)
    if "negation" in parts or "subject" in parts or "metric" in parts:
        return None
    parts["operator"] = _anchor(text, *predicate.span("operator"))
    parts["revision_marker"] = _anchor(text, *predicate.span("marker"))
    parts["revision_target"] = _anchor(text, nominal_start, nominal_end)
    if owner := predicate["owner"]:
        role = "reference" if _REF.fullmatch(owner) else "subject"
        parts[role] = _anchor(text, *predicate.span("owner"))
    parts["metric"] = _anchor(text, nominal_start, nominal_end)
    return {**item, "kind": "revision", "parts": parts}


def compose_relational_predicates(text, candidates):
    masked = _unquoted_boundaries(text)
    result = []
    for item in candidates:
        if "civil_time" in item:
            result.append(item)
            continue
        result.append(_preference(text, item, masked) or _postposed_revision(text, item, masked) or item)
    return result
