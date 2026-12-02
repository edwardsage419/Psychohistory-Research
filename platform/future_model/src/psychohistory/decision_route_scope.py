"""Source review and holds for a walk-limit edit with an omitted destination."""

import re

from .decision_cognition import _DESTINATION_BOUND, _DESTINATION_EDIT_HEAD, _INDEPENDENT_CONTINUATION
from .decision_language import _COUNT, _GUARD_OPENERS, _SENTENCE_ENDS, _SUFFIX_GUARD, _parts, _qualified_number, interpret
from .decision_semantics import source_anchor


_EDIT = re.compile(r"(?P<timing>工作日|周末)?步行上限(?P<marker>改为|改成|调整为|更正为)\s*(?P<value>.+)")
_LEADING_REPORT = re.compile(r"(?P<speaker>[\u4e00-\u9fff]{1,8}?)(?P<cue>说|称|表示|转述)[:：]?")
_POSTPOSED_REPORT = re.compile(
    r"(?:这是|这话是|这条(?:步行上限)?更正是)\s*(?P<speaker>[^，,。！？!?；;\r\n]{1,12}?)"
    r"\s*(?P<cue>说|称|转述|表示|告诉我)的"
)
_NUMBERED_REPORT = re.compile(rf"(?P<number>{_COUNT})\s*分钟是(?P<speaker>[\u4e00-\u9fff]{{1,12}}?)的(?:建议|说法)")
_NAMED_AMOUNT_REPORT = re.compile(
    rf"(?:这条|那条)?(?P<number>{_COUNT})\s*分钟(?:的)?步行上限更正是\s*"
    r"(?P<speaker>[^，,。！？!?；;\r\n]{1,12}?)\s*(?P<cue>说|称|转述|表示)的"
)
_REPORT_QUESTION = re.compile(r"(?:[，,]\s*)?(?:对吗|是吗|对不对|是不是|吗|么)$")
_FIRST_PERSON_REPORTER = re.compile(r"^(?:我(?!(?:的)?(?:朋友|同事|家人|同学|老师|邻居|父母|伴侣|亲戚|老板|客户))|本人)")
_UNASSERTED_SPEAKER = re.compile(r"(?:没有|没|不|未|不是|可能|也许|似乎|大概|好像|或许|据说)$")
_ADOPTED_WALK_EDIT = re.compile(
    r"我(?:本人)?(?:已(?:经)?|仍(?:然)?|也|愿意|决定|选择)?(?:接受|采纳|确认|坚持|同意)"
    r"(?:这|那|该)(?:条|项|个)?(?:步行上限)?(?:更正|修改|改动|建议)"
)
_SELF_COUNTER = re.compile(r"(?:其实|实际上|事实上|的确)是(?:我|本人).{0,10}?(?:说|表示)的")
_INDEPENDENT_BUDGET_CLAUSE = re.compile(r"(?:总)?预算(?:上限)?(?:最多|上限为|不超过|不多于|至多)")
_STRICT_ROUTE = re.compile(
    rf"(?P<time_scope>工作日|周末)?(?:任何一套都)?必须离(?![^步]*?(?:或|与|和|到))[\u4e00-\u9fff]{{1,12}}?"
    rf"步行(?:少于|低于|不到)\s*(?P<value>{_COUNT}\s*分钟)"
)
_UNCERTAIN_SUFFIX = re.compile(r"这(?:只是|是)(?:估计|猜测|传闻|假设)")
_ONLY_ROUTE_SCOPE = r"(?:只|仅)(?:在|适用(?:于)?|用于|针对|给|限于|计入|统计)"
_ROUTE_SCOPE_QUALIFIER = re.compile(
    r"(?:但|不过)?(?:(?:这(?:个|条|项)?|该)(?:路线|条件|要求|上限|更正|规则)?)?" + _ONLY_ROUTE_SCOPE
)
_SHARED_ROUTE_QUALIFIER = re.compile(
    r"(?:以上|上述|前述|这)(?:(?:[两二三四五六七八九十几0-9]+)(?:条|项|个)|(?:全部|所有))"
    r"(?:路线|条件|要求|上限|更正)?(?:都|均)?" + _ONLY_ROUTE_SCOPE
)
_ROUTE_REPORTED_ADVICE = re.compile(
    r"(?:这(?:个|条|项)?(?:路线|条件|要求|上限|更正)?)?(?:只是|仅是|是)"
    r"(?:我(?:的)?)?(?:朋友|同事|家人|同学|中介|邻居|对方)的(?:建议|说法|转述)"
)
_ROUTE_USAGE_WITHHELD = re.compile(r"(?:暂时|暂|先)?(?:别|不要|不)(?:作为|用作|纳入|用于)(?:实际)?(?:筛选|比较|底线|决策|硬约束)")
_ROUTE_REFERENCE_ONLY = re.compile(r"(?P<collective>以上|上述|前述)?(?:仅|只)(?:供|用于)(?:参考|举例|示例|讨论|演示)")
_CHANGE_ROUTE = re.compile(r"改为|改成|调整为|更正为")
_SELF_SPEAKERS = {"我", "本人", "我本人", "我自己"}


