"""Replay the modifier pipeline on five public-training evaluation folds."""

import argparse
from hashlib import sha256
import json
from pathlib import Path

from compare_cr03_modifier_eligibility import CHAR_HASH, HASHES, ROOT, sentence_proposals
from compare_cr03_modifier_proposal_budgets import compare
from compare_cr03_modifier_switch_margins import fold_id
from fit_cr03_modifier_eligibility import KINDS
from psychohistory.decision_syntax_characters import load_character_model


GROUPS = 5
TRAIN_NAME = "zh_gsd-ud-train.conllu"


def rotate(groups):
    rows = []
    for evaluation_index, evaluation in enumerate(groups):
        calibration_index = (evaluation_index + 1) % GROUPS
        calibration = groups[calibration_index]
        fit = [row for index, group in enumerate(groups) if index not in {evaluation_index, calibration_index}
               for row in group]
        scores = {}
        for kind, result in compare(fit, calibration, evaluation).items():
            budget = result["development_at_equal_budget"]
            scores[kind] = {
                "equal_budget": result["equal_development_budget"], "fixed_exact": budget["fixed_top1"]["exact"],
                "global_exact": budget["global_rerank"]["exact"], "pairwise_exact": budget["pairwise_rerank"]["exact"],
                "pairwise_method": result["pairwise_method"], "pairwise_margin": result["pairwise_margin"],
            }
        rows.append({"evaluation_fold": evaluation_index, "calibration_fold": calibration_index,
                     "fit_sentences": len(fit), "calibration_sentences": len(calibration),
                     "evaluation_sentences": len(evaluation), "scores": scores})
    return rows


def totals(folds):
    result = {}
    for kind in KINDS:
        rows = [fold["scores"][kind] for fold in folds]
        counts = {key: sum(row[key] for row in rows)
                  for key in ("equal_budget", "fixed_exact", "global_exact", "pairwise_exact")}
        result[kind] = {
            **counts, "folds_improved": sum(row["pairwise_exact"] > row["global_exact"] for row in rows),
            "folds_tied": sum(row["pairwise_exact"] == row["global_exact"] for row in rows),
            "folds_worsened": sum(row["pairwise_exact"] < row["global_exact"] for row in rows),
        }
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    args = parser.parse_args()
    raw = (args.source / TRAIN_NAME).read_bytes()
    assert sha256(raw).hexdigest() == HASHES[TRAIN_NAME]
    model = load_character_model(ROOT / "models/v15_ud_characters.json.gz", CHAR_HASH)
    groups = [[] for _ in range(GROUPS)]
    for row in sentence_proposals(raw, model, top_k=3):
        groups[fold_id(row[0])].append(row)
    assert len({row[0] for group in groups for row in group}) == sum(map(len, groups))
    folds = rotate(groups)
    result = {"train_sha256": HASHES[TRAIN_NAME], "model_sha256": CHAR_HASH, "folds": folds, "totals": totals(folds)}
    print(json.dumps(result, sort_keys=True, indent=2))


if __name__ == "__main__":
    main()
