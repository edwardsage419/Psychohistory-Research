"""Compare conservative modifier-head replacements on the pinned public split."""

import argparse
from hashlib import sha256
import json
from math import comb
from pathlib import Path

from compare_cr03_modifier_eligibility import CHAR_HASH, HASHES, ROOT, sentence_proposals
from fit_cr03_modifier_eligibility import KINDS, rerank, train
from psychohistory.decision_syntax_characters import character_words, load_character_model


MARGINS = (0.00, 0.02, 0.05, 0.10, 0.15, 0.20)
MIN_DISCORDANT_SENTENCES = 10
FAMILY_ALPHA = 0.05


def paired_proposals(sentences, kind, predict):
    pairs = []
    for _, _, proposals in sentences:
        rows = [proposal for proposal in proposals if proposal[0] == kind]
        original = [row for row in rows if row[-1] == 1]
        updated = list(rerank(rows, predict))
        pairs.append([
            (before, after, predict(after) - predict(before))
            for before, after in zip(original, updated, strict=True)
        ])
    return pairs


def evaluate(pairs, margin):
    original_hits = selected_hits = swaps = gains = losses = wins = defeats = total = 0
    for sentence in pairs:
        delta = 0
        for original, proposed, improvement in sentence:
            changed = margin is not None and proposed[-1] != 1 and improvement >= margin
            selected = proposed if changed else original
            change = selected[1] - original[1]
            delta += change
            total += 1
            original_hits += original[1]
            selected_hits += selected[1]
            swaps += changed
            gains += change > 0
            losses += change < 0
        wins += delta > 0
        defeats += delta < 0
    discordant = wins + defeats
    one_sided_sign_test = sum(comb(discordant, count) for count in range(wins, discordant + 1)) / (2 ** discordant)
    return {
        "margin": margin, "children": total, "original_hits": original_hits, "hits": selected_hits,
        "swaps": swaps, "gained_arcs": gains, "lost_arcs": losses,
        "improved_sentences": wins, "worsened_sentences": defeats, "one_sided_sign_p": one_sided_sign_test,
    }


def calibration_qualifies(row, comparisons):
    return (row["improved_sentences"] + row["worsened_sentences"] >= MIN_DISCORDANT_SENTENCES
            and row["gained_arcs"] > row["lost_arcs"]
            and row["one_sided_sign_p"] <= FAMILY_ALPHA / comparisons)


def compare(fit, calibration, public_dev):
    predict = train(fit, include_rank=True)
    results = {}
    for kind in KINDS:
        calibration_pairs = paired_proposals(calibration, kind, predict)
        curve = [evaluate(calibration_pairs, margin) for margin in MARGINS]
        admissible = [row for row in curve if calibration_qualifies(row, len(MARGINS) * len(KINDS))]
        selected_margin = (
            max(admissible, key=lambda row: (row["gained_arcs"] - row["lost_arcs"], row["margin"]))["margin"]
            if admissible else None
        )
        development_pairs = paired_proposals(public_dev, kind, predict)
        results[kind] = {
            "calibration_curve": curve, "selected_margin": selected_margin,
            "fixed_top1": evaluate(development_pairs, None),
            "unrestricted_rerank": evaluate(development_pairs, 0.0),
            "conservative_rerank": evaluate(development_pairs, selected_margin),
        }
    return results


def fold_id(sentence_id):
    return int.from_bytes(sha256(sentence_id.encode()).digest()[:2], "big") % 5


def load_source(source_root):
    source = {name: (source_root / name).read_bytes() for name in HASHES}
    assert {name: sha256(raw).hexdigest() for name, raw in source.items()} == HASHES
    return source


def split_proposals(source, model, *, segmenter=character_words, with_path=False):
    fit, calibration = [], []
    for row in sentence_proposals(source["zh_gsd-ud-train.conllu"], model, top_k=3, segmenter=segmenter,
                                  with_path=with_path):
        (calibration if fold_id(row[0]) == 0 else fit).append(row)
    public_dev = list(sentence_proposals(source["zh_gsd-ud-dev.conllu"], model, top_k=3, segmenter=segmenter,
                                         with_path=with_path))
    return fit, calibration, public_dev


def load_splits(source_root):
    source = load_source(source_root)
    model = load_character_model(ROOT / "models/v15_ud_characters.json.gz", CHAR_HASH)
    return split_proposals(source, model)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    args = parser.parse_args()
    fit, calibration, public_dev = load_splits(args.source)
    report = {
        "sha256": HASHES, "model_sha256": CHAR_HASH, "fit_sentences": len(fit), "calibration_sentences": len(calibration),
        "dev_sentences": len(public_dev), "minimum_discordant_sentences": MIN_DISCORDANT_SENTENCES, "family_alpha": FAMILY_ALPHA,
        "scores": compare(fit, calibration, public_dev),
    }
    print(json.dumps(report, sort_keys=True, indent=2))


if __name__ == "__main__":
    main()