def _source_matches(text, anchor, digest):
    start, end = anchor["span"]["start"], anchor["span"]["end"]
    source = anchor["source"]
    return text[start:end] == source and source_anchor(source, start, digest)["id"] == anchor["id"]


def standalone_route_edit(text, source):
    return text.strip().removesuffix("。").rstrip() in (source, f"{source}，其他条件保留", f"{source},其他条件保留")


def complete_original_route_source(text, anchor):
    start, end = anchor["span"]["start"], anchor["span"]["end"]
    prefix, suffix = text[:start].strip(), text[end:].strip()
    if suffix not in {"", "。", "！", "!"} or prefix and prefix[-1] not in "。！？!?":
        return False
    return not any(_GUARD_OPENERS.match(clause) or _is_report(_LEADING_REPORT.match(clause))
                   for sentence, _ in _parts(prefix, _SENTENCE_ENDS, protect_groups=True)
                   for clause, _ in _parts(sentence, "，,", protect_groups=True))


def _dependent_suffix(text):
    return (_SUFFIX_GUARD.fullmatch(text) is not None or _UNCERTAIN_SUFFIX.fullmatch(text) is not None
            or _is_report(_POSTPOSED_REPORT.fullmatch(text)))


def _is_report(match):
    return match is not None and (match["speaker"].strip() not in _SELF_SPEAKERS or match["cue"] == "转述")


def _revision_attribution(text, target, value, digest):
    clauses = [(clause, start + offset) for sentence, start in _parts(text, _SENTENCE_ENDS, protect_groups=True)
               for clause, offset in _parts(sentence, "，,", protect_groups=True)]
    for index, (clause, start) in enumerate(clauses):
        if clause != target["source"] or start != target["span"]["start"]:
            continue
        if index:
            header, position = clauses[index - 1]
            gap = text[position + len(header):start].strip(" \t\r")
            if gap in {"；", ";", "\n"} and _is_report(_LEADING_REPORT.fullmatch(header)):
                return source_anchor(header, position, digest), False
        for suffix, position in clauses[index + 1:]:
            question = text[position + len(suffix):].lstrip(" \t\r")[:1] in {"？", "?"}
            if _INDEPENDENT_CONTINUATION.fullmatch(suffix) and not question:
                continue
            numeric = _NUMBERED_REPORT.fullmatch(suffix)
            if (_is_report(_POSTPOSED_REPORT.fullmatch(suffix)) or numeric is not None
                    and numeric["speaker"] not in _SELF_SPEAKERS and _qualified_number(numeric["number"]) == value):
                return source_anchor(suffix, position, digest), question
            break
        return None
    return None


def _independent_source(text, anchor):
    start, end = anchor["span"]["start"], anchor["span"]["end"]
    sentences = list(_parts(text, _SENTENCE_ENDS, protect_groups=True))
    for index, (sentence, offset) in enumerate(sentences):
        if not offset <= start < offset + len(sentence):
            continue
        clauses = list(_parts(sentence, "，,", protect_groups=True))
        if not any((offset + pos, offset + pos + len(clause)) == (start, end) for clause, pos in clauses):
            return False
        delimiter = text[offset + len(sentence):].lstrip(" \t\r")[:1]
        following = sentences[index + 1][0] if index + 1 < len(sentences) else ""
        if (delimiter in {"?", "？"} or _dependent_suffix(following)
                or any(_dependent_suffix(clause) for clause, _ in clauses)):
            return False
        if index:
            previous, position = sentences[index - 1]
            separator = text[position + len(previous):offset].strip(" \t\r")
            if separator in {"；", ";", "\n"} and (_GUARD_OPENERS.match(previous) or _LEADING_REPORT.fullmatch(previous)):
                return False
        return True
    return False


