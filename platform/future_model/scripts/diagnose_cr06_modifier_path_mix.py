"""Test calibrated lattice quota replacement inside the character proposal budget."""

import argparse
from collections import Counter
import json
from math import comb
from pathlib import Path

from compare_cr03_modifier_pairwise import calibrate_preferences
from compare_cr03_modifier_proposal_budgets import calibrated_eligibility, gold_count, ranked_heads
from compare_cr03_modifier_switch_margins import CHAR_HASH, HASHES, calibration_qualifies
from diagnose_cr06_modifier_lattice_transfer import load_paths
from diagnose_cr06_modifier_tree_overlay import source_bindings
from diagnose_cr06_syntax_gates import LATTICE_HASH
from fit_cr03_modifier_eligibility import KINDS, train


QUOTAS = (0, 5, 10, 20)


def rows_from_paths(graphs):
    return [record[:3] for record in graphs]


def candidate_scores(graphs, kind, absolute, fitted):
    scorers, _, choices, _ = fitted
    modes = ranked_heads(rows_from_paths(graphs), kind, absolute, *choices[kind], scorers)
    result = []
    for proposal, (sentence, child, heads) in zip(modes["pairwise_rerank"], source_bindings(graphs, kind), strict=True):
        identity, _, _, path = graphs[sentence]
        words = path["words"]
        result.append(((identity, words[child][:2]), words[heads[proposal[-1]]][:2], proposal[1], absolute(proposal)))
    assert len(result) == len({row[0] for row in result})
    return sorted(result, key=lambda row: row[-1], reverse=True), modes["global_rerank"]


def mix(character, lattice, budget, portion):
    quota = budget * portion // 100
    selected = {key: (head, exact, "character") for key, head, exact, _ in character[:budget - quota]}
    for path, candidates in (("lattice", lattice), ("character", character[budget - quota:])):
        for key, head, exact, _ in candidates:
            if len(selected) == budget:
                break
            selected.setdefault(key, (head, exact, path))
    assert len(selected) == budget
    return selected


def compare_selection(baseline, selected):
    original_edges = {(key, head) for key, (head, exact, _) in baseline.items() if exact}
    actual_edges = {(key, head) for key, (head, exact, _) in selected.items() if exact}
    original = Counter(key[0] for key, _ in original_edges)
    actual = Counter(key[0] for key, _ in actual_edges)
    gained, lost = actual - original, original - actual
    wins, defeats = len(gained), len(lost)
    tail = sum(comb(wins + defeats, size) for size in range(wins, wins + defeats + 1))
    return {"proposals": len(selected), "exact": actual.total(),
            "lattice_proposals": sum(path == "lattice" for _, _, path in selected.values()),
            "lattice_exact": sum(exact for _, exact, path in selected.values() if path == "lattice"),
            "gained_arcs": len(actual_edges - original_edges), "lost_arcs": len(original_edges - actual_edges),
            "improved_sentences": wins, "worsened_sentences": defeats,
            "one_sided_sign_p": tail / 2 ** (wins + defeats)}


def exact_shortlist(graphs, kind):
    return {(identity, path["words"][child][:2], path["words"][head][:2])
            for identity, _, proposals, path in graphs
            for proposal, (child, head) in zip(proposals, path["bindings"], strict=True)
            if proposal[0] == kind and proposal[1]}


def compare(character, lattice, *, calibration_only):
    sources = (character, lattice)
    trained = [tuple(map(rows_from_paths, graphs[:2])) for graphs in sources]
    absolute = [train(fit, include_rank=True) for fit, _ in trained]
    pairwise = [calibrate_preferences(*parts) for parts in trained]
    scores = {}
    for kind in KINDS:
        char_cal, cal_global = candidate_scores(character[1], kind, absolute[0], pairwise[0])
        lattice_cal, _ = candidate_scores(lattice[1], kind, absolute[1], pairwise[1])
        threshold, details = calibrated_eligibility(cal_global, gold_count(trained[0][1], kind), absolute[0])
        cal_budget = details["proposals"]
        baseline = mix(char_cal, lattice_cal, cal_budget, 0)
        curve = {portion: compare_selection(baseline, mix(char_cal, lattice_cal, cal_budget, portion))
                 for portion in QUOTAS}
        eligible = [portion for portion in QUOTAS[1:]
                    if calibration_qualifies(curve[portion], len(KINDS) * (len(QUOTAS) - 1))]
        chosen = max(eligible, key=lambda portion: (curve[portion]["exact"], -portion)) if eligible else 0
        record = {"character_threshold": threshold, "selected_lattice_percent": chosen, "calibration": curve}
        scores[kind] = record
        if calibration_only:
            continue

        char_dev, dev_global = candidate_scores(character[2], kind, absolute[0], pairwise[0])
        lattice_dev, _ = candidate_scores(lattice[2], kind, absolute[1], pairwise[1])
        dev_budget = sum(absolute[0](proposal) >= threshold for proposal in dev_global)
        fixed = mix(char_dev, lattice_dev, dev_budget, 0)
        char_exact, lattice_exact = (exact_shortlist(graphs[2], kind) for graphs in sources)
        record["development"] = {
            "character": compare_selection(fixed, fixed),
            "selected": compare_selection(fixed, mix(char_dev, lattice_dev, dev_budget, chosen)),
            "shortlist_exact": {"shared": len(char_exact & lattice_exact),
                                "character_only": len(char_exact - lattice_exact),
                                "lattice_only": len(lattice_exact - char_exact)},
        }
    return scores


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("--calibration-only", action="store_true")
    args = parser.parse_args()
    character, lattice = load_paths(args.source, with_path=True)
    report = {"sha256": HASHES, "models": {"character": CHAR_HASH, "lattice": LATTICE_HASH},
              "sentences": list(map(len, character)), "lattice_quotas_percent": QUOTAS,
              "scores": compare(character, lattice, calibration_only=args.calibration_only)}
    print(json.dumps(report, sort_keys=True, indent=2))


if __name__ == "__main__":
    main()
