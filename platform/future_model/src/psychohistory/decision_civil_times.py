"""Describe event clock readings without resolving a date or elapsed duration."""

from hashlib import sha256
import re

from .decision_cognition import attribution_head, dependent_duration_qualifier, leading_duration_qualifier
from .decision_language import (
    _AM, _CLOCK, _CLOCK_NON_TIME_PREFIX, _COUNT, _LEXICAL_DATE, _PM, _SUFFIX_GUARD,
    _colon_clock_matches, _lexical_candidates, _number, _parts,
)
from .decision_semantics import ELSE_MARKERS
from .decision_sequence_language import _scope_nodes
from .decision_structured_language import (
    NONASSERTIVE, _CONDITION, _HARD_MODAL, _HYPOTHESIS, _POSSESSIVE, _REF, _SEPARATORS, _anchor, _frame,
)


_CLOCK_SURFACE = re.compile(r"点|[0-9０-９][:：][0-9０-９]")
_TIME_PROPERTY = re.compile(r"(?:(?P<time>时间|時间|時間)|时刻|時刻|钟点|鐘點)$")
_EVENT_BOUNDARY = re.compile(
    r"开始|起始|结束|截止|出发|到达|开门|关门|開門|關門|开放|開放|闭场|闭馆|关闭|入场|发车|交接|集合|"
    r"启动|启用|停用|停机|通电|断电|停止|举行|会议|会面|签到|签退|下班|上班"
)
_ELAPSED_PROPERTY = re.compile(r"时长|耗时|用时|所需|历时|倒计时|响应|反应|延迟|步行|通勤|等待|等候|候车|排队|单次|每场")
_ACCUMULATED_TIME = re.compile(r"累计|累积|合计|总计|总共|总(?:开放|运行|工作|使用)")
_EPISTEMIC_TAIL = re.compile(r"(?:真的|真|确实|的确|究竟|到底|实际|可能|大概|预计|尚未确定)$")
_TIME_OPERATOR = re.compile(r"(?:改到|改成|改为|改為|调整到|調整到|为|為|是|达到|到|定在)$")
_TIME_REVISION = re.compile(r"改[到成为為]|[调調]整到")
_CIVIL_PERIOD = re.compile(r"(?P<period>凌晨|早上|上午|中午|下午|傍晚|晚上)\s*")
_CLOCK_PREFIX = re.compile(_CIVIL_PERIOD.pattern + "$")
_UNPADDED_HOUR = re.compile(r"[1-9１-９][:：]")
_RELATIVE_DATE = re.compile(rf"{_COUNT}\s*(?:天|日|周|星期|个月|月)(?:前|后|以后|之后)|第{_COUNT}[天日]|昨天|前天")
_QUESTION_SUFFIX = re.compile(r"(?:吗|嗎|么|麼|呢)?")
_CHECK_QUESTION = re.compile(r"(?:对|属实|正确|这(?:样|就)对|是(?:真的|这样)|真是这样|真的)(?:吗|嗎|么|麼|呢)")
_DUTY = re.compile(rf"{_HARD_MODAL.pattern}|要求|规定|限定")


def _clocks(clause, digest):
    clocks = {candidate["span"]["start"]: candidate for candidate in _lexical_candidates(clause, digest, compose=True)
              if candidate["kind"] == "clock" and _CLOCK.fullmatch(candidate["source"])}
    for match, value in _colon_clock_matches(clause):
        prefix = clause[:match.start()]
        period = _CLOCK_PREFIX.search(prefix)
        start = period.start() if period else match.start()
        if not _CLOCK_NON_TIME_PREFIX.search(clause, 0, start):
            clocks.setdefault(start, {"span": {"start": start, "end": match.end()}, "local_time": value,
                             "meridiem": period[0].strip() if period else None, "edge": match["edge"]})
    return clocks.values()


