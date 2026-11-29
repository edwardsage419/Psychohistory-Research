"""Keep separately grounded walk-revision conditions out of unconditional evidence."""

import re

from .decision_cognition import _DESTINATION_EDIT_HEAD
from .decision_language import (
    _GUARD_CONTINUATIONS, _GUARD_OPENERS, _SENTENCE_ENDS, _condition_link, _condition_relations, _parts,
)
from .decision_route_scope import _source_matches
from .decision_semantics import occurrence, source_anchor


_GENERIC_HEAD = re.compile(r"(?:工作日|周末)?步行上限")
_BRANCH = re.compile(r"^(?:否则|那么|则|就|才)")
_WEAK_SEPARATORS = "；;\n"


def _span(anchor):
    return anchor["span"]["start"], anchor["span"]["end"]


def _separator_matches(gap, delimiters):
    return any(char in delimiters for char in gap) and all(char in delimiters + " \r\t" for char in gap)


def _cross_sentence_condition(text, target, branch, sentences, index, digest):
    if not index:
        return None
    previous, offset = sentences[index - 1]
    separators = _WEAK_SEPARATORS + ("。" if branch else "")
    if not _separator_matches(text[offset + len(previous):sentences[index][1]], separators):
        return None
    head_index = index - 1
    while head_index and previous.startswith(_GUARD_CONTINUATIONS):
        earlier, earlier_offset = sentences[head_index - 1]
        if not _separator_matches(text[earlier_offset + len(earlier):offset], _WEAK_SEPARATORS):
            break
        head_index -= 1
        previous, offset = earlier, earlier_offset
    opening = _GUARD_OPENERS.match(previous)
    if not opening or not previous[opening.end():].strip():
        return None
    if opening[0] == "只有" and not previous.endswith(("时", "情况下")) and branch != "才":
        return None

    clauses = list(_parts(previous, "，,", protect_groups=True))
    completed = _condition_relations(previous, offset, clauses, digest)
    polarity = "when_false" if opening[0] == "除非" else "when_true"
    if completed:
        if branch != "否则" or head_index != index - 1:
            return None
        guard = completed[-1][1]["guard"]
        polarity = "when_false" if polarity == "when_true" else "when_true"
    else:
        if len(clauses) != 1 or branch == "否则":
            return None
        tail, tail_offset = sentences[index - 1]
        guard = source_anchor(text[offset:tail_offset + len(tail)], offset, digest)
        if opening[0] == "除非" and branch == "才":
            polarity = "when_true"
    return _condition_link(guard, target, polarity)


def apply_walk_revision_conditions(text, turn):
    """Record scoped walk edits and return sources whose generic draft must be held."""
    raw = turn["raw_turn"]
    digest = raw["raw_sha256"]
    frames = {_span(frame): frame for frame in turn["frames"]}
    explicit = {_span(relation["target"]): relation for relation in turn["relations"] if relation["kind"] == "condition"}
    sentences = list(_parts(text, _SENTENCE_ENDS, protect_groups=True))
    occurrences = {(offset + start, offset + start + len(clause)): index
                   for index, (sentence, offset) in enumerate(sentences)
                   for clause, start in _parts(sentence, "，,", protect_groups=True)}
    conditions = []
    conditioned = set()
    generic_sources = set()
    for edit in turn["edits"]:
        target, marker = edit["target"], edit["marker"]
        span = _span(target)
        frame = frames.get(span)
        if (edit["operation"] != "replace" or not frame or frame["concept"] != "duration_walk"
                or frame["actor"] or frame["epistemic"] != "ASSERTED" or not _source_matches(text, target, digest)
                or not _source_matches(text, marker, digest)):
            continue
        label = target["source"][:marker["span"]["start"] - span[0]]
        branch = _BRANCH.match(label)
        if branch:
            label = label[branch.end():].strip()
        generic = _GENERIC_HEAD.fullmatch(label) is not None
        if not generic and _DESTINATION_EDIT_HEAD.fullmatch(label) is None:
            continue
        duration = frame.get("quantity_expression")
        if (not duration or duration["kind"] != "scalar" or duration["unit"] != "minute" or duration["period"]
                or not _source_matches(text, duration["anchor"], digest)
                or duration["anchor"]["source"] != text[marker["span"]["end"]:span[1]].strip()):
            continue
        condition = explicit.get(span) or _cross_sentence_condition(
            text, target, branch[0] if branch else None, sentences, occurrences.get(span), digest,
        )
        if not condition or not _source_matches(text, condition["guard"], digest):
            continue
        conditions.append({**condition, "source_revision": raw["revision"], "duration": duration})
        frame.update(scope="conditional", guard=condition["guard"], polarity=condition["polarity"])
        frame.pop("challenges_measurement", None)
        edit["status"] = "UNRESOLVED_TARGET"
        conditioned.add(span)
        if generic:
            generic_sources.add(target["source"])
        field = "duration_walk_max" if generic else "constraint"
        obligation = occurrence(target["source"], span[0], field=field, subject=frame["subject"], hard=True,
                                operator=frame["operator"], condition=condition["guard"]["source"], reason="VERIFY_CONDITION")
        for key in ("obligations", "unknowns"):
            turn[key] = [item for item in turn[key] if _span(item) != span
                         or item["field"] not in {"duration_walk", "duration_walk_max", "constraint"}]
            turn[key].append(obligation)
    if conditions:
        turn["walk_revision_conditions"] = conditions
        candidates = [item for item in turn["claim_candidates"] if _span(item) not in conditioned
                      or item["field"] != "duration_walk_max" or item["role"] != "revision"]
        turn["claim_candidates"] = candidates
        generic_sources.difference_update(item["source"] for item in candidates
                                          if item["field"] == "duration_walk_max" and item["role"] == "revision")
    return generic_sources
