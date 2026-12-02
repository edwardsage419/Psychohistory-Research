"""Source-grounded outlet observations with no authority to confirm a claim."""

from decimal import Decimal
from hashlib import sha256
import re

from .decision_language import _COUNT, _GUARD_OPENERS, _SENTENCE_ENDS, _SUFFIX_GUARD, _parts, _qualified_number, _unquoted_boundaries
from .decision_semantics import REPORTING_CUES, external_attribution, source_anchor


_LOCATION = r"家里|厨房|办公室|客厅|书房|前台"
_FREE = r"空闲插座|可用插座|空插座"
_TOTAL = r"插座总数|插座总量"
OUTLET_COUNT_NAME = re.compile(rf"(?:{_FREE}|插座)(?:数量|数)|{_TOTAL}")
_COUNT_LABEL = re.compile(
    rf"(?:(?P<location>{_LOCATION})的?)?(?P<metric>{OUTLET_COUNT_NAME.pattern})"
    rf"(?P<cue>刚核实是|刚核实为|改为|改成|为|是)\s*(?P<number>{_COUNT})个"
)
_OBSERVATION = re.compile(
    rf"(?P<location>{_LOCATION})?(?P<quantifier>一共有|一共|只有|有)\s*(?P<number>{_COUNT})个"
    rf"(?P<metric>{_FREE}|插座)"
)
_REPORT = re.compile(r"^(?:(?:物业|店员|小林|客服|经理)(?:说|称|表示)|(?:据说|据称|听说))")
_POSTPOSED_REPORT = re.compile(
    rf"(?:这是|这话是|这条插座(?:数量)?更正是)\s*(?P<speaker>[\u4e00-\u9fff]{{1,8}}?)"
    rf"\s*(?:{'|'.join(sorted(REPORTING_CUES))})的"
)
_SELF_SPEAKERS = {"我", "本人", "我本人", "我自己"}
_NOTICE = re.compile(r"(?:之前那个数字|之前的(?P<old>.+)|原来那个数字)(?:不准|有误)")
_NOTICE_VALUE = re.compile(rf"(?P<number>{_COUNT})个")
_NEIGHBOR = re.compile(r"[ \t]*[，,][ \t]*")
_PRESENTED_CONTEXT = re.compile(
    r"假设|假定|设想|举例|比如|例如|示例|演示|练习|模拟(?:对话|场景)|写道|引用|转述|传言|传闻|可能|也许|"
    r"统计|范围|的时候|情况下|情形下|待核实|待确认|未经|未证实|不确定"
)
_CHOICES = re.compile(r"或者|或是|还是")
_OWN_ACCESS_GOAL = re.compile(
    rf"(?:我们|我|本人)(?:{_COUNT}个?人)?(?:都|各自)?(?:得|必须|需要)"
    r"(?:能用|能进入|能参加|使用|进入|参加|到达)[\u4e00-\u9fff]{1,20}"
)
_INVENTORY_FIELD = re.compile(r"(?P<free>空闲|空|可用|闲置|空余|空置)?(?:电源)?插座(?P<count>总数|总量|数量|个数|数目|数)")
_HOME_LOCATIONS = {"家里", "家中", "我家", "我家里", "我们家", "我们家里", "自己家", "自己家里", "住所"}
OUTLET_INVENTORY_FIELDS = {"FREE": "open_quantity:空插座数量", "TOTAL": "open_quantity:插座总数"}


def is_whole_item_count(quantity):
    if quantity["kind"] != "scalar" or quantity["unit"] != "item":
        return False
    number = Decimal(quantity["lower"])
    return number >= 0 and number == number.to_integral_value()


def _reported(clause):
    if _REPORT.match(clause):
        return True
    attribution = external_attribution(clause)
    return attribution is not None and attribution.start() == 0 and attribution["cue"] in REPORTING_CUES


def _postposed_report(clause):
    match = _POSTPOSED_REPORT.fullmatch(clause)
    return match is not None and match["speaker"] not in _SELF_SPEAKERS


def _standalone_only_count(sentence):
    return sentence.startswith("只有") and _OBSERVATION.fullmatch(sentence) is not None


