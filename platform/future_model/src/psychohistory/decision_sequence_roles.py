"""Rank existing raw spans for the material roles in a quantity frame."""

from itertools import product
import json
import re

from .decision_cognition import _METRIC_WORD
from .decision_semantics import comparison
from .decision_sequence_language import _quantity_span, tagged_spans


ROLES = ("subject", "metric", "operator")
SCHEMA = "decision-role-boundary-ranking-zh-v1"
_OTHER_ROLES = {*ROLES, "quantity", "reference", "revision_marker", "modal", "negation", "postfix_operator"}
_COMPARISONS = {"upper_inclusive": "<=", "upper_strict": "<", "lower_inclusive": ">=", "lower_strict": ">"}
_SUBJECT_OPENERS = "请把将在据从向对因若望拟该本其我你他她"


def overlaps(left, right):
    return left["start"] < right["end"] and right["start"] < left["end"]


def span_options(role, row, structured_parts):
    current = row["parts"].get(role)
    earlier = structured_parts.get(role)
    options = [(0, current)]
    if (current and earlier and current != earlier
            and row["start"] <= earlier["start"] < earlier["end"] <= row["end"]
            and not overlaps(earlier, row["parts"]["quantity"])
            and not any(overlaps(earlier, scope) for scope in row["scopes"])):
        options.append((1, earlier))
    return options


def features(text, row, role, option):
    origin, anchor = option
    start, end = anchor["start"], anchor["end"]
    qstart, qend = _quantity_span(row)
    relative = max(qstart - end, start - qend, 0)
    before = end <= qstart
    adjacent = end == qstart or start == qend
    lower, upper = max(0, start - 1), min(len(text), end + 1)
    original_operator = row["parts"].get("operator")
    flags = [f"source:{origin}", f"width:{min(end-start, 6)}",
             f"quantity_side:{before}", f"distance:{min(relative, 7)}", f"adjacent:{adjacent}",
             f"possessive_edge:{'的' in text[lower:start] + text[end:upper]}",
             f"clause_edge:{start == row['start'] or end == row['end']}"]
    if role != "operator" and original_operator:
        flags.append(f"operator_edge:{end == original_operator['start']}")
    return tuple((role, flag) for flag in flags)


def rank_role_parts(text, row, structured_parts, weights):
    candidates = [span_options(role, row, structured_parts) for role in ROLES]
    if all(len(options) == 1 for options in candidates):
        return row
    ranked = []
    for combination in product(*candidates):
        parts = [anchor for _, anchor in combination if anchor]
        changed = any(origin for origin, _ in combination)
        if changed and any(overlaps(left, right) for i, left in enumerate(parts) for right in parts[i + 1:]):
            continue
        merit = sum(weights.get(key, 0) for role, item in zip(ROLES, combination) if item[1]
                    for key in features(text, row, role, item))
        ranked.append((merit, combination))
    _, best = max(ranked, key=lambda entry: entry[0])
    parts = {**row["parts"], **{role: item[1] for role, item in zip(ROLES, best) if item[0]}}
    return {**row, "parts": parts}


def _subject_edge(text, row, current, complete):
    first, end = complete["start"], complete["end"]
    return (first == row["start"] == current["start"] - 1 and end == current["end"]
            and text[first] not in _SUBJECT_OPENERS and text[end:end + 1] == "的")


def complete_nominal_parts(text, row, structured_parts):
    """Use structural owners and attributes at unambiguous source boundaries."""
    if row["reading"] != "direct":
        return row
    parts = dict(row["parts"])
    for role in ("subject", "metric"):
        options = span_options(role, row, structured_parts)
        if len(options) != 2:
            continue
        current, complete = (item[1] for item in options)
        if role == "subject":
            exact = _subject_edge(text, row, current, complete)
        else:
            operator = parts.get("operator")
            exact = (operator and complete["start"] == current["start"]
                     and complete["end"] == current["end"] + 1 and text[current["end"]] in "量率数度值价费时长重"
                     and complete["end"] == operator["start"])
        if exact and not any(overlaps(anchor, complete) for other, anchor in parts.items()
                             if other != role and other in {"operator", "subject", "metric", "reference"}):
            parts[role] = complete
    return {**row, "parts": parts}


def _boundary_expansions(text, row, structural):
    parts = row["parts"]
    for role in ROLES:
        options = span_options(role, row, structural)
        if len(options) != 2:
            continue
        old, wider = (option[1] for option in options)
        start, end = wider["start"], wider["end"]
        if not start <= old["start"] < old["end"] <= end:
            continue
        if role == "subject":
            if _subject_edge(text, row, old, wider):
                yield role, wider
        elif role == "metric":
            edge = old["end"] - start
            extends_metric = start == old["start"] and end > old["end"] and any(
                term.start() < edge < term.end() == end - start for term in _METRIC_WORD.finditer(wider["source"])
            )
            if (operator := parts.get("operator")) and end == operator["start"] and extends_metric:
                yield role, wider
        else:
            quantity = parts["quantity"]
            if end == quantity["start"] or start == quantity["end"]:
                expected = _COMPARISONS.get(row["kind"])
                if expected is None or comparison(wider["source"]) == expected:
                    yield role, wider


def reconcile_role_boundaries(text, items, frames, sequence):
    """Reconcile a checked quantity's neighboring roles by structural and sequence agreement."""
    spans = [_quantity_span(item) for item in items]
    if any(left[1] > right[0] for left, right in zip(spans, spans[1:])):
        return items
    choices = [list(_boundary_expansions(text, item, frames[span].parts)) if span in frames else []
               for item, span in zip(items, spans, strict=True)]
    if not any(choices):
        return items
    paths = [set(tagged_spans(path)) for _, path in sequence.tag_variants(text, spans)]
    if not paths:
        return items
    reconciled = []
    for row, alternatives in zip(items, choices, strict=True):
        parts = row["parts"]
        eligible = []
        for role, anchor in alternatives:
            start, end = anchor["start"], anchor["end"]
            if any(other != role and start < last and first < end for other, first, last in paths[0]):
                continue
            if not any(overlaps(anchor, other) for name, other in parts.items() if name != role and name in _OTHER_ROLES):
                eligible.append(((role, start, end), anchor))
        agreed = max(({key[0]: anchor for key, anchor in eligible if key in path} for path in paths), key=len)
        reconciled.append({**row, "parts": {**parts, **agreed}} if agreed else row)
    return reconciled


def load_role_weights(data):
    payload = json.loads(data)
    if (not isinstance(payload, dict) or set(payload) != {"schema", "training_receipt_sha256", "weights"}
            or payload["schema"] != SCHEMA or not isinstance(payload["weights"], list)
            or not isinstance(payload["training_receipt_sha256"], str)
            or not re.fullmatch(r"[a-f0-9]{64}", payload["training_receipt_sha256"])):
        raise ValueError("Unsupported role boundary model")
    weights = {}
    for entry in payload["weights"]:
        if (not isinstance(entry, list) or len(entry) != 3 or entry[0] not in ROLES
                or not isinstance(entry[1], str) or not 1 <= len(entry[1]) <= 64 or type(entry[2]) is not int
                or (entry[0], entry[1]) in weights):
            raise ValueError("Invalid or repeated role boundary weights")
        role, feature, value = entry
        weights[(role, feature)] = value
    return weights