def _route_scope_withheld(clause):
    return (_dependent_suffix(clause) or _ROUTE_SCOPE_QUALIFIER.match(clause)
            or _ROUTE_REPORTED_ADVICE.fullmatch(clause) or _ROUTE_USAGE_WITHHELD.match(clause)
            or _ROUTE_REFERENCE_ONLY.match(clause))


def _independent_route_or_budget(clause):
    if _DESTINATION_BOUND.fullmatch(clause) or _STRICT_ROUTE.fullmatch(clause) or _INDEPENDENT_BUDGET_CLAUSE.match(clause):
        return True
    marker = _CHANGE_ROUTE.search(clause)
    return marker is not None and _DESTINATION_EDIT_HEAD.fullmatch(clause[:marker.start()]) is not None


def route_source_allows_confirmation(text, anchor, digest):
    if not _source_matches(text, anchor, digest) or not _independent_source(text, anchor):
        return False
    clauses = [(clause, start + offset) for sentence, start in _parts(text, _SENTENCE_ENDS, protect_groups=True)
               for clause, offset in _parts(sentence, "，,", protect_groups=True)]
    index = clauses.index((anchor["source"], anchor["span"]["start"]))
    following_start = anchor["span"]["start"]
    for clause, start in reversed(clauses[:index]):
        separator = text[start + len(clause):following_start]
        if any(mark in separator for mark in "。！？!?"):
            break
        if _GUARD_OPENERS.match(clause) or _is_report(_LEADING_REPORT.fullmatch(clause)) or _route_scope_withheld(clause):
            return False
        following_start = start
    independent_statement_seen = False
    for clause, _ in clauses[index + 1:]:
        reference = _ROUTE_REFERENCE_ONLY.match(clause)
        if _SHARED_ROUTE_QUALIFIER.match(clause) or reference and reference["collective"]:
            return False
        if _independent_route_or_budget(clause):
            independent_statement_seen = True
        elif not independent_statement_seen and _route_scope_withheld(clause):
            return False
    return True


def _walk_limits(turn):
    return (frame for frame in turn.get("frames", ()) if frame.get("destination_bound")
            or frame["concept"] == "duration_walk" and frame["operator"] in {"<", "<="})


def _walk_edit(text, turn):
    candidates = [(edit, match) for edit in turn["edits"] if edit["operation"] == "replace"
                  and (match := _EDIT.fullmatch(edit["target"]["source"]))]
    if len(candidates) != 1:
        return None
    [(edit, match)] = candidates
    digest = turn["raw_turn"]["raw_sha256"]
    target, marker = edit["target"], edit["marker"]
    if not (_source_matches(text, target, digest) and _source_matches(text, marker, digest)):
        return None
    start = target["span"]["start"]
    if marker["span"] != {"start": start + match.start("marker"), "end": start + match.end("marker")}:
        return None
    frame = next((item for item in _walk_limits(turn) if item["span"] == target["span"]), None)
    if (frame is None or frame["epistemic"] != "ASSERTED" or frame["subject"] or frame["actor"]
            or frame["ambiguous_subject"] or frame["guard"] or frame.get("qualifier")
            or frame["scope"] != "revision" or frame["operator"] != "<="):
        return None
    duration = frame.get("quantity_expression")
    if (not duration or duration["unit"] != "minute" or duration["kind"] != "scalar" or duration["period"]
            or duration["anchor"]["source"] != match["value"].strip()
            or not _source_matches(text, duration["anchor"], digest)):
        return None
    timing = match["timing"]
    return {
        "target": target, "marker": marker, "duration": duration, "operator": "<=",
        "destination": None, "option_scope": None,
        "time_scope": source_anchor(timing, start + match.start("timing"), digest) if timing else None,
    }


