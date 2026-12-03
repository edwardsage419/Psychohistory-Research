"""A local character sequence candidate for source-anchored decision readings."""
from dataclasses import dataclass
from heapq import nlargest
import json
from math import isfinite
import re
from unicodedata import category, normalize

from .decision_learned_language import LABELS
from .decision_parser_registry import ParserSpec

SCHEMA = "decision-sequence-zh-v1"
MAX_INPUT_BYTES = 2400
MAX_TAG_PATHS = 8
ROLES = ("subject", "metric", "operator", "speaker", "guard", "quantity", "negation",
         "revision_marker", "time", "reference", "uncertainty", "question", "hypothesis")
TAGS = {"O", *(f"{prefix}:{role}" for role in ROLES for prefix in ("B", "I"))}
PART_ROLES = set(ROLES) - {"uncertainty", "question", "hypothesis"}
SCOPE_ROLES = ("guard", "speaker", "time", "uncertainty", "question", "hypothesis")
_STATUS = {"guard": "conditional", "speaker": "reported", "uncertainty": "estimated",
           "question": "question", "hypothesis": "hypothetical"}
_SEPARATORS = r"[，,。！？!?；;\n]"
_SENTENCE_END = frozenset("。！？!?；;\n")
_NUMERALS = frozenset("〇零一二两兩三四五六七八九十百千万萬亿億")


def _shape(char):
    if char in _NUMERALS or char.isdecimal():
        return "#"
    if len(char) == 1 and category(char).startswith("P"):
        return "P"
    return "s" if char.isspace() else char


def features(text):
    chars = ["^", "^", *[normalize("NFKC", char).casefold() for char in text], "$", "$"]
    shaped = [_shape(char) for char in chars]
    for i in range(2, len(chars) - 2):
        yield tuple(f"{j}:{chars[i + j]}" for j in (-2, -1, 0, 1, 2)) + (
            "bias", f"shape:{''.join(shaped[i-1:i+2])}",
            f"l:{chars[i-1]}{chars[i]}", f"r:{chars[i]}{chars[i+1]}",
            f"lc:{chars[i-2]}{chars[i-1]}", f"rc:{chars[i+1]}{chars[i+2]}",
        )


def emission(keys, weights):
    scores = {}
    for key in keys:
        for label, weight in weights.get(key, {}).items():
            scores[label] = scores.get(label, 0.0) + weight
    return scores


def decode(emissions, transitions, *, constrained=True):
    if not constrained:
        return [max(sorted(set(row) | {"O"}), key=lambda tag: row.get(tag, 0.0)) for row in emissions]
    previous = {"^": 0.0}
    path = []
    for row in emissions:
        step, parents = {}, {}
        for tag in sorted(set(row) | {"O"}):
            if tag.startswith("I:"):
                eligible = (tag, "B:" + tag[2:])
            else:
                eligible = tuple(previous)
            candidates = [(previous[parent] + transitions.get(parent, {}).get(tag, 0.0), parent)
                          for parent in eligible if parent in previous]
            if candidates:
                score, parent = max(candidates)
                step[tag] = score + row.get(tag, 0.0)
                parents[tag] = parent
        path.append(parents)
        previous = step
    result = []
    tag = max(previous, key=previous.get)
    for parents in reversed(path):
        result.append(tag)
        tag = parents[tag]
    return result[::-1]


def decode_paths(emissions, transitions, *, quantity_spans=(), role_spans=(), width=MAX_TAG_PATHS):
    """Rank BIO paths with exact quantity and optional constituent anchors."""
    if type(width) is not int or not 1 <= width <= MAX_TAG_PATHS:
        raise ValueError('Invalid sequence path width')
    anchors = [("quantity", start, end) for start, end in quantity_spans]
    for role, start, end in role_spans:
        if role not in ROLES or role == "quantity":
            raise ValueError('Invalid constituent role')
        anchors.append((role, start, end))
    for _, start, end in anchors:
        if type(start) is not int or type(end) is not int or not 0 <= start < end <= len(emissions):
            raise ValueError('Anchors must be in range')
    fixed, closed = {}, {}
    boundary = 0
    for role, start, end in sorted(anchors, key=lambda item: item[1]):
        if start < boundary:
            raise ValueError('Anchors cannot overlap')
        fixed[start] = f'B:{role}'
        fixed.update((index, f'I:{role}') for index in range(start + 1, end))
        closed[end] = f'I:{role}'
        boundary = end

    previous = {'^': [(0.0, None)]}
    for index, row in enumerate(emissions):
        tags = [fixed[index]] if index in fixed else sorted((row.keys() | {'O'}) - {'B:quantity', 'I:quantity'})
        layer = {}
        for tag in tags:
            if tag == closed.get(index):
                continue
            eligible = (tag, 'B:' + tag[2:]) if tag.startswith('I:') else previous
            nodes = ((score + transitions.get(parent, {}).get(tag, 0.0), parent, node)
                     for parent in eligible for score, node in previous.get(parent, ()))
            best = nlargest(width, nodes, key=lambda item: (item[0], item[1]))
            if best:
                layer[tag] = [(score + row.get(tag, 0.0), (tag, node)) for score, _, node in best]
        previous = layer

    ranked = nlargest(width, (item for paths in previous.values() for item in paths), key=lambda item: item[0])
    result = []
    for score, node in ranked:
        path = []
        while node is not None:
            tag, node = node
            path.append(tag)
        result.append((score, path[::-1]))
    return result


