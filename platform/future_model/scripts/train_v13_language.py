"""Fit and compare offline candidates on the versioned original decision templates."""
import argparse
from collections import Counter, defaultdict
from hashlib import sha256
import json
from math import exp, log, sqrt
from pathlib import Path
import platform
import random
import resource
from statistics import median
from time import perf_counter, process_time

from psychohistory.contracts import canonical
from psychohistory.decision_language_candidate import _OPERATORS, parse
from psychohistory.decision_learned_language import (
    LABELS, QuantityRelationModel, features, load_model, model_document, sites,
)
from psychohistory.decision_parser_registry import RawTurn
from v13_decision_corpus import corpus


SEED = 1307
EPOCHS = 12
STEP = 0.18
HARD = {"lower_strict", "upper_strict", "lower_inclusive", "upper_inclusive"}


def digest(value):
    return sha256(canonical(value).encode()).hexdigest()


def site_at(row):
    for site in sites(row["text"]):
        anchor = site.anchor()
        if [anchor["start"], anchor["end"]] == row["quantity"]:
            return site
    return None


def prepared(rows):
    return [(features(site), LABELS.index(row["label"]))
            for row in rows if (site := site_at(row)) is not None]


def loglinear(training):
    """Multiclass NLL, zero initialization, shuffled SGD with epoch decay."""
    params = {}
    loss_curve = []
    rng = random.Random(SEED)
    indexes = list(range(len(training)))
    for epoch in range(EPOCHS):
        rng.shuffle(indexes)
        total = 0.0
        for index in indexes:
            keys, label = training[index]
            rows = [params.setdefault(key, [0.0] * len(LABELS)) for key in keys]
            factor = 1 / sqrt(len(keys))
            scores = [sum(column) * factor for column in zip(*rows)]
            maximum = max(scores)
            exponents = [exp(score - maximum) for score in scores]
            denominator = sum(exponents)
            total += maximum + log(denominator) - scores[label]
            rate = STEP * factor / sqrt(epoch + 1)
            delta = [rate * ((i == label) - e / denominator) for i, e in enumerate(exponents)]
            for row in rows:
                for i, value in enumerate(delta):
                    row[i] += value
        loss_curve.append(total / len(training))
    # Normalizing logits by the same positive factor does not change rank.
    weights = {key: {label: round(value, 9) for label, value in zip(LABELS, row)}
               for key, row in params.items()}
    return weights, loss_curve


def multinomial(training):
    counts = [Counter() for _ in LABELS]
    for keys, index in training:
        counts[index].update(keys)
    vocabulary = set().union(*counts)
    denominators = [sum(row.values()) + len(vocabulary) for row in counts]
    weights = {key: {label: log((row[key] + 1) / denominator)
                     for label, row, denominator in zip(LABELS, counts, denominators)}
               for key in vocabulary}
    return QuantityRelationModel(weights, "")


def v12_predictions(text, _sites):
    raw = RawTurn(text, "public-development", 0, 0, 0)
    return [(item["parts"]["quantity"]["start"], item["parts"]["quantity"]["end"], item["kind"])
            for item in parse(raw)]


def cue_label(site):
    if site.following in {"?", "？"}:
        return "none"
    start = site.anchor()["start"] - site.start
    left = site.source[:start].rstrip()
    for operator in sorted(_OPERATORS, key=len, reverse=True):
        if left.endswith(operator):
            return _OPERATORS[operator]
    return "none"


def site_predictions(classify):
    def predict(_text, raw_sites):
        return [(site.anchor()["start"], site.anchor()["end"], label)
                for site in raw_sites if (label := classify(site)) != "none"]
    return predict


def evaluate(predict, rows, *, native=False):
    stats = Counter()
    latency = []
    family = defaultdict(Counter)
    labels = defaultdict(Counter)
    domains = defaultdict(Counter)
    for row in rows:
        start = perf_counter()
        candidates = [] if native else sites(row["text"])
        output = predict(row["text"], candidates)
        latency.append((perf_counter() - start) * 1000)
        label = row["label"]
        span = tuple(row["quantity"])
        pred = next((kind for first, last, kind in output if (first, last) == span), "none")
        exact = output == ([] if label == "none" else [(*span, label)])
        for tally in (stats, family[row["family"]], labels[label], domains[row["scenario"]]):
            tally["rows"] += 1
            tally["exact"] += exact
            tally["positives"] += label != "none"
            tally["oracle_recall"] += label != "none" and (
                (pred == label) if native else any(
                    (site.anchor()["start"], site.anchor()["end"]) == span for site in candidates
                )
            )
            tally["positive_exact"] += exact and label != "none"
            tally["extra_span_proposals"] += sum((first, last) != span for first, last, _ in output)
            tally["no_relation_false_proposal"] += label == "none" and bool(output)
            tally["hard_relation_misses"] += label in HARD and pred not in HARD
            tally["reversed_hard_direction"] += label in HARD and pred in HARD and label.split("_")[0] != pred.split("_")[0]
            tally["wrong_hard_inclusivity"] += (label in HARD and pred in HARD and label != pred
                                                and label.split("_")[0] == pred.split("_")[0])
            tally["hard_miss_or_wrong_direction"] += label in HARD and label != pred
            tally["spurious_hard"] += label not in HARD and any(kind in HARD for _, _, kind in output)
            tally["abstentions"] += not output
    return {**stats, "latency_ms_median": median(latency), "latency_ms_p95": sorted(latency)[int(len(latency) * 0.95)],
            "by_family": family, "by_label": labels, "by_domain": domains}


