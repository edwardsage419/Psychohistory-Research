"""Compare small from-scratch assertion classifiers on isolated author families."""
from collections import Counter
from hashlib import sha256
import json
from math import log
from random import Random
from time import process_time

from compare_cr02_graph_families import STRESS
from diagnose_cr05_suffix_assertion import CASES, SUFFIX_CASES
from psychohistory.decision_language import interpret

TRAIN = {
    "craft": (
        ("如果窑炉检修完成，等候最多二十分钟。", True),
        ("如果窑炉检修完成，等候最多二十分钟只是宣传语。", False),
        ("如果领料窗口开放，排队时间十五分钟以内。", True),
        ("如果领料窗口开放，排队时间十五分钟以内这条约定已撤销。", False),
    ),
    "weather": (
        ("若冰面检查合格，通勤最多半小时。", True),
        ("若冰面检查合格，司机说通勤最多半小时。", False),
        ("如果雨势转弱，等待五分钟以上。", True),
        ("如果雨势转弱，等待五分钟以上只适用于早班。", False),
    ),
    "workroom": (
        ("如果设备校验完成，单次时长不得超过八分钟。", True),
        ("如果设备校验完成，单次时长不得超过八分钟是同伴的估计。", False),
        ("如果后台启用，等待少于二十分钟。", True),
        ("如果后台启用，等待少于二十分钟这条要求作废。", False),
    ),
}


def features(text, structured):
    glyphs = "".join("#" if char.isdecimal() else char for char in text)
    keys = {glyphs[i:i + size] for size in (1, 2, 3) for i in range(len(glyphs) - size + 1)}
    if structured:
        frames = interpret(text, compose=True)["semantic"]["frames"]
        keys |= {("frame", frame["epistemic"], bool(frame["actor"]), bool(frame["guard"])) for frame in frames}
        keys |= {("edge", frame["operator"], frame.get("quantity_expression", {}).get("unit"),
                  bool(frame.get("qualifier"))) for frame in frames}
    return keys


def naive_bayes(rows):
    counts = {False: Counter(), True: Counter()}
    totals = Counter()
    for keys, target in rows:
        counts[target].update(keys)
        totals[target] += len(keys)
    vocabulary = set(counts[False]) | set(counts[True])
    return {key: log((counts[True][key] + 1) / (totals[True] + len(vocabulary)))
            - log((counts[False][key] + 1) / (totals[False] + len(vocabulary))) for key in vocabulary}


def perceptron(rows, epochs):
    weights = Counter()
    rng = Random(207)
    for _ in range(epochs):
        order = list(rows)
        rng.shuffle(order)
        for keys, gold in order:
            guess = sum(weights[key] for key in keys) > 0
            if guess != gold:
                weights.update({key: 1 if gold else -1 for key in keys})
    return dict(weights)


def score(weights, rows):
    predictions = [sum(weights.get(key, 0) for key in sorted(keys, key=repr)) > 0 for keys, _ in rows]
    return {"positives": sum(target for _, target in rows),
            "negatives": sum(not target for _, target in rows),
            "matched_positive": sum(pred and target for pred, (_, target) in zip(predictions, rows)),
            "false_candidate": sum(pred and not target for pred, (_, target) in zip(predictions, rows))}


def main():
    groups = {"assertion": [(text, gold) for _, text, gold in CASES],
              "suffix": [(text, gold) for _, text, gold in SUFFIX_CASES],
              "graph_stress": [(text, bool(edges)) for name, text, edges in STRESS if name != "quoted_limit_suffix"]}
    train = [row for rows in TRAIN.values() for row in rows]
    dev = [row for rows in groups.values() for row in rows]
    assert len({text for text, _ in train + dev}) == len(train + dev)
    arms = {}
    for mode in (False, True):
        data = [(features(text, mode), gold) for text, gold in train]
        evaluation = {name: [(features(text, mode), gold) for text, gold in rows] for name, rows in groups.items()}
        for name, fit in (("nb", naive_bayes), ("perceptron_1", lambda rows: perceptron(rows, 1)),
                          ("perceptron_4", lambda rows: perceptron(rows, 4))):
            start = process_time()
            weights = fit(data)
            elapsed = process_time() - start
            encoded = json.dumps(sorted((repr(key), value) for key, value in weights.items()), ensure_ascii=False)
            arms[f"{name}_{'graph' if mode else 'text'}"] = {
                "sha256": sha256(encoded.encode()).hexdigest(),
                "parameters": len(weights), "fit_cpu_seconds": elapsed,
                "development": {key: score(weights, rows) for key, rows in evaluation.items()},
            }
    print(json.dumps({"training_sha256": sha256(json.dumps(TRAIN, ensure_ascii=False).encode()).hexdigest(),
                      "train_rows": len(train), "train_families": len(TRAIN), "arms": arms}, indent=2))


if __name__ == "__main__":
    main()
