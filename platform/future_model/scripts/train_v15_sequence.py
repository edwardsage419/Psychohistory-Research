"""Fit and compare source-anchored role and relation prediction from raw text."""
import argparse
from collections import Counter, defaultdict
from hashlib import sha256
import json
from pathlib import Path
from random import Random
import resource
from time import perf_counter, process_time

from psychohistory.decision_parser_registry import _ground
from psychohistory.decision_sequence_language import (
    SCOPE_ROLES, SCHEMA, decode, emission, features, relation_features, tagged_spans,
)
from psychohistory.decision_structured_language import LABELS, SCOPES, hypotheses, load_candidate
from train_v14_language import (
    MARK, OLD_MODELS, ROOT, ROLES, baseline_predictions, fixed_rule, read_split, span,
    structured_predictions, structure_metrics,
)
from train_v13_language import evaluate, learned
from v13_decision_corpus import corpus

MARK_ROLES = {**ROLES, "U": "uncertainty", "H": "hypothesis", "K": "question"}
PATHS = tuple(ROOT / "data" / name for name in ("v14_structured_train.tsv", "v15_sequence_train.tsv"))
FIXED = ROOT / "models/v14_structured_zh.json"
FIXED_HASH = "d9a8e4853d13cb42840df96687e042425b2547cd64a28748261d8a70529b4d2a"
SEPARATORS = frozenset("，,。！？!?；;\n")


def annotated(path):
    rows = []
    for number, line in enumerate(path.read_text().splitlines(), 1):
        if not line or line.startswith("#"):
            continue
        story, labels, source = line.split("\t")
        targets = [label.split(":") for label in labels.split("/")] if labels != "-" else []
        text, cursor, parts = "", 0, []
        for marker in MARK.finditer(source):
            text += source[cursor:marker.start()]
            role, word = marker.groups()
            parts.append((MARK_ROLES[role], len(text), len(text) + len(word)))
            text += word
            cursor = marker.end()
        text += source[cursor:]
        if len(targets) != sum(role == "quantity" for role, _, _ in parts) or any(
                label not in LABELS or state not in SCOPES for label, state in targets):
            raise ValueError(f"Invalid supervision at {path}:{number}")
        tags = ["O"] * len(text)
        for role, lo, hi in parts:
            tags[lo:hi] = ["B:" + role] + ["I:" + role] * (hi - lo - 1)
        rows.append((story, number, text, tags, targets))
    return rows


class AveragedWeights:
    def __init__(self):
        self.values = defaultdict(dict)
        self.totals = Counter()
        self.updated = Counter()
        self.step = 0

    def adjust(self, key, label, amount):
        pair = key, label
        row = self.values[key]
        old = row.get(label, 0)
        self.totals[pair] += (self.step - self.updated[pair]) * old
        self.updated[pair] = self.step
        row[label] = old + amount

    def average(self):
        result = defaultdict(dict)
        for key, row in self.values.items():
            for label, value in row.items():
                pair = key, label
                total = self.totals[pair] + (self.step - self.updated[pair]) * value
                if total:
                    result[key][label] = round(total / self.step, 7)
        return result


def local_context(text, lo, hi):
    left = next((i + 1 for i in range(lo - 1, -1, -1) if text[i] in SEPARATORS), 0)
    right = next((i for i in range(hi, len(text)) if text[i] in SEPARATORS), len(text))
    return relation_features(text, left, right, lo, hi)


def fit(rows, epochs, source_hash, *, sequence=True):
    weights, transitions, relations = (AveragedWeights() for _ in range(3))
    data = [(list(features(text)), tags, [(local_context(text, lo, hi), label)
            for (lo, hi), (label, _) in zip(((a, b) for r, a, b in tagged_spans(tags) if r == "quantity"), targets)])
            for _, _, text, tags, targets in rows]
    rng = Random(1513)
    for _ in range(epochs):
        rng.shuffle(data)
        for keys, gold, targets in data:
            predicted = decode([emission(feats, weights.values) for feats in keys], transitions.values,
                               constrained=sequence)
            for feats, target, actual in zip(keys, gold, predicted):
                if target != actual:
                    for key in feats:
                        weights.adjust(key, target, 1)
                        weights.adjust(key, actual, -1)
            if sequence:
                for left, right, wrong_left, wrong_right in zip(["^", *gold], gold, ["^", *predicted], predicted):
                    if (left, right) != (wrong_left, wrong_right):
                        transitions.adjust(left, right, 1)
                        transitions.adjust(wrong_left, wrong_right, -1)
            weights.step += 1
            transitions.step += 1
            for keys, target in targets:
                scores = emission(keys, relations.values)
                actual = max(LABELS, key=lambda label: scores.get(label, 0.0))
                if actual != target:
                    for key in keys:
                        relations.adjust(key, target, 1)
                        relations.adjust(key, actual, -1)
                relations.step += 1
    payload = {"schema": SCHEMA, "train_sha256": source_hash, "weights": weights.average(),
               "transitions": transitions.average(), "relations": relations.average()}
    return (json.dumps(payload, sort_keys=True, ensure_ascii=False, separators=(",", ":")) + "\n").encode()


