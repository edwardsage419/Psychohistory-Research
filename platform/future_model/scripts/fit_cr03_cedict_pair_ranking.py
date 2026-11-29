"""Fit equal-budget endpoint pair ranking on fixed public training sentences."""
import argparse
from collections import Counter, defaultdict
from hashlib import sha256
import json
from math import log
from pathlib import Path

from audit_cr01_cedict_spans import ARCHIVE_HASH, load_cedict_forms
from audit_cr01_ud_coordination import HASHES
from audit_cr06_cedict_script_coverage import learned_markers
from compare_cr06_cedict_context import author_rows, public_rows
from compare_cr06_cedict_offsets import gap, phrase_proposals, proposals
from diagnose_cr06_syntax_gates import CHAR_HASH, ROOT
from psychohistory.decision_syntax_characters import character_words, load_character_model
from psychohistory.decision_syntax_zh import rank_heads, rooted_heads


def rows(source, dictionary, markers, model):
    for text, gold in source:
        tokens = character_words(text, model)
        candidates = phrase_proposals(tokens, proposals(text, dictionary, markers, 2))
        by_marker = defaultdict(list)
        if candidates:
            tags = ("ROOT", *(word[2] for word in tokens))
            scores = rank_heads(tags, model["arcs"])
            heads = rooted_heads(scores)
            marker_indices = {word[:2]: index for index, word in enumerate(tokens, 1)}
            end_indices = {word[1]: index for index, word in enumerate(tokens, 1)}
            for item in sorted(candidates):
                marker, child, head = item
                marker_index = marker_indices[marker]
                child_index, head_index = end_indices[child[1]], end_indices[head[1]]
                features = (
                    ("shape", marker[0] - head[1], child[0] - marker[1],
                     min(child[1] - child[0], 4), min(head[1] - head[0], 4)),
                    ("tags", text[slice(*marker)], tags[child_index], tags[head_index]),
                    ("links", heads[marker_index - 1] == child_index, heads[child_index - 1] == head_index),
                )
                by_marker[marker].append((item, item in gold, features))
        yield sha256(text.encode()).hexdigest(), len(gold), list(by_marker.values())


def fit(training):
    positives, negatives = Counter(), Counter()
    for _, _, groups in training:
        for group in groups:
            for _, exact, features in group:
                (positives if exact else negatives).update(features)
    keys = sorted(positives.keys() | negatives.keys())
    weights = [(key, positives[key], negatives[key]) for key in keys]
    digest = sha256(json.dumps(weights, ensure_ascii=False).encode()).hexdigest()

    def value(row, width):
        return sum(log((positives[key] + 1) / (negatives[key] + 4)) for key in row[2][:width])

    return value, digest


def score(dataset, rank):
    counts = Counter()
    for _, gold, groups in dataset:
        counts["gold"] += gold
        for group in groups:
            winner = min(group, key=lambda row: (-rank(row), gap(row[0]), row[0]))
            counts.update(proposed=1, exact=winner[1], possible=any(row[1] for row in group))
    return counts


def selection_rows(dataset, rank):
    observations = []
    for _, _, groups in dataset:
        for group in groups:
            scored = sorted(((rank(row), row) for row in group),
                            key=lambda pair: (-pair[0], gap(pair[1][0]), pair[1][0]))
            best_score, best = scored[0]
            margin = best_score - scored[1][0] if len(scored) > 1 else 0.0
            observations.append((best_score, margin, best[1], any(row[1] for row in group)))
    return sum(gold for _, gold, _ in dataset), observations


def abstention_score(dataset, feature, threshold):
    gold, observations = dataset
    counts = Counter(gold=gold, groups=len(observations), proposed=0, exact=0,
                     no_exact_candidate=0, ranking_error=0, rejected_exact=0)
    for observation in observations:
        _, _, exact, possible = observation
        if observation[feature] >= threshold:
            counts.update(proposed=1, exact=exact, no_exact_candidate=not possible,
                          ranking_error=possible and not exact)
        else:
            counts["rejected_exact"] += exact
    return counts


def calibrate_abstention(calibration, development, authored, rank):
    splits = {name: selection_rows(dataset, rank) for name, dataset in
              (("calibration", calibration), ("public", development), ("authored", authored))}
    output = {"always": {name: abstention_score(dataset, 0, float("-inf")) for name, dataset in splits.items()},
              "singleton_groups": {name: sum(len(group) == 1 for _, _, groups in dataset for group in groups)
                                   for name, dataset in (("calibration", calibration), ("public", development),
                                                         ("authored", authored))}}
    for feature, method in enumerate(("absolute_score", "runner_up_margin")):
        thresholds = sorted({row[feature] for row in splits["calibration"][1]})
        curve = [(threshold, abstention_score(splits["calibration"], feature, threshold))
                 for threshold in thresholds]
        threshold, _ = max(curve, key=lambda item: (
            2 * item[1]["exact"] / (item[1]["gold"] + item[1]["proposed"]), item[0]
        ))
        output[method] = {"threshold": threshold, **{
            name: abstention_score(dataset, feature, threshold) for name, dataset in splits.items()
        }}
    return output


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("source", type=Path)
    parser.add_argument("--abstention", action="store_true")
    args = parser.parse_args()
    corpora = {split: (args.source / f"zh_gsd-ud-{split}.conllu").read_bytes() for split in ("train", "dev")}
    if any(sha256(raw).hexdigest() != HASHES[f"zh_gsd-ud-{name}.conllu"] for name, raw in corpora.items()):
        raise ValueError("Public input digest mismatch")
    forms, _ = load_cedict_forms(args.archive)
    dictionary = forms["simplified"] | forms["traditional"]
    markers = learned_markers(public_rows(corpora["train"]))
    model = load_character_model(ROOT / "models/v15_ud_characters.json.gz", CHAR_HASH)
    training, calibration = [], []
    for example in rows(public_rows(corpora["train"]), dictionary, markers, model):
        (calibration if int(example[0][:4], 16) % 5 == 0 else training).append(example)
    value, digest = fit(training)
    development = list(rows(public_rows(corpora["dev"]), dictionary, markers, model))
    authored = list(rows(author_rows(), dictionary, markers, model))
    arms = {"nearest": lambda _: 0, "geometry": lambda row: value(row, 1),
            "context": lambda row: value(row, 3)}
    results = {name: {split: score(dataset, rank) for split, dataset in
                      (("calibration", calibration), ("public", development), ("authored", authored))}
               for name, rank in arms.items()}
    selected = max(arms, key=lambda name: results[name]["calibration"]["exact"])
    receipt = {"dictionary_sha256": ARCHIVE_HASH, "model_sha256": CHAR_HASH, "weights_sha256": digest,
               "fit_sentences": len(training), "calibration_sentences": len(calibration),
               "selected_on_calibration": selected, "results": results}
    if args.abstention:
        receipt["abstention"] = calibrate_abstention(calibration, development, authored, arms[selected])
    print(json.dumps(receipt, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
