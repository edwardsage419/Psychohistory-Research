"""Compare direct and tree-preserving modifier head overlays as public diagnostics."""

import argparse
from collections import Counter, defaultdict
from hashlib import sha256
import json
from pathlib import Path

from compare_cr03_modifier_eligibility import ROOT, sentence_proposals
from compare_cr03_modifier_pairwise import calibrate_preferences
from compare_cr03_modifier_proposal_budgets import calibrated_eligibility, gold_count, proposal_indices, ranked_heads
from compare_cr03_modifier_switch_margins import CHAR_HASH, HASHES, load_splits
from fit_cr03_modifier_eligibility import KINDS, train
from psychohistory.decision_syntax_characters import load_character_model


def in_head_chain(heads, parent, child):
    seen = set()
    while parent and parent not in seen:
        if parent == child:
            return True
        seen.add(parent)
        parent = heads[parent - 1]
    return False


def integrity(heads):
    return {"one_root": heads.count(0) == 1,
            "cycle": any(in_head_chain(heads, parent, child) for child, parent in enumerate(heads, 1))}


def overlay(heads, proposals, *, constrained):
    updated = list(heads)
    blocked = Counter()
    for child, head, score, _ in sorted(proposals, key=lambda item: (-item[2], item[0])):
        if constrained and heads[child - 1] == 0:
            blocked["root"] += 1
        elif constrained and in_head_chain(updated, head, child):
            blocked["cycle"] += 1
        else:
            updated[child - 1] = head
    return updated, blocked


def matching_edges(path, heads):
    words = path["words"]
    return {(words[child][:2], words[head][:2]) for child, head in enumerate(heads, 1)} & path["gold_edges"]


def apply_to_paths(graphs, proposals, *, constrained):
    counts = Counter()
    for sentence, (_, _, _, path) in enumerate(graphs):
        heads = path["heads"]
        chosen = proposals[sentence]
        updated, blocked = overlay(heads, chosen, constrained=constrained)
        previous, actual = matching_edges(path, heads), matching_edges(path, updated)
        check = integrity(updated)
        if constrained:
            assert check["one_root"] and not check["cycle"]
        counts.update(
            sentences=1, gold_edges=len(path["gold_edges"]), baseline_exact_edges=len(previous), exact_edges=len(actual),
            gained_edges=len(actual - previous), lost_edges=len(previous - actual),
            changed_edges=sum(old != new for old, new in zip(heads, updated, strict=True)),
            proposal_count=len(chosen),
            requested_changes=sum(heads[child - 1] != head for child, head, _, _ in chosen),
            accepted_exact_modifiers=sum(exact and updated[child - 1] == head for child, head, _, exact in chosen),
            invalid_graphs=not check["one_root"] or check["cycle"], root_count_errors=not check["one_root"],
            graphs_with_cycles=check["cycle"], blocked_roots=blocked["root"], blocked_cycles=blocked["cycle"],
        )
    return dict(counts)


def source_bindings(graphs, kind):
    result = []
    for sentence, (_, _, proposals, path) in enumerate(graphs):
        for proposal, (child, head) in zip(proposals, path["bindings"], strict=True):
            if proposal[0] != kind:
                continue
            if proposal[-1] == 1:
                result.append((sentence, child, {}))
            result[-1][2][proposal[-1]] = head
    return result


def prepare_overlays(fit, calibration, development, graphs):
    assert [(identity, gold, proposals) for identity, gold, proposals, _ in graphs] == development
    scorers, _, choices, _ = calibrate_preferences(fit, calibration)
    absolute = train(fit, include_rank=True)
    modes = {name: defaultdict(list) for name in ("global_rerank", "pairwise_rerank")}
    budgets = {}
    for kind in KINDS:
        method, margin = choices[kind]
        cal = ranked_heads(calibration, kind, absolute, method, margin, scorers)
        threshold, _ = calibrated_eligibility(cal["global_rerank"], gold_count(calibration, kind), absolute)
        dev = ranked_heads(development, kind, absolute, method, margin, scorers)
        budget = sum(absolute(proposal) >= threshold for proposal in dev["global_rerank"])
        bindings = source_bindings(graphs, kind)
        budgets[kind] = {}
        for name, by_sentence in modes.items():
            proposals = dev[name]
            assert len(proposals) == len(bindings)
            selected = proposal_indices(proposals, budget, absolute)
            budgets[kind][name] = {"proposals": len(selected), "exact": sum(proposals[index][1] for index in selected)}
            for index in selected:
                sentence, child, heads = bindings[index]
                proposal = proposals[index]
                by_sentence[sentence].append((child, heads[proposal[-1]], absolute(proposal), proposal[1]))
    return budgets, modes


def compare(fit, calibration, development, graphs):
    budgets, modes = prepare_overlays(fit, calibration, development, graphs)
    baseline = apply_to_paths(graphs, defaultdict(list), constrained=True)
    return {"budgets": budgets, "baseline": baseline, **{
        name: {"direct": apply_to_paths(graphs, proposals, constrained=False),
               "tree_preserving": apply_to_paths(graphs, proposals, constrained=True)}
        for name, proposals in modes.items()
    }}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    args = parser.parse_args()
    fit, calibration, development = load_splits(args.source)
    raw = (args.source / "zh_gsd-ud-dev.conllu").read_bytes()
    assert sha256(raw).hexdigest() == HASHES["zh_gsd-ud-dev.conllu"]
    model = load_character_model(ROOT / "models/v15_ud_characters.json.gz", CHAR_HASH)
    graphs = list(sentence_proposals(raw, model, top_k=3, with_path=True))
    report = {"sha256": HASHES, "model_sha256": CHAR_HASH, "scores": compare(fit, calibration, development, graphs)}
    print(json.dumps(report, sort_keys=True, indent=2))


if __name__ == "__main__":
    main()