def fixed_predictions(text, model=None):
    return [{"parts": frame.parts, "kind": ranked[0], "reading": state,
             "scopes": [{"kind": role, **frame.parts[role]} for role in SCOPE_ROLES if role in frame.parts]}
            for frame in hypotheses(text) for ranked, state in [(model.rank(frame) if model else fixed_rule(frame))]]


def ungated_fusion(text, sequence, *, overwrite):
    learned = {span(p["parts"]["quantity"]): p for p in sequence.readings(text)}
    out = fixed_predictions(text)
    for item in out:
        found = learned.pop(span(item["parts"]["quantity"]), None)
        if found:
            item["parts"] = ({**item["parts"], **found["parts"]} if overwrite
                             else {**found["parts"], **item["parts"]})
            scopes = {node["kind"]: node for node in item["scopes"]}
            for node in found["scopes"]:
                if overwrite:
                    scopes[node["kind"]] = node
                else:
                    scopes.setdefault(node["kind"], node)
            item["scopes"] = list(scopes.values())
    return [*out, *learned.values()]


def composed_metrics(rows, predict):
    overall, by_story, by_composition, by_family = Counter(), defaultdict(Counter), defaultdict(Counter), {}
    for story, number, text, tags, targets in rows:
        predicted = {span(p["parts"]["quantity"]): p for p in predict(text)}
        gold_frames, pending = [], {}
        for role, start, end in tagged_spans(tags):
            if (role in {"negation", "question"} and gold_frames
                    and not pending and not set(text[gold_frames[-1]["quantity"][1]:start]) & SEPARATORS):
                gold_frames[-1][role] = (start, end)
                continue
            pending[role] = (start, end)
            if role == "quantity":
                gold_frames.append(pending)
                pending = {}
        row = Counter(turns=1, frames=len(targets))
        for gold, (label, status) in zip(gold_frames, targets):
            lo, hi = gold["quantity"]
            if status == "question" and "question" not in gold and text[-1] in "?？":
                gold["question"] = (len(text) - 1, len(text))
            gold_scopes = {role: offsets for role, offsets in gold.items() if role in SCOPE_ROLES}
            actual = predicted.pop((lo, hi), None)
            parts = actual["parts"] if actual else {}
            scopes = {s["kind"]: span(s) for s in actual["scopes"]} if actual else {}
            hit = actual is not None and actual["kind"] == label and actual["reading"] == status
            row["anchor_recall"] += actual is not None
            row["relation_and_reading"] += hit
            row["exact_scopes"] += bool(actual) and scopes == gold_scopes
            row["combined_scope_frames"] += len(gold_scopes) >= 2
            row["combined_scope_exact"] += len(gold_scopes) >= 2 and scopes == gold_scopes
            required = {role: offsets for role, offsets in gold.items() if role not in SCOPE_ROLES}
            row["required_frame_exact"] += hit and all(role in parts and span(parts[role]) == offsets
                                              for role, offsets in required.items()) and scopes == gold_scopes
            hard = {"upper_strict", "upper_inclusive", "lower_strict", "lower_inclusive"}
            relation = actual["kind"] if actual else "none"
            row["hard_false_proposal"] += label not in hard and relation in hard
            row["hard_miss"] += label in hard and relation not in hard
            row["wrong_direction"] += label in hard and relation in hard and label[:5] != relation[:5]
            row["wrong_boundary"] += label in hard and relation in hard and label[:5] == relation[:5] and label != relation
            for role, offsets in (required | gold_scopes).items():
                row[role + "_total"] += 1
                row[role + "_exact"] += scopes.get(role) == offsets or role in parts and span(parts[role]) == offsets
        row["extra_anchors"] = len(predicted)
        row["hard_false_proposal"] += sum(item["kind"] in {"upper_strict", "upper_inclusive", "lower_strict",
                                                          "lower_inclusive"} for item in predicted.values())
        row["exact_turn"] = row["required_frame_exact"] == len(targets) and not predicted
        overall.update(row)
        by_story[story].update(row)
        by_composition["multi_scope" if row["combined_scope_frames"] else
                       "single_scope_or_direct" if targets else "negative"].update(row)
        by_family[f"{story}/{number}"] = row
    return {**overall, "by_story": by_story, "by_composition": by_composition, "by_family": by_family}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", type=Path, required=True)
    parser.add_argument("--receipt", type=Path, required=True)
    args = parser.parse_args()
    start, cpu = perf_counter(), process_time()
    old, new = [annotated(path) for path in PATHS]
    dev = annotated(ROOT / "data/v15_sequence_dev.tsv")
    old_dev = read_split(ROOT / "data/v14_structured_dev.tsv")
    signatures = {tuple((label, status, tuple(f["parts"])) for (label, status), f in
                        zip(labels, item["gold"])) for (_, _, _, _, labels), item in zip(old, read_split(PATHS[0]))}
    for row in old_dev:
        signature = tuple((frame["label"], frame["scope"], tuple(frame["parts"])) for frame in row["gold"])
        row["composition"] = "seen_composition" if signature in signatures else "unseen_composition"
    assert not {r[2] for r in old + new} & {r[2] for r in dev}
    fixed = load_candidate(FIXED, FIXED_HASH)
    fits = {}
    for name, training, epochs, constrained in (
        ("tokenwise", old + new, 10, False), ("original_only", old, 10, True),
        ("sequence_short", old + new, 4, True), ("sequence", old + new, 10, True),
    ):
        sources = PATHS if len(training) > len(old) else PATHS[:1]
        source_hash = sha256(b"".join(path.read_bytes() for path in sources)).hexdigest()
        started = perf_counter()
        data = fit(training, epochs, source_hash, sequence=constrained)
        fits[name] = (data, constrained, len(training), epochs, round(perf_counter() - started, 3))
    from psychohistory.decision_sequence_language import load_sequence

    data = fits["sequence"][0]
    args.model.write_bytes(data)
    sequence = load_sequence(data, sha256(data).hexdigest())
    v13 = {name: learned(load_candidate(ROOT / "models" / f"v13_quantity_{stem}.json", digest))
           for name, (stem, digest) in OLD_MODELS.items()}
    def v13_readings(predict, text):
        return [{"parts": {"quantity": {"start": lo, "end": hi}}, "kind": labels[0],
                 "reading": state, "scopes": []}
                for (lo, hi), (labels, state, _) in baseline_predictions(predict, text).items()]

    def native(text, *, filter_overlap=True):
        candidates = sequence.hybrid_readings(text, filter_overlap=filter_overlap)
        try:
            _ground(text, candidates)
        except ValueError:
            return []
        return candidates

    arms = {"v14_rule": lambda text: fixed_predictions(text), "v14_model": lambda text: fixed_predictions(text, fixed),
            "hybrid_fill": lambda text: ungated_fusion(text, sequence, overwrite=False),
            "hybrid_replace": lambda text: ungated_fusion(text, sequence, overwrite=True),
            "native_hybrid": native,
            "native_without_overlap_filter": lambda text: native(text, filter_overlap=False),
            **{name: (lambda text, predict=predict: v13_readings(predict, text)) for name, predict in v13.items()}}
    for name, (data, constrained, *_) in fits.items():
        model = load_sequence(data, sha256(data).hexdigest())
        arms[name] = lambda text, model=model, constrained=constrained: model.readings(text, constrained=constrained)
    current = {}
    for name, predict in arms.items():
        current[name] = composed_metrics(dev, predict)
    previous = {"v14_rule": structure_metrics(lambda text: structured_predictions(fixed_rule, text), old_dev),
                "v14_model": structure_metrics(lambda text: structured_predictions(fixed.rank, text), old_dev)}
    for name in arms.keys() - previous.keys():
        predict = arms[name]
        previous[name] = structure_metrics(lambda text: {span(item["parts"]["quantity"]):
            ([item["kind"]], item["reading"], item["parts"]) for item in predict(text)}, old_dev)
    synthetic_dev = corpus()["dev"]
    synthetic = {}
    for name, predict in arms.items():
        def labels(text, _sites):
            return [(*span(item["parts"]["quantity"]), item["kind"]) for item in predict(text)
                    if item["kind"] != "none"]
        measures = evaluate(labels, synthetic_dev)
        synthetic[name] = {key: measures[key] for key in ("rows", "exact", "hard_relation_misses",
                           "reversed_hard_direction", "wrong_hard_inclusivity", "spurious_hard",
                           "latency_ms_median", "latency_ms_p95", "by_family", "by_domain", "by_label")}
    receipt = {"scope": "FICTIONAL_AUTHOR_DEVELOPMENT", "artifact_sha256": sequence.digest,
               "training": {name: {"rows": count, "epochs": epochs, "seconds": elapsed, "bytes": len(data)}
                            for name, (data, _, count, epochs, elapsed) in fits.items()},
               "data_sha256": {path.name: sha256(path.read_bytes()).hexdigest() for path in
                               (*PATHS, ROOT / "data/v15_sequence_dev.tsv")},
               "new_composed_dev": current, "v14_dev": previous, "v13_synthetic_dev": synthetic, "wall_seconds": perf_counter() - start,
               "cpu_seconds": process_time() - cpu, "peak_rss_kb": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss}
    args.receipt.write_text(json.dumps(receipt, sort_keys=True, ensure_ascii=False, indent=2) + "\n")
    for name in arms:
        print(name, {key: current[name][key] for key in
                    ("anchor_recall", "required_frame_exact", "combined_scope_exact", "extra_anchors", "hard_false_proposal")},
              "v14 complete", previous[name].get("required_structure_exact", 0))


if __name__ == "__main__":
    main()
