"""Separate original endpoint visibility, pairing and assertion filtering."""
from collections import Counter
import json

from compare_cr02_graph_families import CASES, STRESS
from compare_cr03_assertion_models import TRAIN, features, perceptron
from diagnose_cr02_graph_edges import clauses
from psychohistory.decision_language import interpret


def offset(anchor):
    span = anchor["span"]
    return span["start"], span["end"]


def evaluate(text, expected, weights, local_weights):
    parts = clauses(text)
    gold = {tuple(parts[index][:2] for index in pair) for pair in expected}
    semantic = interpret(text, compose=True)["semantic"]
    native = {(offset(edge["guard"]), offset(edge["target"]))
              for edge in semantic["relations"] if edge["kind"] == "condition"}
    visible = {endpoint for edge in native for endpoint in edge}
    visible.update(offset(frame) for frame in semantic["frames"])
    keep = sum(weights.get(key, 0) for key in features(text, True)) > 0
    filtered = native if keep else set()
    local = {edge for edge in native if sum(local_weights.get(key, 0) for key in
                                           features(text[slice(*edge[1])], True)) > 0}
    return {"local_exact": len(local & gold), "local_extra": len(local - gold), "gold": len(gold), "gold_edges_with_both_endpoints": sum(set(edge) <= visible for edge in gold),
            "native_exact": len(native & gold), "native_extra": len(native - gold),
            "filtered_exact": len(filtered & gold), "filtered_extra": len(filtered - gold)}


def main():
    training = [(features(text, True), gold) for group in TRAIN.values() for text, gold in group]
    weights = perceptron(training, 1)
    target_training = [(features(text.rpartition("，")[2], True), gold)
                       for group in TRAIN.values() for text, gold in group]
    local_weights = perceptron(target_training, 1)
    cases = {family: evaluate(text, gold, weights, local_weights) for family, text, gold in (*CASES, *STRESS)}
    totals = Counter()
    for result in cases.values():
        totals.update(result)
    print(json.dumps({"cases": cases, "totals": dict(totals)}, indent=2))


if __name__ == "__main__":
    main()
