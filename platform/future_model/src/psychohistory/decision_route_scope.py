"""Source review and holds for a walk-limit edit with an omitted destination."""

import re

from .decision_cognition import _DESTINATION_BOUND, _INDEPENDENT_CONTINUATION
from .decision_language import _COUNT, _GUARD_OPENERS, _SENTENCE_ENDS, _SUFFIX_GUARD, _parts, _qualified_number
from .decision_semantics import source_anchor


_EDIT = re.compile(r"(?P<timing>工作日|周末)?步行上限(?P<marker>改为|改成|调整为|更正为)\s*(?P<value>.+)")
_LEADING_REPORT = re.compile(r"(?P<speaker>[\u4e00-\u9fff]{1,8}?)(?P<cue>说|称|表示|转述)[:：]?")
_POSTPOSED_REPORT = re.compile(
    r"(?:这是|这话是|这条(?:步行上限)?更正是)\s*(?P<speaker>[^，,。！？!?；;\r\n]{1,12}?)"
    r"\s*(?P<cue>说|称|转述|表示|告诉我)的"
)
_NUMBERED_REPORT = re.compile(rf"(?P<number>{_COUNT})\s*分钟是(?P<speaker>[\u4e00-\u9fff]{{1,12}}?)的(?:建议|说法)")
_STRICT_ROUTE = re.compile(
    rf"(?P<time_scope>工作日|周末)?(?:任何一套都)?必须离(?![^步]*?(?:或|与|和|到))[\u4e00-\u9fff]{{1,12}}?"
    rf"步行(?:少于|低于|不到)\s*(?P<value>{_COUNT}\s*分钟)"
)
_UNCERTAIN_SUFFIX = re.compile(r"这(?:只是|是)(?:估计|猜测|传闻|假设)")
_SELF_SPEAKERS = {"我", "本人", "我本人", "我自己"}


def _source_matches(text, anchor, digest):
    start, end = anchor["span"]["start"], anchor["span"]["end"]
    source = anchor["source"]
    return text[start:end] == source and source_anchor(source, start, digest)["id"] == anchor["id"]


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


def route_revision_context(text, turn, prior_turns, prior_texts, inactive):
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
    possible_routes = _competing_routes(history, current, inactive_sources)
    if len(possible_routes) > 1 and possible_routes[-1]["source_revision"] == previous_revision:
        return None, {**hold, "reason": "AMBIGUOUS_ROUTE", "possible_routes": possible_routes}
    return None, None
