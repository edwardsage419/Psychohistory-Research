"""Fit and calibrate a smoothed modifier eligibility classifier on public train."""
import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path

from compare_cr03_modifier_eligibility import CHAR_HASH, HASHES, ROOT, sentence_proposals
from psychohistory.decision_syntax_characters import load_character_model

KINDS = ("acl", "nmod")
THRESHOLDS = tuple(i / 20 for i in range(21))


def key(proposal):
    kind, _, adjacent, tree, child_tag, head_tag, distance, *_ = proposal
    return kind, adjacent, tree, child_tag, head_tag, min(distance, 5)


def train(sentences, *, include_rank=False):
    features = (lambda proposal: (*key(proposal), proposal[-1])) if include_rank else key
    counts, hits = Counter(), Counter()
    for _, _, proposals in sentences:
        for proposal in proposals:
            group = features(proposal)
            counts[group] += 1
            hits[group] += proposal[1]
    return lambda proposal: (1 + hits[features(proposal)]) / (10 + counts[features(proposal)])


def measure(proposals, accept):
    selected = [proposal for proposal in proposals if accept(proposal)]
    return {"exact": sum(proposal[1] for proposal in selected), "proposals": len(selected)}


def rerank(proposals, predict):
    best = None
    for proposal in proposals:
        if proposal[-1] == 1:
            if best is not None:
                yield best
            best = proposal
        elif predict(proposal) > predict(best):
            best = proposal
    if best is not None:
        yield best


def swap_counts(original, reordered):
    changes = Counter()
    for before, after in zip(original, reordered, strict=True):
        if after[-1] != 1:
            changes["swapped"] += 1
            changes["gained"] += after[1] and not before[1]
            changes["lost"] += before[1] and not after[1]
    return dict(changes)


def transfer_breakdown(proposals, gold, predict, threshold):
    counts = Counter()
    strata = {}
    for proposal in proposals:
        _, exact, adjacent, _, _, _, distance, target_child, _ = proposal
        accepted = predict(proposal) >= threshold
        stage = "exact" if exact else "wrong_head" if target_child else "other_child"
        counts["proposed_" + stage] += 1
        counts["accepted_" + stage] += accepted
        if adjacent != accepted:
            counts[("marker_only_" if adjacent else "classifier_only_") + stage] += 1
        group = strata.setdefault(("adjacent" if adjacent else "nonadjacent") + ("/near" if distance <= 2 else "/far"),
                                  Counter())
        group.update(proposals=1, exact=exact, accepted=accepted, accepted_exact=accepted and exact)
    counts["no_candidate_for_gold_child"] = gold - counts["proposed_exact"] - counts["proposed_wrong_head"]
    return {"stages": counts, "strata": strata}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--transfer", action="store_true")
    mode.add_argument("--rerank", action="store_true")
    mode.add_argument("--rank-ablation", action="store_true")
    args = parser.parse_args()
    root = args.source
    source = {name: (root / name).read_bytes() for name in HASHES}
    assert {name: sha256(raw).hexdigest() for name, raw in source.items()} == HASHES
    model = load_character_model(ROOT / "models/v15_ud_characters.json.gz", CHAR_HASH)
    shortlist = args.rerank or args.rank_ablation
    top_k = 3 if shortlist else 1
    public_train = list(sentence_proposals(source["zh_gsd-ud-train.conllu"], model, top_k=top_k))
    fit, calibration = [], []
    for row in public_train:
        bucket = int.from_bytes(sha256(row[0].encode()).digest()[:2], "big") % 5
        (calibration if bucket == 0 else fit).append(row)
    predict = train(fit, include_rank=shortlist)
    without_rank = train(fit) if args.rank_ablation else None
    public_dev = list(sentence_proposals(source["zh_gsd-ud-dev.conllu"], model, top_k=top_k))
    output = {}
    for kind in KINDS:
        cal = [item for _, _, rows in calibration for item in rows if item[0] == kind]
        dev = [item for _, _, rows in public_dev for item in rows if item[0] == kind]
        adjacent_baseline = measure(dev, lambda row: row[2] and row[-1] == 1)
        if shortlist:
            original = [row for row in dev if row[-1] == 1]
            fixed = measure(original, lambda row: True)
            if without_rank is not None:
                ablated = list(rerank(dev, without_rank))
            cal = list(rerank(cal, predict))
            dev = list(rerank(dev, predict))
        cal_gold = sum(label == kind for _, gold, _ in calibration for _, _, label in gold)
        curve = [(cutoff, measure(cal, lambda row: predict(row) >= cutoff)) for cutoff in THRESHOLDS]
        threshold, calibrated = max(curve, key=lambda pair: (
            2 * pair[1]["exact"] / (pair[1]["proposals"] + cal_gold), pair[0]
        ))
        output[kind] = {"threshold": threshold, "calibration_gold": cal_gold, "calibration": calibrated,
                        "dev_gold": sum(label == kind for _, gold, _ in public_dev for _, _, label in gold),
                        "adjacent_de": adjacent_baseline,
                        "classifier": measure(dev, lambda row: predict(row) >= threshold)}
        if shortlist:
            output[kind]["fixed_top1"] = fixed
            output[kind]["reranked_top1"] = measure(dev, lambda row: True)
        if args.rank_ablation:
            output[kind]["rank_feature"] = swap_counts(original, dev)
            output[kind]["without_rank"] = {
                **swap_counts(original, ablated),
                **measure(ablated, lambda row: True),
            }
        if args.transfer:
            output[kind]["transfer"] = {
                "calibration": transfer_breakdown(cal, cal_gold, predict, threshold),
                "dev": transfer_breakdown(dev, output[kind]["dev_gold"], predict, threshold),
            }
    print(json.dumps({"fit_sentences": len(fit), "calibration_sentences": len(calibration),
                      "dev_sentences": len(public_dev), "sha256": HASHES, "model_sha256": CHAR_HASH,
                      "scores": output}, sort_keys=True, indent=2))


if __name__ == "__main__":
    main()
