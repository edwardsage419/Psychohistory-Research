"""Replay public head rankers on frozen predicted tokens and POS."""
import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path

from audit_cr01_ud_coordination import split_sentences
from compare_cr03_head_competition import calibration_member, candidates, evaluate, threshold_for_precision
from compare_cr03_ranked_heads import train_ranker
from compare_cr03_ud_arc_labels import HASHES, OTHER, TAGS, examples, sentence_examples
from diagnose_cr06_syntax_gates import CHAR_HASH, LATTICE_HASH, ROOT
from diagnose_cr06_ud_coordination import gold_arcs
from psychohistory.decision_syntax_characters import character_words, load_character_model
from psychohistory.decision_syntax_zh import segment


def predicted_examples(payload, tokenize, *, extend_cc=False):
    rows, groups = [], []
    total, aligned, tagged, reachable = Counter(), Counter(), Counter(), Counter()
    for identity, original, _ in split_sentences(payload):
        spans, forms, cursor = {}, [], 0
        for index, (form, _, _, _) in original.items():
            spans[index] = (cursor, cursor + len(form))
            cursor += len(form)
            forms.append(form)
        text = "".join(forms)
        words = tokenize(text)
        assert "".join(text[start:end] for start, end, _ in words) == text
        by_span = {(start, end): index for index, (start, end, _) in enumerate(words, 1)}
        predicted = {index: (text[start:end], tag, 0, "") for index, (start, end, tag) in enumerate(words, 1)}
        gold = {}
        for child, head, _, label in gold_arcs(original):
            total[label] += 1
            first, second = by_span.get(spans[child]), by_span.get(spans[head])
            if first and second:
                aligned[label] += 1
                if predicted[first][1] in TAGS and predicted[second][1] in TAGS:
                    tagged[label] += 1
                gold[first, second] = label
        for child, _, row in sentence_examples(predicted, gold, extend_cc=extend_cc):
            rows.append(row)
            groups.append((identity, child))
            if row[2] != OTHER:
                reachable[row[2]] += 1
    return rows, total, groups, {"pairs": len(rows), "aligned": aligned, "pos_eligible": tagged,
                                 "reachable": reachable}


def run(root, *, extend_cc=False):
    source = {name: (root / name).read_bytes() for name in HASHES}
    if {name: sha256(data).hexdigest() for name, data in source.items()} != HASHES:
        raise ValueError("UD source digest differs from pinned release")
    char = load_character_model(ROOT / "models/v15_ud_characters.json.gz", CHAR_HASH)
    lattice_bytes = (ROOT / "models/v15_ud_zh.json").read_bytes()
    assert sha256(lattice_bytes).hexdigest() == LATTICE_HASH
    lattice = json.loads(lattice_bytes)
    fit_groups, calibration_groups, gold_groups = [], [], []
    train = source["zh_gsd-ud-train.conllu"]
    dev = source["zh_gsd-ud-dev.conllu"]
    fit_rows, _ = examples(train, include=lambda item: not calibration_member(item), groups=fit_groups, extend_cc=extend_cc)
    calibration_rows, _ = examples(train, include=calibration_member, groups=calibration_groups, extend_cc=extend_cc)
    gold_rows, gold_counts = examples(dev, groups=gold_groups, extend_cc=extend_cc)
    predicted = {
        "character": predicted_examples(dev, lambda text: character_words(text, char), extend_cc=extend_cc),
        "lattice": predicted_examples(dev, lambda text: segment(text, lattice), extend_cc=extend_cc),
    }
    assert all(arm[1] == gold_counts for arm in predicted.values())
    results = {}
    for lexical, name in ((False, "structure"), (True, "combined")):
        score, _ = train_ranker(fit_rows, fit_groups, use_lexical=lexical)
        calibration = candidates(calibration_rows, calibration_groups, score, compete=True)
        threshold = threshold_for_precision(calibration)
        results[name] = {"threshold": threshold}
        for arm, (rows, total, groups) in {
            "gold": (gold_rows, gold_counts, gold_groups),
            **{kind: data[:3] for kind, data in predicted.items()},
        }.items():
            proposals = list(candidates(rows, groups, score, compete=True))
            results[name][arm] = {"one_head": evaluate(proposals, total, 0),
                                  "calibrated": evaluate(proposals, total, threshold)}
            if extend_cc:
                extended = [proposal for proposal in proposals if proposal[3] == "extended"]
                results[name][arm]["extended_calibrated"] = evaluate(extended, total, threshold)
    return {"extend_cc": extend_cc, "fit_pairs": len(fit_rows), "calibration_pairs": len(calibration_rows),
            "gold_pairs": len(gold_rows), "model_hashes": [CHAR_HASH, LATTICE_HASH], "source_hashes": HASHES,
            "predicted_coverage": {name: data[3] for name, data in predicted.items()}, "scores": results}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source_dir", type=Path)
    parser.add_argument("--extend-cc", action="store_true")
    args = parser.parse_args()
    print(json.dumps(run(args.source_dir, extend_cc=args.extend_cc), sort_keys=True, indent=2))
