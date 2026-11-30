"""Compare original-versus-replacement head preferences on the pinned public split."""

import argparse
from collections import Counter
from fractions import Fraction
import json
from pathlib import Path

from compare_cr03_modifier_switch_margins import (
    CHAR_HASH, FAMILY_ALPHA, HASHES, MARGINS, MIN_DISCORDANT_SENTENCES, calibration_qualifies, evaluate,
    load_splits, paired_proposals,
)
from fit_cr03_modifier_eligibility import KINDS, train


def per_child(proposals):
    group = []
    for proposal in proposals:
        if proposal[-1] == 1 and group:
            yield group
            group = []
        group.append(proposal)
    if group:
        yield group


def structural_pair(original, alternative):
    distance_change = min(4, max(-4, alternative[6] - original[6]))
    return original[0], original[2:4], alternative[2:4], distance_change, alternative[-1]


def pos_and_structure(original, alternative):
    return (*structural_pair(original, alternative), original[4], original[5], alternative[5])


def fit_preferences(fit, features):
    counts, wins = Counter(), Counter()
    for _, _, proposals in fit:
        for original, *alternatives in per_child(proposals):
            for alternative in alternatives:
                if original[1] == alternative[1]:
                    continue
                key = features(original, alternative)
                counts[key] += 1
                wins[key] += alternative[1]

    def score(original, alternative):
        key = features(original, alternative)
        return Fraction(1 + wins[key], 4 + counts[key])

    return score, sum(counts.values())


def preferences(sentences, kind, score):
    result = []
    for _, _, proposals in sentences:
        sentence = []
        rows = (proposal for proposal in proposals if proposal[0] == kind)
        for original, *alternatives in per_child(rows):
            candidate, evidence = original, 0
            for alternative in alternatives:
                advantage = score(original, alternative) - Fraction(1, 2)
                if advantage > evidence:
                    candidate, evidence = alternative, advantage
            sentence.append((original, candidate, evidence))
        result.append(sentence)
    return result


def measure_preference(pairs, margin):
    exact_margin = None if margin is None else Fraction(str(margin))
    return {**evaluate(pairs, exact_margin), "margin": margin}


def calibrate_preferences(fit, calibration):
    scorers = {"structure": fit_preferences(fit, structural_pair),
               "pos_and_structure": fit_preferences(fit, pos_and_structure)}
    comparisons = len(scorers) * len(MARGINS) * len(KINDS)
    per_kind_curves, choices = {}, {}
    for kind in KINDS:
        curves = {}
        for name, (score, _) in scorers.items():
            calibration_pairs = preferences(calibration, kind, score)
            curves[name] = [measure_preference(calibration_pairs, margin) for margin in MARGINS]
        qualified = [(name, row) for name, curve in curves.items() for row in curve
                     if calibration_qualifies(row, comparisons)]
        if qualified:
            choice, row = max(qualified, key=lambda item: (
                item[1]["gained_arcs"] - item[1]["lost_arcs"], item[1]["margin"]
            ))
            choices[kind] = choice, row["margin"]
        else:
            choices[kind] = "fixed_top1", None
        per_kind_curves[kind] = curves
    return scorers, per_kind_curves, choices, comparisons


def compare(fit, calibration, development):
    scorers, curves, choices, comparisons = calibrate_preferences(fit, calibration)
    global_scorer = train(fit, include_rank=True)
    results = {}
    for kind in KINDS:
        global_pairs = paired_proposals(development, kind, global_scorer)
        dev_pairs = {name: preferences(development, kind, score) for name, (score, _) in scorers.items()}
        choice, margin = choices[kind]
        if margin is not None:
            selected = {"method": choice, **measure_preference(dev_pairs[choice], margin)}
        else:
            selected = {"method": "fixed_top1", **evaluate(global_pairs, None)}
        results[kind] = {
            "calibration": curves[kind], "fixed_top1": evaluate(global_pairs, None),
            "global_rerank": evaluate(global_pairs, 0.0),
            "pairwise_rerank": {name: measure_preference(pairs, 0.0) for name, pairs in dev_pairs.items()},
            "calibrated_pairwise": selected,
        }
    return comparisons, {name: count for name, (_, count) in scorers.items()}, results


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    args = parser.parse_args()
    fit, calibration, development = load_splits(args.source)
    comparisons, pair_counts, results = compare(fit, calibration, development)
    report = {
        "sha256": HASHES, "model_sha256": CHAR_HASH, "fit_sentences": len(fit), "calibration_sentences": len(calibration),
        "dev_sentences": len(development), "comparisons": comparisons, "discordant_fit_pairs": pair_counts,
        "minimum_discordant_sentences": MIN_DISCORDANT_SENTENCES, "family_alpha": FAMILY_ALPHA, "scores": results,
    }
    print(json.dumps(report, sort_keys=True, indent=2))


if __name__ == "__main__":
    main()
