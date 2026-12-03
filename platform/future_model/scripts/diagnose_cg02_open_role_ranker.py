"""Compare a fitted material-role ranker with the unchanged incumbent."""

import argparse
from collections import Counter
from itertools import product
import json
from pathlib import Path

from diagnose_cg02_open_roles import FAMILIES, FIXED_COMPLEX, candidate_paths
from psychohistory.decision_structured_language import load_candidate
from train_v14_language import read_split, span
from train_v15_sequence import PATHS


ROLES = ("subject", "metric", "operator", "revision_marker")
EPOCHS = 8


def overlaps(left, right):
    return left[0] < right[1] and right[0] < left[1]


def role_features(role, anchor, *, text, row, current, structural, paths, quantity):
    yield role, "missing", anchor is None
    yield role, "baseline", anchor == current
    if anchor is None:
        return
    start, end = anchor
    yield role, "structural", anchor == structural
    yield role, "first", bool(paths and (role, start, end) in paths[0])
    path_count = sum((role, start, end) in path for path in paths)
    yield from ((role, "support", rank) for rank in range(1, path_count + 1))
    yield role, "width", min(8, end - start)
    yield role, "distance", min(6, max(quantity[0] - end, start - quantity[1], 0))
    yield role, "adjacency", end == quantity[0] or start == quantity[1]
    yield role, "left_dot", start == row["start"]
    yield role, "right_dot", end == row["end"]
    yield role, "left_possessive", text[start - 1:start] == "的"
    yield role, "right_possessive", text[end:end + 1] == "的"
    if role in {"operator", "revision_marker"}:
        yield role, "predicate", text[start:end]


def candidate_features(text, quantity, row, structure, paths):
    current = {role: span(row["parts"][role]) if role in row["parts"] else None for role in ROLES}
    structural = {role: span(structure[role]) if role in structure else None for role in ROLES}
    scopes = [span(scope) for scope in row["scopes"]]
    choices = {}
    for role in ROLES:
        counts = Counter((start, end) for path in paths for name, start, end in path if name == role)
        ordered = sorted(counts, key=lambda anchor: (-counts[anchor], anchor))
        additions = [anchor for anchor in (structural[role], *ordered)
                     if anchor is not None and anchor != current[role]
                     and row["start"] <= anchor[0] < anchor[1] <= row["end"] and not overlaps(quantity, anchor)
                     and not any(overlaps(anchor, scope) for scope in scopes)]
        choices[role] = tuple(dict.fromkeys((current[role], *additions[:4])))

    for values in product(*(choices[role] for role in ROLES)):
        assignment = dict(zip(ROLES, values, strict=True))
        anchored = [(role, anchor) for role, anchor in assignment.items() if anchor is not None]
        if assignment != current and any(
            overlaps(anchor, other) for index, (role, anchor) in enumerate(anchored) for name, other in anchored[index + 1:]
            if not (current[role] == anchor and current[name] == other) and {role, name} != {"operator", "revision_marker"}
        ):
            continue
        keys = [key for role, anchor in assignment.items() for key in role_features(
            role, anchor, text=text, row=row, current=current[role], structural=structural[role], paths=paths, quantity=quantity,
        )]
        subject, metric, operator = (assignment[role] for role in ("subject", "metric", "operator"))
        if subject and metric and subject[1] <= metric[0]:
            keys.append(("pair", "possessive", text[subject[1]:metric[0]].strip() == "的"))
        if metric and operator:
            keys.append(("pair", "operator_edge", metric[1] == operator[0]))
        yield keys, assignment, sum(assignment[role] != current[role] for role in ROLES)


def prepare(model, path):
    examples = []
    for row in read_split(path):
        incumbent, structural, paths = candidate_paths(model, row["text"])
        for gold in row["gold"]:
            quantity = gold["parts"]["quantity"]
            frame = incumbent.get(quantity)
            if frame is None:
                continue
            expected_parts = gold["parts"]
            context_exact = (frame["kind"], frame["reading"]) == (gold["label"], gold["scope"])
            context_exact &= all(role in frame["parts"] and span(frame["parts"][role]) == anchor
                                 for role, anchor in expected_parts.items() if role not in ROLES)
            alternatives = []
            for keys, reading, changes in candidate_features(row["text"], quantity, frame, structural.get(quantity, {}), paths):
                errors = sum(reading[role] != expected_parts[role] for role in ROLES if role in expected_parts)
                alternatives.append((keys, errors, changes))
            examples.append((row["family"], context_exact, alternatives))
    return examples


def score(pair, weights):
    return sum(weights[key] for key in pair[0])


def train(training):
    weights, summed = Counter(), Counter()
    for _ in range(EPOCHS):
        for _, _, alternatives in training:
            chosen = max(alternatives, key=lambda item: score(item, weights))
            target = min(alternatives, key=lambda item: (item[1], -score(item, weights), item[2]))
            if chosen[1] > target[1]:
                weights.update(target[0])
                weights.subtract(chosen[0])
            summed.update(weights)
    return summed


def measure(examples, weights):
    totals = Counter()
    wins, losses = [], []
    for label, context_exact, alternatives in examples:
        _, before, _ = alternatives[0]
        _, after, changes = max(alternatives, key=lambda pair: score(pair, weights))
        totals.update(before=not before and context_exact, after=not after and context_exact,
                      oracle=any(not item[1] for item in alternatives) and context_exact,
                      role_before=before, role_after=after, changes=changes)
        if after < before:
            wins.append(label)
        if after > before:
            losses.append(label)
    return {**totals, "wins": wins, "losses": losses}


def evaluate(model):
    training = prepare(model, PATHS[0])
    weights = train(training)
    return {"training_examples": len(training), "steps": EPOCHS * len(training), "features": len(weights),
            "training": measure(training, weights), "fixed": measure(prepare(model, FIXED_COMPLEX), weights),
            "author": measure(prepare(model, FAMILIES), weights)}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("model", type=Path)
    parser.add_argument("sha256")
    args = parser.parse_args()
    print(json.dumps(evaluate(load_candidate(args.model.resolve(), args.sha256)), ensure_ascii=False, indent=2))