def route_replacement_matches_sources(field, subject, prior_source, prior_value, current_source, current_value):
    """Recheck route identity and exact minutes using the archived source text."""
    routes = [frame["destination_bound"] for frame in interpret(prior_source, compose=True)["semantic"]["frames"]
              if frame["source"] == prior_source and "destination_bound" in frame]
    if len(routes) != 1:
        return False
    [route] = routes
    timing = route.get("time_scope", {}).get("source", "")
    scope = route.get("scope", {}).get("source", "")
    if (field, subject, prior_value) != (f"route_walk_max:{timing}:{scope}", route["destination"]["source"],
                                        route["duration"]["lower"]):
        return False
    reading = interpret(current_source, compose=True)["semantic"]
    reading["raw_turn"] = {"raw_sha256": reading["raw_sha256"]}
    change = _walk_edit(current_source, reading)
    return bool(change and change["target"]["source"] == current_source
                and (change["time_scope"] is None or change["time_scope"]["source"] == timing)
                and change["duration"]["lower"] == current_value != prior_value)


def _walk_report_fragments(text):
    for sentence, start in _parts(text, _SENTENCE_ENDS, protect_groups=True):
        clauses = list(_parts(sentence, "，,", protect_groups=True))
        if len(clauses) == 2 and any(_INDEPENDENT_BUDGET_CLAUSE.match(clause) for clause, _ in clauses):
            yield from ((clause, start + offset) for clause, offset in clauses)
        else:
            yield sentence, start


def _walk_report_match(sentence):
    suffix = _REPORT_QUESTION.search(sentence)
    statement = sentence[:suffix.start()].rstrip() if suffix else sentence
    return (_NUMBERED_REPORT.fullmatch(statement) or _NAMED_AMOUNT_REPORT.fullmatch(statement)
            or _POSTPOSED_REPORT.fullmatch(statement)), bool(suffix)


def walk_report_reference_spans(text):
    """A named attribution references a walk edit and cannot assert a new limit."""
    if "步行上限更正" in text:
        for sentence, start in _walk_report_fragments(text):
            if "步行上限更正" in sentence and _walk_report_match(sentence)[0]:
                yield start, start + len(sentence)


def _later_walk_report(text, digest):
    sentences = list(_walk_report_fragments(text))
    reports = []
    for index, (sentence, start) in enumerate(sentences):
        if _ADOPTED_WALK_EDIT.fullmatch(sentence) or _SELF_COUNTER.fullmatch(sentence):
            return None
        match, question_particle = _walk_report_match(sentence)
        end = start + len(sentence)
        question = question_particle or text[end:].lstrip(" \t\r")[:1] in {"？", "?"}
        if match is None:
            continue
        speaker = match["speaker"].strip()
        groups = match.groupdict()
        if _UNASSERTED_SPEAKER.search(speaker) or (
            not question and _FIRST_PERSON_REPORTER.match(speaker) and groups.get("cue") != "转述"
        ):
            return None
        minutes = groups.get("number")
        amount = _qualified_number(minutes) if minutes else None
        if minutes and amount is None:
            continue
        named = "步行上限更正" in sentence
        if index:
            previous, offset = sentences[index - 1]
            gap = text[offset + len(previous):start].strip(" \t\r")
            if (any(_GUARD_OPENERS.match(prefix) for prefix, _ in sentences[:index])
                    or gap in {"；", ";", "\n"} and _is_report(_LEADING_REPORT.fullmatch(previous))):
                return None
        if index + 1 < len(sentences):
            following = sentences[index + 1][0]
            if _SUFFIX_GUARD.fullmatch(following) or _UNCERTAIN_SUFFIX.fullmatch(following):
                return None
        reports.append((source_anchor(sentence, start, digest), named, amount, question, index))
    if len(reports) == 1:
        return reports[0]
    return None


def _last_walk_clause(text, anchor):
    clauses = [(clause, start + offset) for sentence, start in _parts(text, _SENTENCE_ENDS, protect_groups=True)
               for clause, offset in _parts(sentence, "，,", protect_groups=True)
               if not _INDEPENDENT_CONTINUATION.fullmatch(clause)]
    return bool(clauses and clauses[-1] == (anchor["source"], anchor["span"]["start"]))


