"""Train a child-level ranking model on the fixed public GSD fit partition."""
import argparse
from collections import Counter
from hashlib import sha256
from itertools import groupby
import json
from pathlib import Path
from random import Random

from compare_cr03_head_competition import calibration_member, candidates, evaluate, threshold_for_precision
from compare_cr03_ud_arc_labels import FAMILIES, HASHES, OTHER, examples, fit_scores

EPOCHS = 3


def train_ranker(rows, groups, *, use_lexical):
    grouped = [[row for _, row in items]
               for _, items in groupby(zip(groups, rows, strict=True), key=lambda item: item[0])]
    weights, integral, last = Counter(), Counter(), Counter()
    step = 0

    def features(row, label):
        lexical, structure, _, _ = row
        return [(label, item) for item in (("bias", True), *structure, *(lexical if use_lexical else ()))]

    shuffled = list(range(len(grouped)))
    rng = Random(20261129)
    for _ in range(EPOCHS):
        rng.shuffle(shuffled)
        for index in shuffled:
            step += 1
            choices = grouped[index]
            gold_features = ()
            winning_features = ()
            best_score = 0
            for row in choices:
                for label in FAMILIES:
                    keys = features(row, label)
                    if label == row[2]:
                        assert not gold_features
                        gold_features = keys
                    value = sum(weights[key] for key in keys)
                    if value > best_score:
                        best_score, winning_features = value, keys
            if winning_features == gold_features:
                continue
            updates = Counter(gold_features)
            updates.subtract(winning_features)
            for key, delta in updates.items():
                if delta:
                    integral[key] += (step - last[key]) * weights[key]
                    last[key] = step
                    weights[key] += delta
    averaged = {key: (integral[key] + (step + 1 - last[key]) * weight) / step
                for key, weight in weights.items()}

    def score(lexical, structure):
        row = lexical, structure, None, None
        return {OTHER: 0, **{label: sum(averaged.get(key, 0) for key in features(row, label)) for label in FAMILIES}}

    return score, {"groups": len(grouped), "epochs": EPOCHS, "weights": len(averaged)}


def assess(score, calibration, dev):
    cal_rows, cal_gold, cal_groups = calibration
    dev_rows, dev_gold, dev_groups = dev
    calibration_proposals = list(candidates(cal_rows, cal_groups, score, compete=True))
    threshold = threshold_for_precision(calibration_proposals)
    dev_proposals = list(candidates(dev_rows, dev_groups, score, compete=True))
    return {"threshold": threshold,
            "calibration": evaluate(calibration_proposals, cal_gold, threshold),
            "one_head": evaluate(dev_proposals, dev_gold, 0),
            "calibrated": evaluate(dev_proposals, dev_gold, threshold)}


def run(root):
    source = {name: (root / name).read_bytes() for name in HASHES}
    if {name: sha256(data).hexdigest() for name, data in source.items()} != HASHES:
        raise ValueError("UD source digest differs from pinned release")
    train = source["zh_gsd-ud-train.conllu"]
    fit_groups, cal_groups, dev_groups = [], [], []
    fit_rows, _ = examples(train, include=lambda identity: not calibration_member(identity), groups=fit_groups)
    calibration = (*examples(train, include=calibration_member, groups=cal_groups), cal_groups)
    dev = (*examples(source["zh_gsd-ud-dev.conllu"], groups=dev_groups), dev_groups)
    arms = {}
    for lexical, name in ((False, "structure"), (True, "combined")):
        pair = fit_scores(fit_rows, lexical, True)
        ranker, training = train_ranker(fit_rows, fit_groups, use_lexical=lexical)
        arms[name] = {"pair": assess(pair, calibration, dev), "ranked": assess(ranker, calibration, dev),
                      "training": training}
    return {"source_hashes": HASHES, "fit_pairs": len(fit_rows), "scores": arms}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source_dir", type=Path)
    args = parser.parse_args()
    print(json.dumps(run(args.source_dir), sort_keys=True, indent=2))