def tagged_spans(tags):
    start, role = 0, None
    for index, tag in enumerate([*tags, "O"]):
        if role is not None and tag != "I:" + role:
            yield role, start, index
            role = None
        if tag.startswith("B:"):
            start, role = index, tag[2:]


def relation_features(text, start, end, first, last):
    context = "^" + text[start:first][-36:] + "◇" + text[last:end][:24] + "$"
    context = "".join(normalize("NFKC", context).casefold().split())
    return tuple(sorted({"bias", *(f"{n}:{context[i:i+n]}"
                                    for n in (1, 2, 3) for i in range(len(context) - n + 1))}))


def _anchor(text, first, last):
    return {"source": text[first:last], "start": first, "end": last}


def complete_scalar_bridge(text, first, end, operator, quantity):
    return (first <= operator["start"] < operator["end"] <= quantity["start"] < quantity["end"] <= end
            and not text[operator["end"]:quantity["start"]].strip()
            and not text[quantity["end"]:end].strip())


@dataclass(frozen=True)
class SequenceModel:
    weights: dict
    transitions: dict
    relations: dict
    digest: str

    def tag(self, text, *, constrained=True):
        return decode([emission(keys, self.weights) for keys in features(text)], self.transitions,
                      constrained=constrained)

    def tag_variants(self, text, quantity_spans, *, role_spans=(), width=MAX_TAG_PATHS):
        if len(text.encode()) > MAX_INPUT_BYTES:
            return []
        return decode_paths([emission(keys, self.weights) for keys in features(text)], self.transitions,
                            quantity_spans=quantity_spans, role_spans=role_spans, width=width)

    def readings(self, text, *, constrained=True):
        if len(text.encode()) > MAX_INPUT_BYTES:
            return []
        spans = list(tagged_spans(self.tag(text, constrained=constrained)))
        readings, contexts = [], {}
        start = 0
        for separator in [*re.finditer(_SEPARATORS, text), None]:
            end = separator.start() if separator else len(text)
            active = [(role, lo, hi) for role, lo, hi in spans if start <= lo < hi <= end]
            quantities = [(lo, hi) for role, lo, hi in active if role == "quantity"]
            # Context can carry across a comma, and never across a sentence boundary.
            # Build frames between consecutive quantities. New entity text after a previous
            # anchor starts a fresh frame at that anchor's end.
            for index, (lo, hi) in enumerate(quantities):
                left = quantities[index - 1][1] if index else start
                right = quantities[index + 1][0] if index + 1 < len(quantities) else end
                if index + 1 < len(quantities):
                    right = next((a for role, a, _ in active
                                  if hi <= a < right and role in {"subject", "metric", "reference", "operator"}), right)
                parts = {"quantity": _anchor(text, lo, hi)}
                for role, a, b in active:
                    if left <= a < b <= right and role != "quantity":
                        parts[role] = _anchor(text, a, b)
                scopes = {**contexts, **{role: parts[role] for role in SCOPE_ROLES if role in parts}}
                if separator and separator[0] in {"?", "？"} and "question" not in scopes:
                    scopes["question"] = _anchor(text, end, end + 1)
                scores = emission(relation_features(text, left, right, lo, hi), self.relations)
                label = max(LABELS, key=lambda item: scores.get(item, 0.0))
                reading = next((_STATUS[role] for role in ("question", "uncertainty", "hypothesis", "speaker", "guard")
                                if role in scopes), "direct")
                if reading in {"question", "estimated", "hypothetical", "reported"}:
                    label = "none"
                if right - left <= 400:
                    readings.append({**_anchor(text, left, right), "kind": label, "reading": reading,
                                     "parts": {role: anchor for role, anchor in parts.items() if role in PART_ROLES and role != "guard"},
                                     "scopes": _scope_nodes(scopes)})
                    if len(readings) > 96:
                        return []
            if not separator or separator[0] in _SENTENCE_END:
                contexts.clear()
            elif not quantities:
                contexts.update({role: _anchor(text, lo, hi) for role, lo, hi in active if role in SCOPE_ROLES})
            else:
                # Attribution and timing found inside a quantitative clause don't
                # implicitly carry across later coordinate clauses.
                contexts = {role: anchor for role, anchor in contexts.items() if role == "guard"}
            start = end + 1
        return readings

    def hybrid_readings(self, text, *, filter_overlap=True, qualify_unit_tails=False, extended_dimensions=False,
                        complete_quantity_frames=False):
        from .decision_structured_language import NONASSERTIVE, hypotheses

        if len(text.encode()) > MAX_INPUT_BYTES:
            return []
        learned = {_quantity_span(item): item for item in self.readings(text)}
        output = []
        for frame in hypotheses(text, qualify_unit_tails=qualify_unit_tails, extended_dimensions=extended_dimensions,
                                complete_quantity_frames=complete_quantity_frames):
            parts = dict(frame.parts)
            scopes = {role: anchor for role, anchor in parts.items() if role in SCOPE_ROLES}
            candidate = frame.candidate("none" if frame.scope in NONASSERTIVE else frame.cue or "none", frame.scope)
            other = learned.pop(_quantity_span(candidate), None)
            if other:
                for role, anchor in other["parts"].items():
                    if (role not in {"guard", "speaker"}
                            and candidate["start"] <= anchor["start"] < anchor["end"] <= candidate["end"]):
                        parts[role] = anchor
                for node in other["scopes"]:
                    role = node["kind"]
                    if role not in scopes:
                        scopes[role] = {key: node[key] for key in ("start", "end", "source")}
            if other and other["reading"] in NONASSERTIVE and frame.scope not in NONASSERTIVE:
                candidate.update(kind="none", reading=other["reading"])
            elif candidate["reading"] == "direct" and "guard" in scopes:
                candidate["reading"] = "conditional"
            output.append({**candidate, "parts": parts, "scopes": _scope_nodes(scopes)})
        fixed_spans = tuple(map(_quantity_span, output))
        for (first, end), candidate in learned.items():
            if not filter_overlap or not any(lo < end and first < hi for lo, hi in fixed_spans):
                output.append(candidate)
        return sorted(output, key=_quantity_span) if len(output) <= 96 else []

    def parse(self, raw):
        return self.hybrid_readings(raw.text)