def _competing_minutes(turn, amount, excluded_span):
    return any(frame["span"] != excluded_span and quantity["kind"] == "scalar"
               and quantity["lower"] == amount and quantity["unit"] == "minute"
               for frame in turn["frames"] if (quantity := frame.get("quantity_expression")))


def _other_walk_edit(turn, excluded_span=None):
    return any(edit["operation"] in {"replace", "retract"} and edit["target"]["span"] != excluded_span
               and "步行上限" in edit["target"]["source"] for edit in turn["edits"])


def later_walk_edit_attribution(text, current, prior_turns, prior_texts, claims, *, previous_revision):
    """Bind a later report to one still-selectable generic walk edit and its exact challenge."""
    drafts = [item for item in claims if item["status"] == "PROVISIONAL" and item["kind"] == "revision"
              and item["field"] == "duration_walk_max" and item["unit"] == "minute" and not item["subject"]]
    if not drafts or not prior_turns:
        return None
    raw = current["raw_turn"]
    report = _later_walk_report(text, raw["raw_sha256"])
    if report is None:
        return None
    anchor, named, amount, question, index = report
    if _other_walk_edit(current, anchor["span"]):
        return None
    explicit = named or amount is not None
    latest = prior_turns[-1]
    count = 2 if explicit and not _other_walk_edit(latest) else 1
    history = list(zip(prior_turns[-count:], prior_texts[-count:], strict=True))
    matches = []
    for turn, source in history:
        prior_raw = turn["raw_turn"]
        revision = prior_raw["revision"]
        if (prior_raw["session_instance"] != raw["session_instance"]
                or prior_raw["authority_generation"] != raw["authority_generation"] or revision >= raw["revision"]):
            continue
        walk = _walk_edit(source, turn)
        if walk is None:
            continue
        target, minutes = walk["target"], walk["duration"]["lower"]
        if not explicit and (index or revision != previous_revision or not _last_walk_clause(source, target)):
            continue
        if amount is not None and (amount != minutes or (not named and (
            _competing_minutes(current, amount, anchor["span"])
            or any(_competing_minutes(other, amount, target["span"] if other is turn else None) for other, _ in history)
        ))):
            continue
        matches.extend((draft, target, turn) for draft in drafts if draft.get("source_revision") == revision
                       and draft["source"] == target["source"] and draft["value"] == minutes)
    if len(matches) != 1:
        return None
    [(draft, target, turn)] = matches
    binding = (draft.get("metadata") or {}).get("revision_binding")
    prior_id = binding["prior_claim_id"] if binding else None
    challenged = [edit for edit in turn["edits"] if prior_id and prior_id in edit.get("challenged_claim_ids", ())]
    key = (draft["field"], draft["subject"])
    other_challenge = turn.get("open_quantity_target") == key or any(
        frame.get("challenges_measurement") and (frame["concept"], frame["subject"]) == key
        and frame["span"] != target["span"] for frame in turn["frames"]
    )
    clears = not question and not other_challenge and len(challenged) == 1 and challenged[0]["target"] == target
    return {"report": anchor, "target": target, "target_revision": draft["source_revision"], "draft_id": draft["id"],
            "evidence_id": prior_id, "source_revision": raw["revision"], "disposition": "REVIEW" if question else "RETIRE",
            "clears_measurement_challenge": clears, "authority": "NONE"}


def _scope_review(current, identity, history, previous_revision, inactive):
    time_scope = current["time_scope"]["source"] if current["time_scope"] else None
    selected = None
    for text, previous in history:
        raw = previous["raw_turn"]
        for frame in _walk_limits(previous):
            timing = frame.get("destination_bound", {}).get("time_scope", {}).get("source")
            if ((raw["revision"], frame["source"]) in inactive
                    or time_scope and timing and time_scope != timing):
                continue
            if selected is not None:
                return None
            selected = text, raw, frame, timing
    if selected is None:
        return None
    preceding_text, raw, frame, timing = selected
    bound = frame.get("destination_bound")
    if (raw["revision"] != previous_revision or not bound or time_scope and time_scope != timing
            or bound["duration"]["lower"] == current["duration"]["lower"]
            or not _independent_source(preceding_text, frame)):
        return None
    anchors = (frame, bound["destination"], bound["duration"]["anchor"], bound["comparison"],
               *(bound[name] for name in ("scope", "time_scope") if name in bound))
    if not all(_source_matches(preceding_text, anchor, raw["raw_sha256"]) for anchor in anchors):
        return None
    return {
        "outcome": "PRIOR_ROUTE_SCOPE_REVIEW", "prior_frame_id": frame["id"], "prior_revision": raw["revision"],
        "prior_source": {key: frame[key] for key in ("id", "source", "span")}, "prior": bound,
        "current": current, "source_revision": identity["revision"], "authority": "NONE",
    }


