"""Ground civil-month observations of days with a late arrival and their corrections."""

from calendar import monthrange
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
import re

from .decision_language import _COUNT, _GUARD_OPENERS, _SENTENCE_ENDS, _SUFFIX_GUARD, _parts, _qualified_number
from .decision_route_scope import _POSTPOSED_REPORT, _is_report
from .decision_semantics import REPORTING_CUES, external_attribution, source_anchor


_MODES = {
    "骑车上班": "BICYCLE", "骑自行车上班": "BICYCLE", "坐公交上班": "BUS", "乘公交上班": "BUS",
    "坐地铁上班": "SUBWAY", "步行上班": "WALK", "开车上班": "CAR",
}
_MODE = rf"(?P<mode>{'|'.join(_MODES)})"
RELATIVE_TARDINESS_MONTHS = {"上个月", "上月", "本月", "这个月"}
_MONTH = rf"(?P<period>上个月|上月|本月|这个月|[0-9０-９]{{4}}年{_COUNT}月)"
_SELECTED = re.compile(rf"{_MONTH}(?:我)?(?:实际)?(?:选择了|采用了|一直)?{_MODE}")
_NEW_MODE = re.compile(rf"(?:(?:我)?(?:选择了|采用了|改成|改为))?{_MODE}")
_NOTICE = re.compile(
    rf"(?:记录更正一下|更正一下记录|更正记录|(?:纠正|更正){_MONTH}{_MODE}的(?:实际)?记录)"
)
_DAYS = re.compile(rf"(?:(?:我)?实际(?:是|有)?|有|共有|一共|总共)?(?P<number>{_COUNT})天(?:出现|发生)?迟到")
_LABELLED_DAYS = re.compile(rf"(?:实际)?迟到天数(?:为|是|有)\s*(?P<number>{_COUNT})天")
_DURATION = re.compile(rf"(?:(?:我)?实际(?:是|有)?)?迟到(?:了)?(?P<number>{_COUNT})(?P<unit>天|小时|分钟)")
_OCCURRENCES = re.compile(rf"(?:(?:我)?实际(?:是|有)?|有)?(?P<number>{_COUNT})次迟到")
_POSTPOSED_OCCURRENCES = re.compile(rf"(?:(?:我)?实际(?:是|有)?)?迟到(?:了)?(?P<number>{_COUNT})次")
_QUESTION = re.compile(r"(?:对吗|是吗|吗|么|吧)$")
_UNKNOWN_ALTERNATIVE = re.compile(r"(?:会怎样|的情况)(?:我不知道|我不清楚)")
_RELAY_HEADER = re.compile(r"(?P<speaker>[\u4e00-\u9fffA-Za-z]{1,12}?)(?:说(?!明)|表示|称|转述)[：:]?")
_NAMED_RELAY = re.compile(
    r"(?:这条|那条)(?:(?:迟到天数|记录)更正|迟到记录)是\s*"
    r"(?P<speaker>[^，,。！？!?；;\r\n]{1,12}?)\s*(?P<cue>说|称|转述|表示)的"
)
_UNVERIFIED = re.compile(r"(?:但|不过)?(?:尚未|仍未|还未|还没|没|没有|无法|不能)(?:核实|确认)(?:过)?")
_HYPOTHESIS = re.compile(
    r"(?:但|不过)?(?:(?:这(?:个)?|以上)(?:只是|仅是|是)|只是)(?:个)?(?:估计|猜测|假设|示例|传闻)|仅供举例|例如|举例|作为示例"
)
_PARTIAL_MONTH = re.compile(
    rf"(?:但|不过)?(?:(?:只|仅)(?:统计|包含|算了?)|(?:这|以上)?只是)(?:本月|当月)?"
    rf"(?:上半月|下半月|前半月|后半月|第{_COUNT}周)(?:的)?(?:数据|记录)?"
)
_NOT_SELF_REPORT = re.compile(r"(?:但|不过)?(?:这|以上)?(?:并)?不是(?:我|我自己|本人)的(?:数据|记录|经历)")
_CIVIL_MONTH = re.compile(r"[0-9０-９]{1,2}|[一二三四五六七八九]|十[一二]?")
_WEAK_BOUNDARY = {"；", ";", "\n"}
_MEASURES = ((_DAYS, "LATE_DAYS"), (_LABELLED_DAYS, "LATE_DAYS"), (_DURATION, "LATE_DURATION"),
             (_OCCURRENCES, "LATE_OCCURRENCES"), (_POSTPOSED_OCCURRENCES, "LATE_OCCURRENCES"))