def _scope_nodes(scopes):
    return [{"kind": name, **anchor} for name, anchor in sorted(scopes.items(), key=lambda pair: pair[1]["start"])]


def _quantity_span(item):
    anchor = item["parts"]["quantity"]
    return anchor["start"], anchor["end"]


def register_sequence(registry, model):
    spec = ParserSpec("sequence_zh", "0.15.0", "sha256:" + model.digest,
                      ("raw_character_roles", "composed_scopes", "open_frame_proposals"), MAX_INPUT_BYTES)
    registry.register(spec, model.parse)
    registry.enable(spec.key)


def load_sequence(data, digest):
    payload = json.loads(data)
    if (not isinstance(payload, dict) or set(payload) != {"schema", "weights", "transitions", "relations", "train_sha256"}
            or payload["schema"] != SCHEMA or not isinstance(payload["train_sha256"], str)
            or not re.fullmatch("[a-f0-9]{64}", payload["train_sha256"])):
        raise ValueError("Unsupported sequence model")
    for key, labels in (("weights", TAGS), ("transitions", TAGS), ("relations", set(LABELS))):
        table = payload[key]
        if not isinstance(table, dict):
            raise ValueError("Invalid sequence model table")
        for feature, row in table.items():
            if (not 1 <= len(feature) <= 64 or not isinstance(row, dict) or not row or not set(row) <= labels
                    or any(type(w) not in (float, int) or abs(w) > 1000 or not isfinite(w) for w in row.values())):
                raise ValueError("Invalid sequence model weights")
    return SequenceModel(payload["weights"], payload["transitions"], payload["relations"], digest)
