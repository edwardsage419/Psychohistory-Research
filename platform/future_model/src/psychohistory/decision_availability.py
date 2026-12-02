"""Compose a current resource pool from possession, quantity and calendar roles."""

from calendar import monthrange
from datetime import timedelta
import re

from .decision_semantics import source_anchor


_OWNER = re.compile(r"本人|我")
_EXCLUSIVE = re.compile(r"(?:只|仅)(?:有|剩(?:余|下)?|余)\s*$")
_DEMAND = re.compile(r"(?:需用|需要|要用|用掉|消耗)\s*$")
_CONNECTORS = re.compile(r"(?:\s|手里|手头|手边|还|仍|可用的)*")
_DISCOURSE_REFERENCE = ("这", "那", "以上", "上述", "前述", "上文", "下文")
_EVIDENCE_QUALIFIERS = ("引用", "转述", "说法", "例子", "示例", "估计", "推测", "猜测", "不对", "不确定", "未核实", "有误")
_SHORT_DOUBT = {"不一定", "不对", "未核实", "未必", "不确定", "不准"}
_LOCATE_AGAIN = ("其实", "实际", "原来", "更正")
_CONDITION_END = ("的情况下", "的情形下", "的前提下")
_RESOURCE_WORDS = {
    "day": re.compile(r"护理假|调休|年假|事假|假期|假"),
    "gram": re.compile(r"木料|纸张|羊毛|纸|砂石|肥料"),
}


def calendar_window(day, cycle):
    if cycle == "week":
        start = day - timedelta(days=day.weekday())
        return start, start + timedelta(days=7)
    start = day.replace(day=1)
    return start, start + timedelta(days=monthrange(start.year, start.month)[1])


def resource_field(resource, unit, horizon):
    return f"resource_pool:{resource}:{unit}:{horizon}"


def resource_unit_matches(resource, unit):
    words = _RESOURCE_WORDS.get(unit)
    return bool(words and words.fullmatch(resource))


def _resource_reading(text, offset, quantity, digest, subject):
    if not subject and quantity["kind"] != "scalar":
        return None
    words = _RESOURCE_WORDS.get(quantity["unit"])
    period = quantity.get("period_scope") or {}
    if words is None or (period.get("kind"), period.get("count"), period.get("direction")) != (
        "CALENDAR_WINDOW", 1, "current",
    ):
        return None
    value = quantity["anchor"]["span"]
    value_start, value_end = value["start"] - offset, value["end"] - offset
    head = text[:value_start]
    predicate = (_DEMAND if subject else _EXCLUSIVE).search(head)
    if predicate is None:
        return None
    owner_pattern = re.compile(rf"^{re.escape(subject)}") if subject else _OWNER
    owners = list(owner_pattern.finditer(head, 0, predicate.start()))
    resources = [*words.finditer(head, 0, predicate.start()), *words.finditer(text, value_end)]
    if len(owners) != 1 or len(resources) != 1:
        return None
    [owner], [resource] = owners, resources
    calendar = period["anchor"]["span"]
    roles = sorted((owner.span(), resource.span(), predicate.span(), (value_start, value_end),
                    (calendar["start"] - offset, calendar["end"] - offset)))
    end = 0
    for start, stop in roles:
        if not end <= start < stop <= len(text):
            return None
        gap = text[end:start]
        if subject and end == owner.end():
            gap = gap.lstrip().removeprefix("：").removeprefix(":")
        if gap.strip() and (end >= predicate.end() or not _CONNECTORS.fullmatch(gap)):
            return None
        end = stop
    if text[end:].strip():
        return None
    return {
        "owner": source_anchor(owner[0], offset + owner.start(), digest),
        "resource": source_anchor(resource[0], offset + resource.start(), digest),
        "predicate": source_anchor(predicate[0].rstrip(), offset + predicate.start(), digest),
        "amount": quantity, "period": period, "authority": "NONE",
        **({} if subject else {"operator": "<="}),
    }


def _referential_qualifier(text):
    return text.startswith(_DISCOURSE_REFERENCE) and any(word in text for word in _EVIDENCE_QUALIFIERS)


def bind_resource_availability(frames, sentences, digest):
    """Use complete asserted sentences, with neighboring qualification left unresolved."""
    from .decision_cognition import dependent_source_qualifier, leading_source_qualifier
    from .decision_language import _CALENDAR_PERIOD, _NESTED_GUARD, _SUFFIX_GUARD
    from .decision_relational_predicates import _REPORT_HEADER, _REPORT_OWNERSHIP

    independent = {(start, start + len(source)): index for index, (source, start, alternative) in enumerate(sentences)
                   if alternative is None}
    for frame in frames:
        subject = frame["subject"]
        if frame["epistemic"] != "ASSERTED" or frame["scope"] or frame["guard"] or subject and frame["ambiguous_subject"]:
            continue
        start, end = frame["span"]["start"], frame["span"]["end"]
        index = independent.get((start, end))
        quantity = frame.get("quantity_expression")
        if index is None or not quantity:
            continue
        availability = _resource_reading(frame["source"], start, quantity, digest, subject)
        if availability is None:
            continue
        period = availability["period"]
        if period["anchor"]["source"].startswith("这") and (index or period["cycle"] not in {"week", "month"}):
            continue
        prior = sentences[index - 1][0] if index else ""
        following = sentences[index + 1][0] if index + 1 < len(sentences) else ""
        if any(_NESTED_GUARD.fullmatch(text) or _SUFFIX_GUARD.fullmatch(text) or text.endswith(_CONDITION_END)
               for text in (prior, following)):
            continue
        if (leading_source_qualifier(prior) or _REPORT_HEADER.fullmatch(prior) or _referential_qualifier(prior)
                or dependent_source_qualifier(following) or _REPORT_OWNERSHIP.fullmatch(following)
                or _referential_qualifier(following) or following in _SHORT_DOUBT
                or following.startswith(_LOCATE_AGAIN) and _CALENDAR_PERIOD.search(following)):
            continue
        frame["resource_demand" if subject else "availability"] = availability
