"""Compare greedy, deferred, and exact feasible modifier edits on public trees."""

import argparse
from collections import Counter
from hashlib import sha256
from itertools import combinations
import json
from pathlib import Path

from compare_cr03_modifier_eligibility import ROOT, sentence_proposals
from compare_cr03_modifier_switch_margins import CHAR_HASH, HASHES, load_splits
from diagnose_cr06_modifier_tree_overlay import in_head_chain, integrity, matching_edges, overlay, prepare_overlays
from psychohistory.decision_syntax_characters import load_character_model


MAX_EXACT_CHANGES = 16


def ordered_changes(heads, proposals):
    return [(child, desired) for child, desired, _, _ in sorted(proposals, key=lambda item: (-item[2], item[0]))
            if heads[child - 1] not in {0, desired}]


def retry_changes(heads, changes):
    updated = list(heads)
    pending = changes
    while pending:
        waiting = []
        for child, desired in pending:
            if in_head_chain(updated, desired, child):
                waiting.append((child, desired))
            else:
                updated[child - 1] = desired
        if len(waiting) == len(pending):
            break
        pending = waiting
    return updated


def exact_changes(heads, changes):
    """Maximize feasible edits, breaking ties by confidence order."""
    if len(changes) > MAX_EXACT_CHANGES:
        raise ValueError("This diagnostic sentence exceeds the exact enumeration bound")
    examined = 0
    for count in range(len(changes), -1, -1):
        for subset in combinations(changes, count):
            examined += 1
            updated = list(heads)
            for child, desired in subset:
                updated[child - 1] = desired
            check = integrity(updated)
            if check["one_root"] and not check["cycle"]:
                return updated, examined
    raise AssertionError("The fixed original tree is already feasible")


def replay_paths(graphs, proposals):
    totals = {name: Counter() for name in ("greedy", "deferred", "exact")}
    search = Counter()
    max_changes = 0
    for sentence, (_, _, _, path) in enumerate(graphs):
        heads = path["heads"]
        chosen = proposals[sentence]
        changes = ordered_changes(heads, chosen)
        max_changes = max(max_changes, len(changes))
        greedy, _ = overlay(heads, chosen, constrained=True)
        deferred = retry_changes(heads, changes)
        exact, examined = exact_changes(heads, changes)
        active = [sum(old != new for old, new in zip(heads, result, strict=True)) for result in (greedy, deferred, exact)]
        assert active[0] <= active[1] <= active[2]
        search.update(examined_subsets=examined, deferred_beats_greedy=active[1] > active[0],
                      exact_beats_deferred=active[2] > active[1], deferred_tree_differs=deferred != greedy,
                      exact_tree_differs=exact != greedy)
        previous = matching_edges(path, heads)
        for index, (name, updated) in enumerate(zip(totals, (greedy, deferred, exact), strict=True)):
            check = integrity(updated)
            assert check["one_root"] and not check["cycle"]
            actual = matching_edges(path, updated)
            totals[name].update(changed_edges=active[index], exact_edges=len(actual), gained_edges=len(actual - previous),
                                lost_edges=len(previous - actual), valid_trees=1,
                                accepted_exact_modifiers=sum(correct and updated[child - 1] == desired
                                                             for child, desired, _, correct in chosen))
    return {"search": {**search, "max_changes_in_sentence": max_changes}, "strategies": totals}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    args = parser.parse_args()
    fit, calibration, development = load_splits(args.source)
    raw = (args.source / "zh_gsd-ud-dev.conllu").read_bytes()
    assert sha256(raw).hexdigest() == HASHES["zh_gsd-ud-dev.conllu"]
    model = load_character_model(ROOT / "models/v15_ud_characters.json.gz", CHAR_HASH)
    graphs = list(sentence_proposals(raw, model, top_k=3, with_path=True))
    budgets, modes = prepare_overlays(fit, calibration, development, graphs)
    report = {
        "sha256": HASHES, "model_sha256": CHAR_HASH, "budgets": budgets, "max_exact_changes": MAX_EXACT_CHANGES,
        "scores": {name: replay_paths(graphs, proposals) for name, proposals in modes.items()},
    }
    print(json.dumps(report, sort_keys=True, indent=2))


if __name__ == "__main__":
    main()
