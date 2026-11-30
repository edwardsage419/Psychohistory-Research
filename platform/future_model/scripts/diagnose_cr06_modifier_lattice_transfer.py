"""Compare frozen character preferences and refitted lattice preferences at fixed proposal counts."""

import argparse
from hashlib import sha256
import json
from pathlib import Path

from compare_cr03_modifier_pairwise import calibrate_preferences
from compare_cr03_modifier_proposal_budgets import calibrated_eligibility, gold_count, proposal_indices, ranked_heads
from compare_cr03_modifier_switch_margins import CHAR_HASH, HASHES, ROOT, load_source, split_proposals
from diagnose_cr06_syntax_gates import LATTICE_HASH
from fit_cr03_modifier_eligibility import KINDS, measure, train
from psychohistory.decision_syntax_characters import load_character_model
from psychohistory.decision_syntax_zh import segment


def score_paths(fit, calibration, development, fitted_by_path):
    absolute = train(fit, include_rank=True)
    result = {}
    for kind in KINDS:
        calibration_gold = gold_count(calibration, kind)
        by_path, choices = {}, {}
        for path, (scorers, _, selected, _) in fitted_by_path.items():
            method, margin = selected[kind]
            choices[path] = {"method": method, "margin": margin}
            by_path[path] = ranked_heads(development, kind, absolute, method, margin, scorers)

        baseline = by_path["same"]["global_rerank"]
        initial = by_path["same"]["fixed_top1"]
        scorers, _, chosen, _ = fitted_by_path["same"]
        calibration_rows = ranked_heads(calibration, kind, absolute, *chosen[kind], scorers)["global_rerank"]
        threshold, _ = calibrated_eligibility(calibration_rows, calibration_gold, absolute)
        native_budget = sum(absolute(proposal) >= threshold for proposal in baseline)
        rows = {"fixed_top1": initial, "global_rerank": baseline,
                **{name + "_pairwise": modes["pairwise_rerank"] for name, modes in by_path.items()}}
        assert len({len(proposals) for proposals in rows.values()}) == 1
        result[kind] = {"choices": choices, "threshold": threshold, "native_budget": native_budget, "rows": rows,
                        "gold": gold_count(development, kind),
                        "top3_exact_candidates": sum(proposal[1] for _, _, proposals in development
                                                     for proposal in proposals if proposal[0] == kind)}
    return absolute, result


def compare(character, lattice):
    for left, right in zip(character, lattice, strict=True):
        assert [(identity, gold) for identity, gold, _ in left] == [(identity, gold) for identity, gold, _ in right]

    character_fitted = calibrate_preferences(*character[:2])
    lattice_fitted = calibrate_preferences(*lattice[:2])
    paths = {
        "character": score_paths(*character, {"same": character_fitted}),
        "lattice": score_paths(*lattice, {"same": lattice_fitted, "character": character_fitted}),
    }
    for absolute, scores in paths.values():
        for kind, record in scores.items():
            rows = record.pop("rows")
            budgets = {"same_path": record["native_budget"],
                       "common": min(path_scores[kind]["native_budget"] for _, path_scores in paths.values())}
            record["at_budget"] = {}
            for name, budget in budgets.items():
                record["at_budget"][name] = {
                    method: measure([proposals[index] for index in proposal_indices(proposals, budget, absolute)],
                                    lambda _: True)
                    for method, proposals in rows.items()
                }
                assert all(row["proposals"] == budget for row in record["at_budget"][name].values())
    return {name: scores for name, (_, scores) in paths.items()}


def load_paths(source_root, *, with_path=False):
    source = load_source(source_root)
    character_model = load_character_model(ROOT / "models/v15_ud_characters.json.gz", CHAR_HASH)
    lattice_raw = (ROOT / "models/v15_ud_zh.json").read_bytes()
    assert sha256(lattice_raw).hexdigest() == LATTICE_HASH
    return (split_proposals(source, character_model, with_path=with_path),
            split_proposals(source, json.loads(lattice_raw), segmenter=segment, with_path=with_path))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    args = parser.parse_args()
    character, lattice = load_paths(args.source)
    report = {"sha256": HASHES, "models": {"character": CHAR_HASH, "lattice": LATTICE_HASH},
              "sentences": list(map(len, character)), "scores": compare(character, lattice)}
    print(json.dumps(report, sort_keys=True, indent=2))


if __name__ == "__main__":
    main()