def _local_times(clock, source, context_period):
    value = clock["local_time"]
    match = _CLOCK.fullmatch(source)
    hour = int(_number(match["hour"])) if match else int(value[:2])
    minute = value[2:]
    period = clock["meridiem"] or context_period
    if clock["meridiem"] and context_period and context_period != period:
        return []
    if context_period and not clock["meridiem"] and not match and not _UNPADDED_HOUR.match(source):
        if period in _AM and hour < 12 or period in _PM and hour >= 12 or period == "中午" and 11 <= hour <= 14:
            return [value]
        return []
    if period in _AM:
        if hour == 12 and period != "凌晨":
            return ["00" + minute, "12" + minute]
        return [f"{hour % 12:02d}{minute}"] if hour <= 12 else []
    if period in _PM:
        if hour == 12 and period in {"晚上", "傍晚"}:
            return ["00" + minute] if period == "晚上" else []
        if 13 <= hour <= 23 and not match:
            return [value]
        return [f"{hour % 12 + 12:02d}{minute}"] if 1 <= hour <= 12 else []
    if period == "中午":
        return [f"{hour + (12 if hour < 3 else 0):02d}{minute}"] if hour in {1, 2, 11, 12} else []
    if (not match and not _UNPADDED_HOUR.match(source)) or hour == 0 or hour > 12:
        return [value]
    return sorted((value, f"{(hour + 12) % 24:02d}{minute}"))


def _calendar_prefix(clause):
    date = _RELATIVE_DATE.match(clause) or _LEXICAL_DATE.match(clause)
    end = date.end() if date else 0
    rest = end + len(clause[end:]) - len(clause[end:].lstrip())
    period = _CIVIL_PERIOD.match(clause, rest)
    if not date and not period:
        return 0, 0, None
    if period:
        end = len(clause[:period.end()].rstrip())
        rest = period.end()
    content = re.match(r"的?\s*", clause[rest:])
    return rest + content.end(), end, period["period"] if period else None


def _clock_candidate(text, clause, base, following, clock, guard, preceding_time):
    start, end = (clock["span"][key] for key in ("start", "end"))
    if clock["edge"] or not _QUESTION_SUFFIX.fullmatch(clause[end:].strip()):
        return None
    edge = _TIME_OPERATOR.search(clause[:start].rstrip())
    prefix_end, time_end, context_period = _calendar_prefix(clause)
    if preceding_time and not prefix_end:
        _, _, context_period = _calendar_prefix(preceding_time["source"])
    times = _local_times(clock, clause[start:end], context_period)
    if not edge or not times:
        return None
    quantity = {"anchor": {"span": {"start": base + start, "end": base + end}}}
    frame = _frame(text, base + prefix_end, base + len(clause), quantity, guard, following)
    parts = dict(frame.parts)
    metric = parts.get("metric")
    if not metric:
        return None
    name = text[metric["start"]:min(metric["end"], base + edge.start())].rstrip()
    name = _EPISTEMIC_TAIL.sub("", name).rstrip()
    metric_start = metric["start"]
    if not parts.keys() & {"subject", "reference"} and (owner := _POSSESSIVE.fullmatch(name)):
        key = "reference" if _REF.fullmatch(owner["subject"]) else "subject"
        parts[key] = _anchor(text, metric_start + owner.start("subject"), metric_start + owner.end("subject"))
        name, metric_start = owner["metric"], metric_start + owner.start("metric")
    property_role = _TIME_PROPERTY.search(name)
    endings = list(_EVENT_BOUNDARY.finditer(name))
    last_boundary_end = metric_start - base + endings[-1].end() if endings else prefix_end
    elapsed = _ELAPSED_PROPERTY.search(clause, last_boundary_end, edge.start())
    if (not property_role or elapsed or not endings and property_role["time"]
            or _ACCUMULATED_TIME.search(clause, prefix_end, edge.start())):
        return None
    parts["metric"] = _anchor(text, metric_start, metric_start + len(name))
    parts["operator"] = _anchor(text, base + edge.start(), base + edge.end())
    edit = _TIME_REVISION.fullmatch(edge[0])
    if edit:
        parts["revision_marker"] = parts["operator"]
    reading = "hypothetical" if guard and _HYPOTHESIS.match(guard["source"]) and frame.scope != "question" else frame.scope
    if reading not in NONASSERTIVE and (_DUTY.search(clause, 0, start) or frame.cue == "preference"):
        reading = "unknown"
    kind = "none" if reading in NONASSERTIVE else "revision" if edit or frame.cue == "revision" else "measurement"
    scopes = {role: parts[role] for role in ("guard", "speaker", "time") if role in parts}
    if prefix_end:
        time_anchor = _anchor(text, base, base + time_end)
        parts["time"] = scopes["time"] = time_anchor
    elif preceding_time:
        scopes["time"] = preceding_time
    if following in {"?", "？"}:
        edge = base + len(clause)
        while edge < len(text) and text[edge].isspace():
            edge += 1
        if edge < len(text) and text[edge] == following:
            scopes["question"] = _anchor(text, edge, edge + 1)
    return {**_anchor(text, base, base + len(clause)), "kind": kind, "reading": reading,
            "parts": parts, "scopes": _scope_nodes(scopes),
            "civil_time": {"local_times": times, "calendar_resolution": "UNKNOWN"}}


