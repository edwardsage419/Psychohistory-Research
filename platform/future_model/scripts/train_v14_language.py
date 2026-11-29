"""Fit zero-initialized Chinese structured decision heads and reproduce developer comparisons."""
import argparse
from collections import Counter, defaultdict
from hashlib import sha256
import json
from math import exp, log, sqrt
from pathlib import Path
import platform
from random import Random
import re
import resource
from statistics import median
from time import perf_counter, process_time

from psychohistory.decision_learned_language import load_model
from psychohistory.decision_parser_registry import RawTurn
from psychohistory.decision_structured_language import (
    FACTORS, HARD, HEADS, LABELS, NONASSERTIVE, SCOPES, hypotheses, load_candidate, model_document,
)
from train_v13_language import cue_label, evaluate, learned, site_predictions, v12_predictions
from v13_decision_corpus import corpus

ROOT = Path(__file__).resolve().parents[1]
SEED = 1409
EPOCHS = 14
RATE = 0.25
ROLES = dict(S="subject", M="metric", O="operator", A="speaker", G="guard", Q="quantity",
             N="negation", R="revision_marker", T="time", F="reference")
MARK = re.compile(r"\[([A-Z]):([^\]]+)\]")
OLD_MODELS = {
    "v13_loglinear": ("loglinear", "894600854f2362eb6ee701f3a5eff69588c4f15a15e88066fea53e250d80c554"),
    "v13_nb": ("nb", "46d37fb8a7d8b51fcb030b14bfafcbe945ab2a9037db7319fd512385cc339599"),
}