_DURATION_UNITS = {"天": "day", "小时": "hour", "分钟": "minute"}
_MODE_LABELS = {mode: next(label for label, key in _MODES.items() if key == mode) for mode in set(_MODES.values())}
TARDINESS_FIELD = "open_quantity:迟到天数"
_SUBJECT = re.compile(rf"(?P<month>[0-9]{{4}}-(?:0[1-9]|1[0-2]))(?:{'|'.join(sorted(_MODE_LABELS.values()))})")


def tardiness_subject(month, mode):
    return month + _MODE_LABELS[mode]


def complete_tardiness_source(text, start, end, turn, *, original=None):
    """Require complete sentences and explicit independence for surrounding claims."""
    sentences = {(offset, offset + len(sentence)): sentence for sentence, offset in
                 _parts(text, _SENTENCE_ENDS, protect_groups=True)}
    if sentences.pop((start, end), None) is None:
        return False
    if not sentences:
        return True
    if original is None:
        return False
    identity = original["month"], original["mode"]
    other_sources = {(other["period"]["span"]["start"], other["observation"]["span"]["end"])
                     for other in turn.get("historical_tardiness_observations", ())
                     if (other["month"], other["mode"]) != identity}
    other_sources.update((item["span"]["start"], item["span"]["end"]) for item in turn.get("obligations", ())
                         if item.get("hard") and item.get("matches") and not (item.get("condition") or item.get("attribution")
                                                                             or item.get("reference")))
    # The historical-budget parser has independently matched the complete sentence.
    other_sources.update((item["start"], item["end"]) for item in turn.get("scoped_budget_spans", ()))
    alternatives = {form for label, mode in _MODES.items() if mode != original["mode"]
                    for form in (label, label.removesuffix("上班"))}
    return all(span in other_sources or any(sentence.startswith(subject)
                                            and _UNKNOWN_ALTERNATIVE.fullmatch(sentence, len(subject))
                                            for subject in alternatives) for span, sentence in sentences.items())


def named_tardiness_month(field, subject):
    if field == TARDINESS_FIELD and (match := _SUBJECT.fullmatch(subject)):
        return match["month"]
    return None


def calendar_tardiness_days(month, value, unit):
    year, number = map(int, month.split("-"))
    if not year or unit != "day":
        return False
    days = Decimal(value)
    return 0 <= days <= monthrange(year, number)[1] and days == days.to_integral_value()


@dataclass(frozen=True)
class _Clause:
    text: str
    start: int
    sentence: int
    scope: str


def _guard(text):
    return bool(_GUARD_OPENERS.match(text) or _SUFFIX_GUARD.fullmatch(text))


def _reported(text):
    if (match := external_attribution(text)) and match.start() == 0 and match["cue"] in REPORTING_CUES:
        return True
    header = _RELAY_HEADER.match(text)
    return bool(header and header["speaker"] not in {"我", "本人", "我本人", "我自己"})


def _dependent_suffix(text):
    return bool(_SUFFIX_GUARD.fullmatch(text) or _is_report(_POSTPOSED_REPORT.fullmatch(text))
                or _is_report(_NAMED_RELAY.fullmatch(text)) or _UNVERIFIED.fullmatch(text) or _HYPOTHESIS.fullmatch(text)
                or _PARTIAL_MONTH.fullmatch(text) or _NOT_SELF_REPORT.fullmatch(text))


def _clauses(text):
    sentences = [(list(_parts(sentence, "，,", protect_groups=True)), start,
                  text[start + len(sentence):].lstrip(" \t\r")[:1])
                 for sentence, start in _parts(text, _SENTENCE_ENDS, protect_groups=True)]
    carried = False
    for index, (clauses, start, delimiter) in enumerate(sentences):
        following = sentences[index + 1][0] if index + 1 < len(sentences) else ()
        inherited = carried
        for position, (clause, offset) in enumerate(clauses):
            next_clause = clauses[position + 1][0] if position + 1 < len(clauses) else ""
            if not next_clause and following and (delimiter in _WEAK_BOUNDARY or _dependent_suffix(following[0][0])):
                next_clause = following[0][0]
            trailing_guard = position == len(clauses) - 1 and delimiter in _WEAK_BOUNDARY and _guard(next_clause)
            qualifier = _guard(clause) or _reported(clause) or _dependent_suffix(clause)
            dependent = inherited or trailing_guard or _dependent_suffix(next_clause) or qualifier
            question = bool(_QUESTION.search(clause) or _QUESTION.fullmatch(next_clause)
                            or delimiter in {"？", "?"} and position == len(clauses) - 1)
            scope = "QUESTION" if question else "DEPENDENT" if dependent else "ASSERTED"
            yield _Clause(clause, start + offset, index, scope)
            inherited = inherited or qualifier
        carried = inherited and delimiter in _WEAK_BOUNDARY


