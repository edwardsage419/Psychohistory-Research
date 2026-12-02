"""Rank existing raw spans for the material roles in a quantity frame."""

from itertools import product
import json
import re

from .decision_sequence_language import _quantity_span


ROLES = ("subject", "metric", "operator")
SCHEMA = "decision-role-boundary-ranking-zh-v1"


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