def learned(model):
    return site_predictions(lambda site: model.label(features(site)))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", type=Path, required=True)
    parser.add_argument("--nb-model", type=Path, required=True)
    parser.add_argument("--receipt", type=Path, required=True)
    args = parser.parse_args()
    if len({path.resolve() for path in (args.model, args.nb_model, args.receipt)}) != 3 or any(
        path.exists() for path in (args.model, args.nb_model, args.receipt)
    ):
        parser.error("Use three distinct new output paths")
    rows = corpus(SEED)
    if len(prepared(rows["train"])) != len(rows["train"]):
        raise ValueError("Unaligned training quantity span")
    dev = rows["dev"]
    result = {
        "dataset": {"source": "Original project-authored fictional templates", "scope": "v0.13 authorized cloud fit",
                    "split_rows": {k: len(v) for k, v in rows.items()},
                    "expression_families": {k: len({row["family"] for row in v}) for k, v in rows.items()},
                    "distinct_masked_feature_vectors": {k: len({keys for keys, _ in prepared(v)})
                                                        for k, v in rows.items()},
                    "split_sha256": {k: digest(v) for k, v in rows.items()},
                    "corpus_source_sha256": sha256(Path(__file__).with_name("v13_decision_corpus.py").read_bytes()).hexdigest(),
                    "trainer_sha256": sha256(Path(__file__).read_bytes()).hexdigest(),
                    "candidate_source_sha256": sha256(Path("src/psychohistory/decision_learned_language.py").read_bytes()).hexdigest()},
        "configuration": {"seed": SEED, "epochs": EPOCHS, "initial_step": STEP,
                          "initial_weights": "zero", "model_selection": "fixed full train run",
                          "platform": platform.platform(), "python": platform.python_version(),
                          "expected_rss_unit": "KiB on Linux"},
        "development": {"v012_compositional": evaluate(v12_predictions, dev, native=True),
                        "same_generator_fixed_cues": evaluate(site_predictions(cue_label), dev)},
        "curve": [],
    }
    for family_count in (1, 2, 4, 6):
        subset = [row for row in rows["train"] if int(row["family"].rsplit("/", 1)[1]) < family_count]
        training = prepared(subset)
        start, cpu = perf_counter(), process_time()
        weights, losses = loglinear(training)
        fit_seconds, fit_cpu_seconds = perf_counter() - start, process_time() - cpu
        blob = model_document(weights, digest(subset))
        model_sha = sha256(blob).hexdigest()
        metrics = evaluate(learned(QuantityRelationModel(weights, model_sha)), dev)
        result["curve"].append({"rows": len(subset), "families": family_count * len(LABELS),
                                "train_sha256": digest(subset), "artifact_sha256": model_sha,
                                "model_bytes": len(blob), "weight_count": sum(map(len, weights.values())),
                                "fit_seconds": fit_seconds, "fit_cpu_seconds": fit_cpu_seconds,
                                "fit_process_peak_rss": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                                "online_nll_by_epoch": losses,
                                "dev_exact": metrics["exact"], "dev_positive_exact": metrics["positive_exact"]})
    with args.model.open("xb") as stream:
        stream.write(blob)
    frozen = load_model(args.model, model_sha)
    result["development"]["loglinear"] = evaluate(learned(frozen), dev)
    started, cpu = perf_counter(), process_time()
    baseline = multinomial(training)
    result["multinomial_fit"] = {"seconds": perf_counter() - started, "cpu_seconds": process_time() - cpu,
                                 "process_peak_rss": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss}
    nb_blob = model_document(baseline.weights, digest(rows["train"]))
    nb_sha = sha256(nb_blob).hexdigest()
    with args.nb_model.open("xb") as stream:
        stream.write(nb_blob)
    baseline = load_model(args.nb_model, nb_sha)
    result["multinomial_fit"].update(artifact_sha256=nb_sha, model_bytes=len(nb_blob),
                                     weight_count=sum(map(len, baseline.weights.values())),
                                     initialization="add-one counts")
    result["development"]["multinomial"] = evaluate(learned(baseline), dev)
    with args.receipt.open("x", encoding="utf-8") as stream:
        json.dump(result, stream, indent=2, ensure_ascii=False, sort_keys=True)
        stream.write("\n")
    print(f"model={model_sha} rows={len(training)} dev={len(dev)}")


if __name__ == "__main__":
    main()
