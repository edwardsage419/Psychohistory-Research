"""Attach explicit discourse topics to one adjacent quantitative clause."""

import re

from .decision_language import _SENTENCE_ENDS, _parts
from .decision_sequence_language import _anchor, _quantity_span
from .decision_structured_language import (
    _CONDITION, _ESTIMATE, _HYPOTHESIS, _POSSESSIVE, _QUOTED_POSSESSIVE, _REPORT, _UNKNOWN,
)


_TOPIC = re.compile(r"(?:至于|关于|说到|谈到)\s*")
_NOMINAL = re.compile(r"[\w· -]{2,28}")
_AUXILIARY = re.compile(rf"{_UNKNOWN.pattern}|{_ESTIMATE.pattern}|{_HYPOTHESIS.pattern}|"
                        r"(?:请|也|谁|能否|是否|究竟|到底|目前|现在|还|真|好像)+")
_DESCRIPTIVE = {"unknown", "estimated", "question", "hypothetical"}


def _declared_topic(text, clause, first):
    cue = _TOPIC.match(clause)
    if not cue:
        return None
    nominal = clause[cue.end():]
    if _CONDITION.match(nominal):
        return None
    start = first + cue.end()
    pair = _QUOTED_POSSESSIVE.fullmatch(nominal) or _POSSESSIVE.fullmatch(nominal)
    if pair and _NOMINAL.fullmatch(pair["metric"]) and _NOMINAL.fullmatch(pair["subject"]):
        parts = {role: _anchor(text, start + pair.start(role), start + pair.end(role))
                 for role in ("subject", "metric")}
    elif _NOMINAL.fullmatch(nominal) and "的" not in nominal:
        parts = {"metric": _anchor(text, start, start + len(nominal))}
    else:
        return None
    return parts, _anchor(text, start, start + len(nominal))


def _can_attach(frame):
    parts = frame["parts"]
    revision = frame["kind"] == "revision" and frame["reading"] == "direct" and "revision_marker" in parts
    if not revision and (frame["kind"] != "none" or frame["reading"] not in _DESCRIPTIVE):
        return False
    if "operator" not in parts or {"reference", "subject", "owner"} & parts.keys():
        return False
    # A reporting verb can also be part of an uncertainty predicate such as 说不准.
    source = frame["source"]
    for speech in _REPORT.finditer(source):
        if not any(mark.start() <= speech.end("source") < speech.end() <= mark.end()
                   for mark in _UNKNOWN.finditer(source)):
            return False
    return all(not _AUXILIARY.sub("", parts[role]["source"]).strip() for role in ("metric", "revision_target")
               if role in parts)


def attach_clause_topics(text, frames):
    if not _TOPIC.search(text) or not frames:
        return frames
    sentences = list(_parts(text, _SENTENCE_ENDS, protect_groups=True))
    if len(sentences) != 1 or len(frames) != 1:
        return frames
    [(sentence, offset)] = sentences
    clauses = list(_parts(sentence, "，,", protect_groups=True))
    if len(clauses) != 2:
        return frames
    (intro, intro_at), (local, local_at) = clauses
    first, boundary = offset + intro_at, offset + local_at
    source = _declared_topic(text, intro, first)
    [frame] = frames
    if (source is None or not boundary <= frame["start"] < frame["end"] <= boundary + len(local)
            or frame["end"] - first > 400 or not _can_attach(frame)):
        return frames
    nominal, target = source
    parts = {**frame["parts"], **nominal, "topic": _anchor(text, first, first + len(intro))}
    if frame["kind"] == "revision":
        parts["revision_target"] = target
    return [{**frame, **_anchor(text, first, frame["end"]), "parts": parts}]
