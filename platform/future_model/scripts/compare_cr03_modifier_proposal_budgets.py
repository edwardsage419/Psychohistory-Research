"""Compare calibrated modifier rankings at equal retained proposal counts."""

import argparse
from fractions import Fraction
import json
from pathlib import Path

from compare_cr03_modifier_pairwise import calibrate_preferences, preferences
from compare_cr03_modifier_switch_margins import CHAR_HASH, HASHES, load_splits, paired_proposals
from fit_cr03_modifier_eligibility import KINDS, THRESHOLDS, measure, train


def choose_heads(pairs, margin):
    return [alternative if margin is not None and improvement >= margin else original
            for sentence in pairs for original, alternative, improvement in sentence]


def ranked_heads(sentences, kind, absolute, method, margin, scorers):
    global_pairs = paired_proposals(sentences, kind, absolute)
    exact_margin = None if margin is None else Fraction(str(margin))
    relative_pairs = preferences(sentences, kind, scorers[method][0]) if margin is not None else global_pairs
    return {
        "fixed_top1": choose_heads(global_pairs, None),
        "global_rerank": choose_heads(global_pairs, 0.0),
        "pairwise_rerank": choose_heads(relative_pairs, exact_margin),
    }


def gold_count(sentences, kind):
    return sum(label == kind for _, gold, _ in sentences for _, _, label in gold)


def calibrated_eligibility(rows, gold, score):
    measured = [(threshold, measure(rows, lambda proposal: score(proposal) >= threshold)) for threshold in THRESHOLDS]
    return max(measured, key=lambda item: (2 * item[1]["exact"] / (item[1]["proposals"] + gold), item[0]))


def proposal_indices(rows, budget, score):
    return sorted(range(len(rows)), key=lambda index: score(rows[index]), reverse=True)[:budget]


def compare(fit, calibration, development):
    scorers, _, choices, _ = calibrate_preferences(fit, calibration)
    absolute = train(fit, include_rank=True)
    results = {}
    for kind in KINDS:
        method, margin = choices[kind]
        calibration_rows = ranked_heads(calibration, kind, absolute, method, margin, scorers)
        calibration_gold = gold_count(calibration, kind)
        thresholds = {name: calibrated_eligibility(rows, calibration_gold, absolute) for name, rows in calibration_rows.items()}
        development_rows = ranked_heads(development, kind, absolute, method, margin, scorers)
        budget = sum(absolute(proposal) >= thresholds["global_rerank"][0] for proposal in development_rows["global_rerank"])
        own_budget = {
            name: measure(rows, lambda proposal: absolute(proposal) >= thresholds[name][0])
            for name, rows in development_rows.items()
        }
        equal_budget = {
            name: measure([rows[index] for index in proposal_indices(rows, budget, absolute)], lambda _: True)
            for name, rows in development_rows.items()
        }
        assert equal_budget["global_rerank"] == own_budget["global_rerank"]
        assert all(row["proposals"] == budget for row in equal_budget.values())
        results[kind] = {
            "pairwise_method": method, "pairwise_margin": margin, "calibration_gold": calibration_gold,
            "development_gold": gold_count(development, kind), "equal_development_budget": budget,
            "calibration": {name: {"threshold": threshold, **row} for name, (threshold, row) in thresholds.items()},
            "development_at_own_threshold": own_budget, "development_at_equal_budget": equal_budget,
            "development_all_candidates": {name: measure(rows, lambda _: True) for name, rows in development_rows.items()},
        }
    return results


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    args = parser.parse_args()
    fit, calibration, development = load_splits(args.source)
    report = {
        "sha256": HASHES, "model_sha256": CHAR_HASH, "fit_sentences": len(fit),
        "calibration_sentences": len(calibration), "dev_sentences": len(development),
        "scores": compare(fit, calibration, development),
    }
    print(json.dumps(report, sort_keys=True, indent=2))


if __name__ == "__main__":
    main()