def digest(data):
    return sha256(json.dumps(data, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def read_split(path):
    rows = []
    for number, line in enumerate(path.read_text().splitlines(), 1):
        if not line or line.startswith("#"):
            continue
        story, labels, annotated = line.split("\t")
        text, offset, gold, parts = "", 0, [], {}
        labels = iter(labels.split("/"))
        for match in MARK.finditer(annotated):
            text += annotated[offset:match.start()]
            role, word = match.groups()
            start = len(text)
            text += word
            parts[ROLES[role]] = (start, len(text))
            if role == "Q":
                label, scope = next(labels).split(":")
                if label not in LABELS or scope not in SCOPES:
                    raise ValueError(f"Bad label at {path}:{number}")
                gold.append({"label": label, "scope": scope, "parts": parts})
                parts = {key: value for key, value in parts.items() if key == "guard"}
            elif role == "N" and gold:
                gold[-1]["parts"]["negation"] = parts.pop("negation")
            offset = match.end()
        if next(labels, None) is not None:
            raise ValueError(f"Missing annotation at {path}:{number}")
        rows.append({"text": text + annotated[offset:], "scenario": story, "family": f"{story}/{number}",
                     "gold": gold, "source": "author-annotated"})
    return rows


def old_scope(row):
    if row["label"] != "none":
        return "direct"
    return ("question", "reported", "unknown", "reported", "unknown", "question")[int(row["family"].rsplit("/", 1)[1])]


def prepared(old, new):
    old_examples = {}
    for row in old:
        for frame in hypotheses(row["text"]):
            q = frame.parts["quantity"]
            if (q["start"], q["end"]) == tuple(row["quantity"]):
                label = row["label"]
                # Collapse surface changes producing the same supervised input.
                old_examples.setdefault((frame.keys(), label, old_scope(row)), row["family"])
    examples = [(family, keys, label, scope) for (keys, label, scope), family in old_examples.items()]
    missed = []
    for row in new:
        frames = {(f.parts["quantity"]["start"], f.parts["quantity"]["end"]): f for f in hypotheses(row["text"])}
        for gold in row["gold"]:
            frame = frames.get(gold["parts"]["quantity"])
            if frame is None:
                missed.append(row["family"])
                continue
            examples.append((row["family"], frame.keys(), gold["label"], gold["scope"]))
    return examples, missed


def fit(examples, author_passes):
    start = perf_counter()
    cpu = process_time()
    vocabulary = Counter(key for _, keys, _, _ in examples for key in keys)
    data = []
    for family, keys, label, scope in examples:
        features = tuple(key for key in keys if vocabulary[key] >= 2 or key.startswith(("cue:", "role:", "scope:")))
        target = tuple(labels.index(value) for labels, value in zip(HEADS, (label, *FACTORS[label], scope)))
        item = features, target
        data.extend([item] * (author_passes if not family.startswith("train/") else 1))
    rng = Random(SEED)
    weights = [defaultdict(lambda size=len(labels): [0.0] * size) for labels in HEADS]
    order = list(range(len(data)))
    losses = []
    for epoch in range(EPOCHS):
        rng.shuffle(order)
        totals = [0.0] * len(HEADS)
        for index in order:
            keys, target = data[index]
            scale = 1 / sqrt(len(keys))
            step = RATE / sqrt(1 + epoch)
            for i, (head, goal, labels) in enumerate(zip(weights, target, HEADS)):
                logits = [0.0] * len(labels)
                for key in keys:
                    for j, value in enumerate(head[key]):
                        logits[j] += value * scale
                peak = max(logits)
                probs = [exp(value - peak) for value in logits]
                norm = sum(probs)
                totals[i] += log(norm) + peak - logits[goal]
                change = [step * scale * ((j == goal) - value / norm) for j, value in enumerate(probs)]
                for key in keys:
                    for j, delta in enumerate(change):
                        head[key][j] += delta
        losses.append([round(total / len(data), 7) for total in totals])
    serialized = [{key: {label: round(value, 6) for label, value in zip(labels, row) if abs(value) >= 0.0005}
                   for key, row in head.items() if any(abs(value) >= 0.0005 for value in row)}
                  for head, labels in zip(weights, HEADS)]
    return serialized, {"examples": len(examples), "optimization_rows_per_epoch": len(data),
                        "wall_seconds": round(perf_counter() - start, 4), "cpu_seconds": round(process_time() - cpu, 4),
                        "epoch_losses": losses}


def fixed_rule(frame):
    return (["none"] if frame.scope in NONASSERTIVE else [frame.cue or "none"]), frame.scope


def span(part):
    return part["start"], part["end"]


def modern_predictions(rank):
    def predict(text, _sites):
        return [(*span(frame.parts["quantity"]), label)
                for frame in hypotheses(text) if (label := rank(frame)[0][0]) != "none"]
    return predict


def baseline_predictions(predict, text):
    from psychohistory.decision_learned_language import sites

    return {(first, end): ([label], "direct", {}) for first, end, label in predict(text, sites(text))}


def structured_predictions(rank, text):
    return {span(frame.parts["quantity"]): (*rank(frame), frame.parts) for frame in hypotheses(text)}


def semantic_signature(row):
    return tuple((frame["label"], frame["scope"], tuple(frame["parts"])) for frame in row["gold"])


def structure_metrics(predict, rows):
    overall, groups, failures, latencies = Counter(), defaultdict(Counter), [], []
    for row in rows:
        start = perf_counter()
        predictions = predict(row["text"])
        latencies.append(1000 * (perf_counter() - start))
        exact_turn = True
        tally = Counter(turns=1, frames=len(row["gold"]))
        gold_spans = {g["parts"]["quantity"] for g in row["gold"]}
        for gold in row["gold"]:
            target, status, parts = gold["label"], gold["scope"], gold["parts"]
            key = parts["quantity"]
            ranked, state, predicted_parts = predictions.get(key, (["none"], None, {}))
            label = ranked[0]
            present = key in predictions
            relation = target == label
            scope = state == status
            parts_correct = {role: role in predicted_parts and span(predicted_parts[role]) == ref
                             for role, ref in parts.items() if role != "quantity"}
            exact = present and relation and scope and all(parts_correct.values())
            tally["anchor_recall"] += present
            tally["relation_exact"] += relation
            tally["scope_exact"] += scope
            tally["required_structure_exact"] += exact
            tally["scope_errors"] += not scope
            tally["unknown_preserved"] += status in NONASSERTIVE and scope and label == "none"
            tally["hard_frames"] += target in HARD
            tally["hard_miss"] += target in HARD and label not in HARD
            tally["hard_false_proposal"] += target not in HARD and label in HARD
            tally["hard_wrong_direction"] += target in HARD and label in HARD and FACTORS[target][1] != FACTORS[label][1]
            tally["hard_wrong_boundary"] += target in HARD and label in HARD and FACTORS[target][1] == FACTORS[label][1] and target != label
            tally["represented_in_top_three"] += present and target in ranked[:3]
            tally["positive_frames"] += target != "none"
            tally["positive_exact"] += target != "none" and relation
            tally["positive_reciprocal_rank_sum"] += (1 / (1 + ranked.index(target))) if target != "none" and target in ranked else 0
            for role, valid in parts_correct.items():
                tally[f"{role}_total"] += 1
                tally[f"{role}_exact"] += valid
            exact_turn &= exact
            if not exact:
                failures.append({"family": row["family"], "span": key, "target": [target, status],
                                 "predicted": [label, state], "missed_roles": [r for r, ok in parts_correct.items() if not ok]})
        extras = sum(key not in gold_spans and ranked[0] != "none" for key, (ranked, _, _) in predictions.items())
        tally["extra_proposals"] = extras
        tally["structure_exact_turn"] = exact_turn and not extras
        for destination in (overall, groups[row["scenario"]], groups[row["composition"]],
                            groups["multi" if len(row["gold"]) > 1 else "single"]):
            destination.update(tally)
    positive_count = overall["positive_frames"]
    return {**overall, "positive_mrr": overall["positive_reciprocal_rank_sum"] / positive_count,
            "by_group": groups, "failures": failures, "latency_median_ms": median(latencies),
            "latency_p95_ms": sorted(latencies)[int(len(rows) * 0.95)]}


def stats(result):
    return {k: result[k] for k in ("rows", "exact", "positive_exact", "hard_relation_misses",
                                   "reversed_hard_direction", "wrong_hard_inclusivity", "spurious_hard")}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", required=True, type=Path)
    parser.add_argument("--receipt", required=True, type=Path)
    args = parser.parse_args()
    train_path, dev_path = (ROOT / "data" / f"v14_structured_{split}.tsv" for split in ("train", "dev"))
    new_train, new_dev = map(read_split, (train_path, dev_path))
    for field in ("text", "scenario", "family"):
        if {r[field] for r in new_train} & {r[field] for r in new_dev}:
            raise ValueError(f"Author split overlap on {field}")
    train_compositions = {semantic_signature(r) for r in new_train}
    for row in new_dev:
        row["composition"] = ("unseen_annotated_composition" if semantic_signature(row) not in train_compositions
                              else "shared_annotated_composition")
    old = corpus()
    training, missed = prepared(old["train"], new_train)
    training_id = digest(training)
    fixed = {"v12_composition": v12_predictions, "v13_fixed_cue": site_predictions(cue_label)}
    for name, (kind, checksum) in OLD_MODELS.items():
        fixed[name] = learned(load_model(ROOT / "models" / f"v13_quantity_{kind}.json", checksum))
    general = {}
    structured = {}
    for name, baseline in fixed.items():
        general[name] = evaluate(baseline, old["dev"], native=name == "v12_composition")
        structured[name] = structure_metrics(lambda text: baseline_predictions(baseline, text), new_dev)
    general["structured_rule"] = evaluate(modern_predictions(fixed_rule), old["dev"])
    structured["structured_rule"] = structure_metrics(lambda text: structured_predictions(fixed_rule, text), new_dev)

    curve = []
    families = sorted({family for family, *_ in training if family.startswith("train/")})
    for size in (16, 32, len(families)):
        # Balanced nested family prefixes, with authored examples held constant.
        keep = {family for family in families if int(family.rsplit("/", 1)[1]) < size // 8}
        subset = [row for row in training if row[0] in keep or not row[0].startswith("train/")]
        weights, run = fit(subset, author_passes=3)
        document = model_document(weights, digest(subset))
        artifact_sha = sha256(document).hexdigest()
        args.model.write_bytes(document)
        model = load_candidate(args.model, artifact_sha)
        curve.append({"legacy_families": len(keep), **run, "model_bytes": len(document),
                      "artifact_sha256": artifact_sha,
                      "old_dev_factorized": stats(evaluate(modern_predictions(
                          lambda frame: model.rank(frame, mode="factor")), old["dev"])),
                      "authored_dev_factorized": {k: v for k, v in structure_metrics(
                          lambda text: structured_predictions(lambda f: model.rank(f, mode="factor"), text), new_dev
                      ).items() if k in ("required_structure_exact", "relation_exact", "scope_exact", "frames")}})
    assert digest(subset) == training_id
    for mode in ("joint", "factor", "hybrid"):
        def rank(frame):
            return model.rank(frame, mode=mode)
        general[mode] = evaluate(modern_predictions(rank), old["dev"])
        structured[mode] = structure_metrics(lambda text: structured_predictions(rank, text), new_dev)
    args.receipt.write_text(json.dumps({
        "schema": "v14-structured-author-development-v1", "admission": "NOT_ADMITTED",
        "seed": SEED, "epochs": EPOCHS, "initial_weights": 0, "initial_rate": RATE,
        "label_heads": HEADS, "training_sha256": training_id, "sha256": artifact_sha,
        "runtime": {"python": platform.python_version(), "system": platform.system(),
                    "machine": platform.machine()},
        "implementation_sha256": {p.name: sha256(p.read_bytes()).hexdigest() for p in (
            Path(__file__), ROOT / "src/psychohistory/decision_structured_language.py",
            ROOT / "scripts/v13_decision_corpus.py")},
        "feature_rows_per_head": [len(head) for head in weights],
        "peak_rss_kib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
        "corpus": {"v13_train": len(old["train"]), "v13_dev": len(old["dev"]),
                   "authored_train": len(new_train), "authored_dev": len(new_dev),
                   "train_frames": sum(len(r["gold"]) for r in new_train),
                   "dev_frames": sum(len(r["gold"]) for r in new_dev),
                   "unique_train_compositions": len(train_compositions),
                   "dev_composition_groups": dict(Counter(r["composition"] for r in new_dev)),
                   "source_sha256": {p.name: sha256(p.read_bytes()).hexdigest() for p in (train_path, dev_path)},
                   "unrepresented_authored_train": missed, "private_or_independent_examples": 0,
                   "synthetic_train_features": sum(f.startswith("train/") for f, *_ in training),
                   "author_passes": 3},
        "learning_curve": curve, "relation_development": general, "structured_development": structured,
    }, ensure_ascii=False, sort_keys=True, indent=2) + "\n")
    print(json.dumps({"model_sha256": artifact_sha, "model_bytes": len(document),
                      "relation": {k: stats(v) for k, v in general.items()},
                      "structured": {k: {field: v[field] for field in ("frames", "required_structure_exact",
                                                                     "relation_exact", "scope_exact", "hard_false_proposal")}
                                     for k, v in structured.items()}}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