def _apply_qualifiers(text, item, prior, following):
    scopes = {row["kind"]: {key: row[key] for key in ("source", "start", "end")} for row in item["scopes"]}
    if prior:
        source, base = prior
        if report := attribution_head(source):
            speaker = _anchor(text, base + report.start("actor"), base + report.end("actor"))
            scopes["speaker"] = item["parts"]["speaker"] = speaker
            if item["reading"] in {"direct", "conditional"}:
                item.update(kind="none", reading="reported")
        elif leading_duration_qualifier(source):
            scopes["uncertainty"] = _anchor(text, base, base + len(source))
    if following:
        source, base = following
        if _CHECK_QUESTION.fullmatch(source):
            scopes["question"] = _anchor(text, base, base + len(source))
            item.update(kind="none", reading="question")
        elif _SUFFIX_GUARD.fullmatch(source):
            anchor = _anchor(text, base, base + len(source))
            if "guard" in scopes:
                scopes["uncertainty"] = anchor
            else:
                scopes["guard"] = item["parts"]["guard"] = anchor
                if item["reading"] == "direct":
                    item["reading"] = "conditional"
        elif dependent_duration_qualifier(source):
            scopes["uncertainty"] = _anchor(text, base, base + len(source))
    if "uncertainty" in scopes and item["reading"] in {"direct", "conditional"}:
        item.update(kind="none", reading="unknown")
    item["scopes"] = _scope_nodes(scopes)


def civil_time_candidates(text):
    if not _CLOCK_SURFACE.search(text):
        return []
    digest = sha256(text.encode()).hexdigest()
    results = []
    sentences = [([(part, base + offset) for part, offset in _parts(sentence, ",，")],
                  text[base + len(sentence):].lstrip()[:1]) for sentence, base in _parts(text, _SEPARATORS)]
    for position, (clauses, following) in enumerate(sentences):
        guard = None
        prior_sentence = sentences[position - 1] if position else None
        prior_clauses = prior_sentence[0] if prior_sentence and prior_sentence[1] not in {"?", "？"} else ()
        next_clauses = sentences[position + 1][0] if position + 1 < len(sentences) else ()
        for index, (clause, base) in enumerate(clauses):
            if clause.startswith(ELSE_MARKERS):
                guard = None
                continue
            if index < len(clauses) - 1 and (_CONDITION.match(clause) or _HYPOTHESIS.match(clause)):
                guard = _anchor(text, base, base + len(clause)) if index == 0 else None
                continue
            if len(clause) > 400 or not _CLOCK_SURFACE.search(clause):
                continue
            clocks = list(_clocks(clause, digest))
            if len(clocks) != 1:
                continue
            punctuation = following if index == len(clauses) - 1 else ""
            prior = clauses[index - 1] if index else prior_clauses[-1] if prior_clauses else None
            after = clauses[index + 1] if index + 1 < len(clauses) else next_clauses[0] if next_clauses else None
            preceding_time = (_anchor(text, prior[1], prior[1] + len(prior[0]))
                              if prior and _calendar_prefix(prior[0])[1] == len(prior[0]) else None)
            reading = _clock_candidate(text, clause, base, punctuation, clocks[0], guard, preceding_time)
            if reading:
                _apply_qualifiers(text, reading, prior, after)
                results.append(reading)
    return results