def _competing_routes(history, current, inactive):
    time_scope = current["time_scope"]["source"] if current["time_scope"] else None
    matches = []
    for text, turn in history:
        raw = turn["raw_turn"]
        for frame in _walk_limits(turn):
            if (frame["epistemic"] != "ASSERTED" or frame["actor"] or frame["guard"] or frame["scope"]
                    or frame.get("qualifier") or frame["ambiguous_subject"]
                    or (raw["revision"], frame["source"]) in inactive):
                continue
            bound = frame.get("destination_bound")
            if bound:
                operator, timing = bound["operator"], bound.get("time_scope", {}).get("source")
            else:
                operator = frame["operator"]
                subject = frame["subject"]
                remainder = frame["source"].removeprefix(subject).strip()
                form = (_STRICT_ROUTE.fullmatch(remainder) if operator == "<" else
                        _DESTINATION_BOUND.fullmatch(remainder) if subject and remainder != frame["source"] else None)
                quantity = frame.get("quantity_expression")
                if (not form or not quantity or quantity["kind"] != "scalar" or quantity["unit"] != "minute"
                        or quantity["period"] or operator == "<" and quantity["anchor"]["source"] != form["value"]):
                    continue
                timing = form["time_scope"]
            if (time_scope and timing and time_scope != timing or not _independent_source(text, frame)
                    or not _source_matches(text, frame, raw["raw_sha256"])):
                continue
            matches.append({
                "source_revision": raw["revision"], "anchor": {key: frame[key] for key in ("id", "source", "span")},
                "operator": operator,
            })
    return matches


def route_revision_context(text, turn, prior_turns, prior_texts, inactive, *, confirmed_route_scope=False):
    """Return a source review or a hold reason for the exact current edit."""
    if (current := _walk_edit(text, turn)) is None:
        return None, None
    identity = turn["raw_turn"]
    target, duration = current["target"], current["duration"]
    report = _revision_attribution(text, target, duration["lower"], identity["raw_sha256"])
    hold = {"target": target, "duration": duration, "source_revision": identity["revision"], "authority": "NONE"}
    if report:
        anchor, question = report
        reason = "ATTRIBUTION_UNCLEAR" if question else "ATTRIBUTED_REVISION"
        return None, {**hold, "reason": reason, "attribution": anchor}
    if (not prior_turns or len(prior_texts) != len(prior_turns) or not _independent_source(text, target)
            or len(list(_walk_limits(turn))) != 1):
        return None, None
    history = [(source, previous) for source, previous in zip(prior_texts, prior_turns, strict=True)
               if previous["raw_turn"]["session_instance"] == identity["session_instance"]
               and previous["raw_turn"]["authority_generation"] == identity["authority_generation"]
               and previous["raw_turn"]["revision"] < identity["revision"]]
    previous_revision = prior_turns[-1]["raw_turn"]["revision"]
    inactive_sources = {(revision, source) for revision, source, field in inactive
                        if field == "duration_walk_max" or field.startswith("route_walk_max:")}
    if review := _scope_review(current, identity, history, previous_revision, inactive_sources):
        return review, None
    if confirmed_route_scope:
        return None, {**hold, "reason": "CONFIRMED_ROUTE_SCOPE"}
    possible_routes = _competing_routes(history, current, inactive_sources)
    if len(possible_routes) > 1 and possible_routes[-1]["source_revision"] == previous_revision:
        return None, {**hold, "reason": "AMBIGUOUS_ROUTE", "possible_routes": possible_routes}
    return None, None
