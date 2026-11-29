"""Compare fixed head selection on supplied public development tokens."""
import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path

from audit_cr01_ud_coordination import HASHES, NOMINAL, PREDICATE, split_sentences
from diagnose_cr06_syntax_gates import CHAR_HASH, LATTICE_HASH, ROOT
from psychohistory.decision_syntax_characters import load_character_model
from psychohistory.decision_syntax_zh import RADIUS, rank_heads, rooted_heads


def evaluate(payload, models):
    counts = {"acl": Counter(), "nmod": Counter()}
    strata = {}
    for _, tokens, _ in split_sentences(payload):
        de_heads = {head for form, _, head, _ in tokens.values() if form == "的"}
        tags = ("ROOT", *(row[1] for row in tokens.values()))
        targets = [(child, head, relation) for child, (_, tag, head, relation) in tokens.items()
                   if head and tags[head] in NOMINAL
                   and ((relation == "acl" and tag in PREDICATE) or (relation == "nmod" and tag in NOMINAL))]
        if not targets:
            continue
        scores = {name: rank_heads(tags, weights) for name, weights in models.items()}
        trees = {name: rooted_heads(rows) for name, rows in scores.items()}
        for child, head, relation in targets:
            count = counts[relation]
            count["total"] += 1
            count["reachable"] += abs(child - head) <= RADIUS
            nearest = min((index for index, tag in enumerate(tags)
                           if tag in NOMINAL and 0 < abs(child - index) <= RADIUS),
                          key=lambda index: (abs(child - index), index), default=None)
            count["nearest_nominal"] += nearest == head
            key = f"{relation}/{'de' if child in de_heads else 'no_de'}"
            subset = strata.setdefault(key, Counter())
            subset["total"] += 1
            subset["gold_right"] += head > child
            subset["reachable"] += abs(head - child) <= RADIUS
            right = next((index for index in range(child + 1, min(len(tags), child + RADIUS + 1))
                          if tags[index] in NOMINAL), None)
            subset["nearest_right"] += right == head
            subset["nearest_nominal"] += nearest == head
            for name, rows in scores.items():
                row = rows[child - 1]
                nominal = [index for index in row if tags[index] in NOMINAL]
                rightward = [index for index in nominal if index > child]
                for label, candidates in (("all", row), ("nominal", nominal), ("right", rightward)):
                    choice = min(candidates, key=lambda index: (-row[index], index), default=None)
                    subset[f"{name}_{label}"] += choice == head
            for name, rows in scores.items():
                row = rows[child - 1]
                local = min(row, key=lambda index: (-row[index], index))
                tree = trees[name][child - 1]
                count[f"{name}_local"] += local == head
                count[f"{name}_tree"] += tree == head
                count[f"{name}_tree_losses"] += local == head and tree != head
                count[f"{name}_tree_gains"] += local != head and tree == head
    return {"aggregate": counts, "by_de": strata}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dev", type=Path)
    path = parser.parse_args().dev
    payload = path.read_bytes()
    digest = sha256(payload).hexdigest()
    assert digest == HASHES["zh_gsd-ud-dev.conllu"]
    lattice = (ROOT / "models/v15_ud_zh.json").read_bytes()
    assert sha256(lattice).hexdigest() == LATTICE_HASH
    character = load_character_model(ROOT / "models/v15_ud_characters.json.gz", CHAR_HASH)
    models = {"lattice": json.loads(lattice)["arcs"], "character": character["arcs"]}
    print(json.dumps({"dev_sha256": digest, "model_sha256": [LATTICE_HASH, CHAR_HASH],
                      "shared_arc_weights": models["lattice"] == models["character"], "scores": evaluate(payload, models)}, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
