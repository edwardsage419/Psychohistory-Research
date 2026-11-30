"""Compare modifier head agreement with five disjoint, equal-total-data fits."""

import argparse
from functools import cache
from hashlib import sha256
import json
from pathlib import Path

from compare_cr03_modifier_switch_margins import (
    CHAR_HASH, FAMILY_ALPHA, HASHES, MIN_DISCORDANT_SENTENCES, evaluate, load_splits, paired_proposals,
)
from fit_cr03_modifier_eligibility import KINDS, train


GROUPS = 5
VOTE_THRESHOLDS = (3, 4, 5)


def fit_groups(fit):
    groups = [[] for _ in range(GROUPS)]
    for row in fit:
        digest = sha256((row[0] + ":modifier-agreement").encode()).digest()
        groups[int.from_bytes(digest[:2], "big") % GROUPS].append(row)
    models = [train(group, include_rank=True) for group in groups]

    @cache
    def scores(proposal):
        return tuple(predict(proposal) for predict in models)

    return [len(group) for group in groups], scores


def vote_pairs(sentences, kind, scores):
    def mean(proposal):
        return sum(scores(proposal)) / GROUPS

    return [
        [(original, replacement, sum(new > old for old, new in zip(scores(original), scores(replacement), strict=True)))
         for original, replacement, _ in sentence]
        for sentence in paired_proposals(sentences, kind, mean)
    ]


def compare_votes(pairs, minimum_votes):
    result = evaluate(pairs, minimum_votes)
    del result["margin"]
    return {"minimum_votes": minimum_votes, **result}


def compare(fit, calibration, public_dev):
    group_sizes, scores = fit_groups(fit)
    global_predict = train(fit, include_rank=True)
    results = {}
    for kind in KINDS:
        calibration_pairs = vote_pairs(calibration, kind, scores)
        curve = [compare_votes(calibration_pairs, threshold) for threshold in VOTE_THRESHOLDS]
        eligible = [row for row in curve
                    if row["improved_sentences"] + row["worsened_sentences"] >= MIN_DISCORDANT_SENTENCES
                    and row["gained_arcs"] > row["lost_arcs"]
                    and row["one_sided_sign_p"] <= FAMILY_ALPHA / (len(VOTE_THRESHOLDS) * len(KINDS))]
        selected = (max(eligible, key=lambda row: (row["gained_arcs"] - row["lost_arcs"], row["minimum_votes"]))["minimum_votes"]
                    if eligible else None)
        development_pairs = vote_pairs(public_dev, kind, scores)
        global_pairs = paired_proposals(public_dev, kind, global_predict)
        results[kind] = {
            "calibration_curve": curve, "selected_vote_threshold": selected,
            "original_top1": compare_votes(development_pairs, None),
            "global_rerank": evaluate(global_pairs, 0.0),
            "ungated_mean_rerank": compare_votes(development_pairs, 0),
            "calibrated_agreement": compare_votes(development_pairs, selected),
        }
    return group_sizes, results


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    args = parser.parse_args()
    fit, calibration, public_dev = load_splits(args.source)
    groups, results = compare(fit, calibration, public_dev)
    assert sum(groups) == len(fit)
    result = {
        "sha256": HASHES, "model_sha256": CHAR_HASH, "fit_sentences": len(fit), "group_sizes": groups,
        "calibration_sentences": len(calibration), "dev_sentences": len(public_dev),
        "minimum_discordant_sentences": MIN_DISCORDANT_SENTENCES, "family_alpha": FAMILY_ALPHA, "scores": results,
    }
    print(json.dumps(result, sort_keys=True, indent=2))


if __name__ == "__main__":
    main()
