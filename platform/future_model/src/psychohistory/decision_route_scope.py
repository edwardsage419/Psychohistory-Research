"""Read-only review of an adjacent walk-limit edit with an omitted destination."""

import re

from .decision_language import _GUARD_OPENERS, _SENTENCE_ENDS, _SUFFIX_GUARD, _parts
from .decision_semantics import source_anchor


_EDIT = re.compile(r"(?P<timing>工作日|周末)?步行上限(?P<marker>改为|改成|调整为|更正为)\s*(?P<value>.+)")
_LEADING_REPORT = re.compile(r"[\u4e00-\u9fff]{1,8}?(?:说|称|表示|转述)[:：]?")
_POSTPOSED_REPORT = re.compile(r"(?:这是|这话是|这条更正是)(?P<speaker>.{1,12})(?:说|转述|表示|告诉我)的")
_UNCERTAIN_SUFFIX = re.compile(r"这(?:只是|是)(?:估计|猜测|传闻|假设)")
_SELF_SPEAKERS = {"我", "本人", "我本人", "我自己"}


def _source_matches(text, anchor, digest):
    start, end = anchor["span"]["start"], anchor["span"]["end"]
    source = anchor["source"]
    return text[start:end] == source and source_anchor(source, start, digest)["id"] == anchor["id"]


def _dependent_suffix(text):
    report = _POSTPOSED_REPORT.fullmatch(text)
    return (_SUFFIX_GUARD.fullmatch(text) is not None or _UNCERTAIN_SUFFIX.fullmatch(text) is not None
            or report is not None and report["speaker"] not in _SELF_SPEAKERS)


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


def _reviewable_edit(text, turn):
    candidates = [(edit, match) for edit in turn["edits"] if edit["operation"] == "replace"
                  and (match := _EDIT.fullmatch(edit["target"]["source"]))]
    if len(candidates) != 1:
        return None
    [(edit, match)] = candidates
    digest = turn["raw_turn"]["raw_sha256"]
    target, marker = edit["target"], edit["marker"]
    if not (_source_matches(text, target, digest) and _source_matches(text, marker, digest)
            and _independent_source(text, target)):
        return None
    start = target["span"]["start"]
    if marker["span"] != {"start": start + match.start("marker"), "end": start + match.end("marker")}:
        return None
    walk_limits = list(_walk_limits(turn))
    if len(walk_limits) != 1:
        return None
    [frame] = walk_limits
    if (frame["span"] != target["span"] or frame["epistemic"] != "ASSERTED" or frame["subject"] or frame["actor"]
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


def route_scope_review(text, turn, prior_turns, preceding_text, inactive):
    """Describe one plausible old route without inheriting its scope or adding a claim."""
    if not prior_turns or (current := _reviewable_edit(text, turn)) is None:
        return None
    inactive_walk_sources = {(revision, source) for revision, source, field in inactive
                             if field == "duration_walk_max" or field.startswith("route_walk_max:")}
    identity = turn["raw_turn"]
    time_scope = current["time_scope"]["source"] if current["time_scope"] else None
    selected = None
    for previous in prior_turns:
        raw = previous["raw_turn"]
        if (raw["session_instance"] != identity["session_instance"]
                or raw["authority_generation"] != identity["authority_generation"]
                or raw["revision"] >= identity["revision"]):
            continue
        for frame in _walk_limits(previous):
            timing = frame.get("destination_bound", {}).get("time_scope", {}).get("source")
            if ((raw["revision"], frame["source"]) in inactive_walk_sources
                    or time_scope and timing and time_scope != timing):
                continue
            if selected is not None:
                return None
            selected = raw, frame, timing
    if selected is None:
        return None
    raw, frame, timing = selected
    bound = frame.get("destination_bound")
    if (raw["revision"] != prior_turns[-1]["raw_turn"]["revision"] or not bound or time_scope and time_scope != timing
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
