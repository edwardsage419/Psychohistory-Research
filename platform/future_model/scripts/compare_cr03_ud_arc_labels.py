"""Fit small public-train arc classifiers and score fixed public development."""
import argparse
from collections import Counter, defaultdict
from hashlib import sha256
import json
from math import log
from pathlib import Path

from audit_cr01_ud_coordination import HASHES, NOMINAL, PREDICATE, split_sentences
from diagnose_cr06_ud_coordination import FAMILIES, gold_arcs

RADIUS = 4
OTHER = "OTHER"
LABELS = (OTHER, *FAMILIES)
TAGS = NOMINAL | PREDICATE


def examples(payload, *, include=None, groups=None, extend_cc=False):
    gold_counts = Counter()
    rows = []
    for identity, tokens, _ in split_sentences(payload):
        if include is not None and not include(identity):
            continue
        gold = {(child, head): label for child, head, _, label in gold_arcs(tokens)}
        gold_counts.update(gold.values())
        for child, _, row in sentence_examples(tokens, gold, extend_cc=extend_cc):
            rows.append(row)
            if groups is not None:
                groups.append((identity, child))
    return rows, gold_counts



def sentence_examples(tokens, gold, *, extend_cc=False):
    radius = 2 * RADIUS if extend_cc else RADIUS
    for child, (form, tag, actual_head, _) in tokens.items():
        if tag not in TAGS:
            continue
        for head in range(max(1, child - radius), min(len(tokens), child + radius) + 1):
            parent, parent_tag, _, _ = tokens[head]
            if child == head or parent_tag not in TAGS:
                continue
            lo, hi = sorted((child, head))
            between = [tokens[i] for i in range(lo + 1, hi)]
            extended = abs(child - head) > RADIUS
            if extended and not any(item[1] == "CCONJ" for item in between):
                continue
            lexical = (("child", form), ("head", parent),
                       ("connector_forms", tuple(item[0] for item in between if item[1] == "CCONJ")))
            structure = (("endpoint_pos", (tag, parent_tag)), ("offset", head - child),
                         ("between_pos", tuple(item[1] for item in between)),
                         ("has_punct", any(item[1] == "PUNCT" for item in between)))
            label = gold.get((child, head), OTHER)
            negative = "other_relation" if head == actual_head else "nonhead"
            if extended:
                negative = "extended"
            yield child, head, (lexical, structure, label, negative)


def fit_scores(rows, use_lexical, use_structure):
    label_counts = Counter()
    by_feature = defaultdict(Counter)
    for lexical, structure, label, _ in rows:
        label_counts[label] += 1
        keys = (lexical if use_lexical else ()) + (structure if use_structure else ())
        for key in keys:
            by_feature[key][label] += 1
    prior = {label: log(label_counts[label] / len(rows)) for label in LABELS}
    # Scores add log-smoothed feature likelihoods to the log class prior.
    corrections = {
        key: {label: log((counts[label] + 1) / (label_counts[label] + 1)) for label in LABELS}
        for key, counts in by_feature.items()
    }

    def scores(lexical, structure):
        keys = (lexical if use_lexical else ()) + (structure if use_structure else ())
        observed = [corrections[key] for key in keys if key in corrections]
        return {label: prior[label] + sum(item[label] for item in observed) for label in LABELS}

    return scores


def fit(rows, use_lexical, use_structure):
    scores = fit_scores(rows, use_lexical, use_structure)

    def predict(lexical, structure):
        values = scores(lexical, structure)
        return max(values, key=values.get)

    return predict


def score(rows, predict, gold_counts):
    proposed, correct, errors = Counter(), Counter(), Counter()
    for lexical, structure, expected, negative in rows:
        actual = predict(lexical, structure)
        if actual == OTHER:
            continue
        proposed[actual] += 1
        if actual == expected:
            correct[actual] += 1
        else:
            errors[negative if expected == OTHER else "wrong_target_class"] += 1
    return {"classes": {label: {"gold": gold_counts[label], "correct": correct[label], "proposed": proposed[label]}
                        for label in FAMILIES}, "false_categories": dict(errors)}


def summary(rows, gold):
    reachable = Counter(label for _, _, label, _ in rows if label != OTHER)
    negatives = Counter(negative for _, _, label, negative in rows if label == OTHER)
    return {"pairs": len(rows), "gold": dict(gold), "reachable": dict(reachable), "negatives": dict(negatives)}


def run(root):
    source = {name: (root / name).read_bytes() for name in HASHES}
    if {name: sha256(data).hexdigest() for name, data in source.items()} != HASHES:
        raise ValueError("UD source digest differs from pinned release")
    train, dev = (examples(source[f"zh_gsd-ud-{part}.conllu"]) for part in ("train", "dev"))
    controls = {"lexical": (True, False), "structural": (False, True), "combined": (True, True)}
    scores = {"always_other": score(dev[0], lambda *_: OTHER, dev[1])}
    scores.update({name: score(dev[0], fit(train[0], *features), dev[1]) for name, features in controls.items()})
    return {"source_hashes": HASHES, "radius": RADIUS, "train": summary(*train), "dev": summary(*dev), "scores": scores}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source_dir", type=Path)
    args = parser.parse_args()
    print(json.dumps(run(args.source_dir), sort_keys=True, indent=2))