def _asserted_sources(text, digest):
    spans, notices = {}, []
    preceding_dependency = False
    sentences = list(_parts(text, _SENTENCE_ENDS, protect_groups=True))
    for index, (sentence, start) in enumerate(sentences):
        next_delimiter = text[start + len(sentence):].lstrip(" \t\r")[:1]
        clauses = list(_parts(sentence, "，,", protect_groups=True))
        only_count = _standalone_only_count(sentence)
        guarded = not only_count and any(_GUARD_OPENERS.match(clause) or _SUFFIX_GUARD.fullmatch(clause)
                                         for clause, _ in clauses)
        next_sentence = sentences[index + 1][0] if index + 1 < len(sentences) else ""
        dependent = (preceding_dependency or guarded or next_delimiter in {"？", "?"}
                     or _SUFFIX_GUARD.fullmatch(next_sentence) or _postposed_report(next_sentence)
                     or any(_postposed_report(clause) for clause, _ in clauses)
                     or only_count and re.match(r"才|方可|方能", next_sentence))
        for clause, offset in clauses:
            dependent = dependent or _reported(clause)
            if dependent:
                continue
            position = start + offset
            spans[(position, position + len(clause))] = only_count
            if match := _NOTICE.fullmatch(clause):
                notices.append((source_anchor(clause, position, digest), match["old"]))
        preceding_dependency = (len(clauses) == 1 and next_delimiter in {"；", ";", "\n"}
                                and bool(guarded or _reported(sentence)))
    return spans, notices


def _outlet_candidate(frame, text, digest, spans):
    span = frame["span"]
    start, end = span["start"], span["end"]
    source = frame["source"]
    if (start, end) not in spans or source != text[start:end]:
        return None
    if frame["epistemic"] != "ASSERTED" or frame["actor"] or frame["guard"]:
        return None
    match = _COUNT_LABEL.fullmatch(source) or _OBSERVATION.fullmatch(source)
    if not match:
        return None
    scope = frame["scope"]
    words = match.groupdict()
    cue = words.get("cue")
    if scope and not (scope == "revision" and cue in {"改为", "改成"}
                      or scope == "conditional" and spans[start, end]):
        return None
    prop, quantity = frame.get("property"), frame.get("quantity_expression")
    if not prop or prop["name"]["source"] != "插座" or not quantity or not is_whole_item_count(quantity):
        return None
    value = _qualified_number(match["number"])
    if value is None or value != quantity["lower"]:
        return None

    metric = match["metric"]
    if metric.startswith(("空", "可用")):
        availability, group = "FREE", "metric"
    elif metric in {"插座总数", "插座总量"}:
        availability, group = "TOTAL", "metric"
    elif words.get("quantifier", "").startswith("一共"):
        availability, group = "TOTAL", "quantifier"
    else:
        availability = group = None
    location = match["location"]
    return {
        "anchor": source_anchor(source, start, digest), "location": location, "availability": availability,
        "location_anchor": source_anchor(location, start + match.start("location"), digest) if location else None,
        "availability_anchor": source_anchor(match[group], start + match.start(group), digest) if group else None,
        "property": prop["name"], "quantity": quantity["anchor"], "value": value, "unit": "item", "cue": cue,
        "authority": "NONE",
    }


def _link_revision(text, raw, current, notices, previous):
    old_raw = previous["raw_turn"]
    if (old_raw["session_instance"] != raw["session_instance"]
            or old_raw["authority_generation"] != raw["authority_generation"]
            or old_raw["revision"] >= raw["revision"]):
        return None
    notice = None
    old_value = None
    if notices:
        [(notice, old_text)] = notices
        if not _NEIGHBOR.fullmatch(text[current["anchor"]["span"]["end"]:notice["span"]["start"]]):
            return None
        if old_text is not None:
            explicit = _NOTICE_VALUE.fullmatch(old_text)
            old_value = _qualified_number(explicit["number"]) if explicit else None
            if old_value is None:
                return None
    elif current["cue"] not in {"改为", "改成"}:
        return None

    dimensions = ("location", "availability")
    possible = [old for old in previous["outlet_count_candidates"] if old["cue"] not in {"改为", "改成"}
                and all(not old[key] or not current[key] or old[key] == current[key] for key in dimensions)]
    if len(possible) != 1:
        return None
    [prior] = possible
    if prior["value"] == current["value"] or old_value is not None and old_value != prior["value"]:
        return None
    exact = all(prior[key] and prior[key] == current[key] for key in dimensions)
    if not exact and (not notice or not all(prior[key] or current[key] for key in dimensions)):
        return None
    return {
        "outcome": "EXACT_SCOPE_REVISION" if exact else "PRIOR_SCOPE_REVIEW", "prior": prior, "current": current,
        "revision_notice": notice, "prior_revision": old_raw["revision"], "source_revision": raw["revision"],
        "authority": "NONE",
    }


