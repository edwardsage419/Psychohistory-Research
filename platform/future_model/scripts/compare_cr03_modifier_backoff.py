"""Compare leave-cell-out pooling for modifier heads on the pinned public split."""

import argparse
from collections import Counter
from functools import cache
import json
from pathlib import Path
from statistics import median

from compare_cr03_modifier_switch_margins import (
    CHAR_HASH, FAMILY_ALPHA, HASHES, MARGINS, MIN_DISCORDANT_SENTENCES, calibration_qualifies, evaluate,
    load_splits, paired_proposals,
)
from fit_cr03_modifier_eligibility import KINDS, key, train


PRIOR_COUNT = 10


def signature(proposal):
    return (*key(proposal), proposal[-1])


def without_distance(features):
    kind, adjacent, tree, child, head, _, rank = features
    return kind, adjacent, tree, child, head, rank


def pos_and_rank(features):
    kind, _, _, child, head, _, rank = features
    return kind, child, head, rank


def fit_counts(fit):
    counts, hits = Counter(), Counter()
    for _, _, proposals in fit:
        for proposal in proposals:
            features = signature(proposal)
            counts[features] += 1
            hits[features] += proposal[1]
    return counts, hits


def pooled_scorer(counts, hits, reduce):
    broad_counts, broad_hits = Counter(), Counter()
    for features, count in counts.items():
        parent = reduce(features)
        broad_counts[parent] += count
        broad_hits[parent] += hits[features]

    @cache
    def score(features):
        parent = reduce(features)
        count, exact = counts[features], hits[features]
        other_count, other_hits = broad_counts[parent] - count, broad_hits[parent] - exact
        prior = (1 + other_hits) / (PRIOR_COUNT + other_count)
        return (exact + PRIOR_COUNT * prior) / (PRIOR_COUNT + count)

    return lambda proposal: score(signature(proposal))


def support_summary(pairs, counts):
    switched = [counts[signature(after)] for sentence in pairs for _, after, _ in sentence if after[-1] != 1]
    return {"switched": len(switched), "unseen_exact_cell": switched.count(0),
            "median_exact_fit_proposals": median(switched) if switched else None}


def compare(fit, calibration, public_dev):
    exact_counts, exact_hits = fit_counts(fit)
    scorers = {
        "without_distance": pooled_scorer(exact_counts, exact_hits, without_distance),
        "pos_and_rank": pooled_scorer(exact_counts, exact_hits, pos_and_rank),
    }
    global_scorer = train(fit, include_rank=True)
    comparisons = len(scorers) * len(MARGINS) * len(KINDS)
    results = {}
    for kind in KINDS:
        global_pairs = paired_proposals(public_dev, kind, global_scorer)
        curves, development = {}, {}
        for name, score in scorers.items():
            calibration_pairs = paired_proposals(calibration, kind, score)
            curves[name] = [evaluate(calibration_pairs, margin) for margin in MARGINS]
            development[name] = paired_proposals(public_dev, kind, score)
        qualified = [(name, row) for name, curve in curves.items() for row in curve
                     if calibration_qualifies(row, comparisons)]
        if qualified:
            chosen, rule = max(qualified, key=lambda item: (
                item[1]["gained_arcs"] - item[1]["lost_arcs"], item[1]["margin"]
            ))
            selected = {"method": chosen, **evaluate(development[chosen], rule["margin"])}
        else:
            selected = {"method": "fixed_top1", **evaluate(global_pairs, None)}
        results[kind] = {
            "calibration": curves, "fixed_top1": evaluate(global_pairs, None),
            "global_rerank": evaluate(global_pairs, 0.0),
            "ungated_backoff": {name: evaluate(pairs, 0.0) for name, pairs in development.items()},
            "replacement_fit_support": {"global": support_summary(global_pairs, exact_counts),
                                        **{name: support_summary(pairs, exact_counts) for name, pairs in development.items()}},
            "calibrated_backoff": selected,
        }
    return results, comparisons


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    args = parser.parse_args()
    fit, calibration, public_dev = load_splits(args.source)
    results, comparisons = compare(fit, calibration, public_dev)
    result = {
        "sha256": HASHES, "model_sha256": CHAR_HASH, "fit_sentences": len(fit), "calibration_sentences": len(calibration),
        "dev_sentences": len(public_dev), "comparisons": comparisons, "minimum_discordant_sentences": MIN_DISCORDANT_SENTENCES,
        "family_alpha": FAMILY_ALPHA, "scores": results,
    }
    print(json.dumps(result, sort_keys=True, indent=2))


if __name__ == "__main__":
    main()
