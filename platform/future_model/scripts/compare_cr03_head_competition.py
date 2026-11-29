"""Compare independent proposals with calibrated one-head competition."""
import argparse
from collections import Counter
from hashlib import sha256
from itertools import groupby
import json
from pathlib import Path

from compare_cr03_ud_arc_labels import FAMILIES, HASHES, OTHER, examples, fit_scores


def calibration_member(identity):
    return sha256(identity.encode()).digest()[0] < 51


def candidates(rows, groups, score_pair, *, compete):
    for _, grouped in groupby(zip(groups, rows, strict=True), key=lambda item: item[0]):
        candidates_for_child = []
        for _, (lexical, structure, expected, negative) in grouped:
            scores = score_pair(lexical, structure)
            label = max(FAMILIES, key=scores.__getitem__)
            margin = scores[label] - scores[OTHER]
            if margin > 0:
                candidates_for_child.append((margin, label, expected, negative))
        if not compete:
            yield from candidates_for_child
        elif candidates_for_child:
            ranked = sorted(candidates_for_child, key=lambda item: item[0], reverse=True)
            margin, label, expected, negative = ranked[0]
            runner_up = ranked[1][0] if len(ranked) > 1 else 0
            yield margin - runner_up, label, expected, negative


def threshold_for_precision(proposals):
    seen = hits = 0
    threshold = None
    for margin, items in groupby(sorted(proposals, reverse=True), key=lambda item: item[0]):
        group = list(items)
        seen += len(group)
        hits += sum(label == expected for _, label, expected, _ in group)
        if margin > 0 and seen >= 20 and 2 * hits >= seen:
            threshold = margin
    return threshold


def evaluate(proposals, gold, threshold):
    proposed, correct = Counter(), Counter()
    for margin, label, expected, _ in proposals:
        if threshold is not None and margin >= threshold:
            proposed[label] += 1
            correct[label] += int(label == expected)
    return {label: {"gold": gold[label], "correct": correct[label], "proposed": proposed[label]}
            for label in FAMILIES}


def run(root):
    source = {name: (root / name).read_bytes() for name in HASHES}
    if {name: sha256(data).hexdigest() for name, data in source.items()} != HASHES:
        raise ValueError("UD source digest differs from pinned release")
    train = source["zh_gsd-ud-train.conllu"]
    fit_rows, fit_gold = examples(train, include=lambda identity: not calibration_member(identity))
    cal_groups, dev_groups = [], []
    cal_rows, cal_gold = examples(train, include=calibration_member, groups=cal_groups)
    dev_rows, dev_gold = examples(source["zh_gsd-ud-dev.conllu"], groups=dev_groups)
    output = {}
    for name, lexical in (("structural", False), ("combined", True)):
        predict = fit_scores(fit_rows, lexical, True)
        cal = list(candidates(cal_rows, cal_groups, predict, compete=True))
        threshold = threshold_for_precision(cal)
        one_head = list(candidates(dev_rows, dev_groups, predict, compete=True))
        output[name] = {
            "independent": evaluate(candidates(dev_rows, dev_groups, predict, compete=False), dev_gold, 0),
            "one_head": evaluate(one_head, dev_gold, 0),
            "calibrated": evaluate(one_head, dev_gold, threshold),
            "calibration": evaluate(cal, cal_gold, threshold),
            "threshold": threshold,
        }
    return {"source_hashes": HASHES, "fit_pairs": len(fit_rows), "fit_gold": fit_gold,
            "calibration_pairs": len(cal_rows), "dev_pairs": len(dev_rows), "scores": output}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source_dir", type=Path)
    args = parser.parse_args()
    print(json.dumps(run(args.source_dir), sort_keys=True, indent=2))