def _independent_inventory_prefix(text, end, turn, candidate, option_labels):
    independent = {(item["span"]["start"], item["span"]["end"]) for item in turn.get("obligations", ())
                   if item["hard"] and not any(item.get(key) for key in ("condition", "reference", "attribution", "repair"))
                   and (item["status"] != "UNKNOWN" and item["matches"] or _OWN_ACCESS_GOAL.fullmatch(item["source"]))}
    independent.update((item["anchor"]["span"]["start"], item["anchor"]["span"]["end"])
                       for item in turn.get("outlet_count_candidates", ())
                       if (item["location"], item["availability"]) != (candidate["location"], candidate["availability"]))
    for sentence, offset in _parts(text[:end], _SENTENCE_ENDS, protect_groups=True):
        for clause, relative in _parts(sentence, "，,", protect_groups=True):
            start = offset + relative
            if (start, start + len(clause)) in independent:
                continue
            choices = [label.strip() for label in _CHOICES.split(clause)]
            if len(choices) < 2 or not all(label in option_labels for label in choices):
                return False
    return True


def outlet_source(text, turn, candidate, *, correction=False, notice=None, option_labels=()):
    """Recover the complete count statement and verify all recorded source pieces."""
    raw = turn["raw_turn"]
    digest = raw["raw_sha256"]
    if sha256(text.encode()).hexdigest() != digest:
        return None
    for anchor in (candidate["anchor"], candidate["quantity"], candidate["location_anchor"],
                   candidate["availability_anchor"], notice):
        if anchor is not None:
            start, end = anchor["span"]["start"], anchor["span"]["end"]
            if not 0 <= start < end <= len(text) or source_anchor(text[start:end], start, digest) != anchor:
                return None
    start = candidate["anchor"]["span"]["start"]
    end = (notice or candidate["anchor"])["span"]["end"]
    if (not 0 < end - start <= 400 or text[end:].strip(" \t\r\n。.!！") or correction and text[:start].strip()
            or _unquoted_boundaries(text)[start:end] != text[start:end]
            or _PRESENTED_CONTEXT.search(text, 0, start)):
        return None
    if not correction and not _independent_inventory_prefix(text, start, turn, candidate, option_labels):
        return None
    return {"revision": raw["revision"], "raw_sha256": digest, "anchor": source_anchor(text[start:end], start, digest)}


def outlet_field_scope(field):
    label = field.removeprefix("open_quantity:")
    if field == label or not (match := _INVENTORY_FIELD.fullmatch(label)):
        return None
    if match["free"]:
        return "FREE"
    return "TOTAL" if match["count"].startswith("总") else "UNCLASSIFIED"


def same_outlet_location(left, right):
    return left == right or left in _HOME_LOCATIONS and right in _HOME_LOCATIONS


def outlet_count_semantics(text, turn, *, previous=None):
    """Return descriptive outlet candidates and, when grounded, their revision receipt."""
    raw = turn["raw_turn"]
    digest = raw["raw_sha256"]
    spans, notices = _asserted_sources(text, digest)
    candidates = [candidate for frame in turn.get("frames", ())
                  if (candidate := _outlet_candidate(frame, text, digest, spans))]
    result = {"outlet_count_candidates": candidates} if candidates else {}
    if previous and previous.get("outlet_count_candidates") and len(candidates) == 1 and len(notices) <= 1:
        if revision := _link_revision(text, raw, candidates[0], notices, previous):
            result["outlet_count_revision"] = revision
    return result