def tardiness_month(token, today):
    if token in {"本月", "这个月"}:
        return today.replace(day=1)
    if token in {"上个月", "上月"}:
        if today.month > 1:
            return date(today.year, today.month - 1, 1)
        return date(today.year - 1, 12, 1) if today.year > 1 else None
    year, raw_month = token[:-1].split("年")
    if not _CIVIL_MONTH.fullmatch(raw_month):
        return None
    value = _qualified_number(raw_month)
    if value in {str(month) for month in range(1, 13)} and int(year):
        return date(int(year), int(value), 1)
    return None


def _anchor(match, name, clause, raw):
    return source_anchor(match[name], clause.start + match.start(name), raw["raw_sha256"])


def _identity(match, clause, raw, today):
    if not match["period"]:
        return {"month": None, "mode": None, "period": None, "selected_mode": None}
    period = tardiness_month(match["period"], today)
    return {"month": period.isoformat()[:7] if period else None, "mode": _MODES[match["mode"]],
            "period": _anchor(match, "period", clause, raw), "selected_mode": _anchor(match, "mode", clause, raw)}


def _quantity(clause, raw):
    question = _QUESTION.search(clause.text)
    statement = clause.text[:question.start()] if question else clause.text
    for pattern, measure in _MEASURES:
        if match := pattern.fullmatch(statement):
            unit = _DURATION_UNITS[match["unit"]] if measure == "LATE_DURATION" else (
                "day" if measure == "LATE_DAYS" else "occurrence"
            )
            return {"observation": source_anchor(clause.text, clause.start, raw["raw_sha256"]),
                    "amount": _anchor(match, "number", clause, raw), "value": _qualified_number(match["number"]),
                    "measure": measure, "unit": unit, "scope": clause.scope,
                    "source_revision": raw["revision"], "authority": "NONE"}
    return None


def _valid_days(item, today):
    if item["value"] is None:
        return False
    value = Decimal(item["value"])
    limit = 31
    if item["month"]:
        year, month = map(int, item["month"].split("-"))
        if (year, month) > (today.year, today.month):
            return False
        limit = today.day if (year, month) == (today.year, today.month) else monthrange(year, month)[1]
    return 0 <= value <= limit and value == value.to_integral_value()


def _predecessors(previous, raw, active_claim_ids):
    if previous is None:
        return ()
    prior = previous["raw_turn"]
    if (prior["session_instance"] != raw["session_instance"] or prior["authority_generation"] != raw["authority_generation"]
            or prior["turn_index"] + 1 != raw["turn_index"] or prior["revision"] >= raw["revision"]):
        return ()
    observations = tuple(previous.get("historical_tardiness_observations", ()))
    committed = previous.get("confirmed_tardiness_correction")
    if committed and committed["claim_id"] in active_claim_ids:
        return (*observations, committed["observation"])
    return observations


def tardiness_confirmation_candidates(turn):
    candidates = [(item, None, None) for item in turn.get("historical_tardiness_observations", ())]
    correction = turn.get("historical_tardiness_revision")
    if correction and correction["outcome"] in {"EXACT_SCOPE_REVISION", "PRIOR_SCOPE_REVIEW"}:
        current, prior = correction["current"], correction["prior"]
        candidates.append((current, prior, correction["notice"]))
        if "scope_source_revision" not in prior:
            candidates.append((prior, None, None))
    selections = {}
    for item, prior, notice in candidates:
        key = (item["observation"]["id"], item["source_revision"])
        selections.setdefault(key, []).append((item, prior, notice))
    return {key: entries[0] for key, entries in selections.items() if len(entries) == 1}


