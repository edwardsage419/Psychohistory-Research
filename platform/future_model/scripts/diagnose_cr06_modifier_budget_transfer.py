"""Decompose same-budget modifier gains into head changes and changed children."""

import argparse
import json
from pathlib import Path

from compare_cr03_modifier_pairwise import calibrate_preferences
from compare_cr03_modifier_proposal_budgets import calibrated_eligibility, gold_count, proposal_indices, ranked_heads
from compare_cr03_modifier_switch_margins import CHAR_HASH, HASHES, load_splits
from fit_cr03_modifier_eligibility import KINDS, train


def evidence(rows):
    return {
        "exact_arcs": len(rows),
        "adjacent_de": sum(row[2] for row in rows),
        "predicted_parent_of_de": sum(row[3] for row in rows),
        "both_de_signals": sum(row[2] and row[3] for row in rows),
        "head_within_two_tokens": sum(row[6] <= 2 for row in rows),
    }


def decompose(before, after, budget, score):
    old_positions = set(proposal_indices(before, budget, score))
    new_positions = set(proposal_indices(after, budget, score))
    assert len(old_positions) == len(new_positions) == budget
    assert all(old[0] == new[0] and old[2:5] == new[2:5] and old[7] == new[7]
               for old, new in zip(before, after, strict=True))
    common = old_positions & new_positions
    gained_heads = [after[index] for index in common if after[index][1] and not before[index][1]]
    lost_heads = [before[index] for index in common if before[index][1] and not after[index][1]]
    added = [after[index] for index in new_positions - old_positions if after[index][1]]
    removed = [before[index] for index in old_positions - new_positions if before[index][1]]
    old_exact = sum(before[index][1] for index in old_positions)
    new_exact = sum(after[index][1] for index in new_positions)
    assert new_exact - old_exact == len(gained_heads) - len(lost_heads) + len(added) - len(removed)
    assert all(before[index][-1] != after[index][-1] for index in common
               if before[index][1] != after[index][1])
    return {
        "proposal_budget": budget, "global_exact": old_exact, "pairwise_exact": new_exact,
        "shared_children": len(common), "changed_heads_among_shared": sum(before[i][-1] != after[i][-1] for i in common),
        "newly_proposed_children": len(new_positions - old_positions), "removed_children": len(old_positions - new_positions),
        "shared_child_gains": evidence(gained_heads), "shared_child_losses": evidence(lost_heads),
        "new_child_gains": evidence(added), "removed_child_losses": evidence(removed),
    }


def compare(fit, calibration, development):
    scorers, _, choices, _ = calibrate_preferences(fit, calibration)
    absolute = train(fit, include_rank=True)
    results = {}
    for kind in KINDS:
        method, margin = choices[kind]
        cal = ranked_heads(calibration, kind, absolute, method, margin, scorers)
        threshold, _ = calibrated_eligibility(cal["global_rerank"], gold_count(calibration, kind), absolute)
        dev = ranked_heads(development, kind, absolute, method, margin, scorers)
        before, after = dev["global_rerank"], dev["pairwise_rerank"]
        budget = sum(absolute(proposal) >= threshold for proposal in before)
        results[kind] = decompose(before, after, budget, absolute)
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