def _stated_commute_scopes(sources, today):
    scopes = set()
    for clause in sources:
        if clause.scope != "ASSERTED":
            continue
        if match := _SELECTED.fullmatch(clause.text):
            month = tardiness_month(match["period"], today)
            scopes.add((_MODES[match["mode"]], month.isoformat()[:7] if month else None))
        elif match := _NEW_MODE.fullmatch(clause.text):
            scopes.add((_MODES[match["mode"]], None))
    return scopes


def _revision(notice, current, predecessors, raw, today, stated_scopes):
    matches = list(predecessors)
    if current["period"]:
        matches = [item for item in matches if (item["month"], item["mode"]) == (current["month"], current["mode"])]
    prior = None
    if current["scope"] != "ASSERTED":
        outcome = "SOURCE_REVIEW"
    elif current["measure"] != "LATE_DAYS":
        outcome = "MEASURE_MISMATCH"
    elif current["period"] and (not current["month"] or current["month"] > today.isoformat()[:7]):
        outcome = "INVALID_PERIOD"
    elif not _valid_days(current, today):
        outcome = "INVALID_DAY_COUNT"
    elif len(matches) != 1:
        outcome = "AMBIGUOUS_PRIOR" if matches else "NO_EXACT_PRIOR"
    elif not current["period"] and any(mode != matches[0]["mode"] or month and month != matches[0]["month"]
                                       for mode, month in stated_scopes):
        outcome = "CONFLICTING_CURRENT_SCOPE"
    elif not _valid_days({**current, "month": matches[0]["month"]}, today):
        outcome = "INVALID_DAY_COUNT"
    else:
        [prior] = matches
        outcome = "EXACT_SCOPE_REVISION" if current["period"] else "PRIOR_SCOPE_REVIEW"
    return {"outcome": outcome, "notice": notice, "prior": prior, "current": current,
            "source_revision": raw["revision"], "authority": "NONE"}


def _competing_measure(sources, index, raw):
    for clause in sources[index + 1:]:
        if _SELECTED.fullmatch(clause.text) or _NOTICE.fullmatch(clause.text):
            break
        if _quantity(clause, raw):
            return True
        if clause.sentence != sources[index].sentence:
            break
    return False


def tardiness_semantics(text, raw, today, *, previous=None, active_claim_ids=()):
    """Keep sourced history available for review without producing executable claims."""
    observations, revisions = [], []
    revision_notices = 0
    sources = list(_clauses(text))
    predecessors = _predecessors(previous, raw, active_claim_ids)
    stated_scopes = _stated_commute_scopes(sources, today)
    for index, head in enumerate(sources[:-1]):
        notice_match = _NOTICE.fullmatch(head.text)
        selection = _SELECTED.fullmatch(head.text)
        if not (selection or notice_match):
            continue
        if selection and index and _NOTICE.fullmatch(sources[index - 1].text):
            continue
        scope_head = head
        measured_index = index + 1
        if notice_match and not notice_match["period"]:
            if stated := _SELECTED.fullmatch(sources[measured_index].text):
                scope_head = sources[measured_index]
                selection = stated
                measured_index += 1
            elif index and sources[index - 1].sentence == head.sentence:
                leading = sources[index - 1]
                if stated := _SELECTED.fullmatch(leading.text):
                    scope_head = leading
                    selection = stated
        if measured_index >= len(sources):
            continue
        measured = sources[measured_index]
        if notice_match and "迟到" in measured.text:
            revision_notices += 1
        if (scope_head.sentence != measured.sentence or not (quantity := _quantity(measured, raw))
                or _competing_measure(sources, measured_index, raw)):
            continue
        identity = _identity(selection or notice_match, scope_head, raw, today)
        if notice_match:
            current = {**quantity, **identity}
            for item in (head, scope_head):
                if current["scope"] == "ASSERTED" and item.scope != "ASSERTED":
                    current["scope"] = item.scope
            notice = source_anchor(head.text, head.start, raw["raw_sha256"])
            revisions.append(_revision(notice, current, predecessors, raw, today, stated_scopes))
        else:
            report = {**quantity, **identity}
            if (report["month"] and report["measure"] == "LATE_DAYS" and head.scope == measured.scope == "ASSERTED"
                    and _valid_days(report, today)):
                observations.append(report)
    answer = {"historical_tardiness_observations": observations} if observations else {}
    if len(revisions) == revision_notices == 1:
        answer["historical_tardiness_revision"] = revisions[0]
    return answer
