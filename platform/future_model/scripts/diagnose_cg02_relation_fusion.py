"""Compare frozen relation and span evidence on unchanged and new development sets."""

import argparse
from collections import Counter
from functools import cache
from hashlib import sha256
import json
from pathlib import Path
import resource
from statistics import median
import sys
from time import perf_counter, process_time

from diagnose_cr04_fusion import new, old, fixed, fixed_predictions, model, native
from psychohistory.decision_language import _lexical_candidates
from psychohistory.decision_parser_registry import _ground
from psychohistory.decision_sequence_language import _NUMERALS, _quantity_span
from train_v15_sequence import ROOT, PATHS, annotated, composed_metrics, corpus, evaluate, read_split, structure_metrics


DIAGNOSTIC = ROOT / "data/cg02_relation_diagnostic.tsv"
SOFT_RELATIONS = {"measurement", "preference", "revision"}


def has_numeric_witness(source):
    return any(item["kind"] == "quantity" for item in
               _lexical_candidates(source, sha256(source.encode()).hexdigest(), compose=True))


def numeral(character):
    return character.isdecimal() or character in _NUMERALS


def has_numeral(source):
    return any(map(numeral, source))


def reconcile(sequence, structured, *, anchor_filter=None, recover=frozenset()):
    """Keep source spans and speech-act status from the sequence arm."""
    prior = {_quantity_span(item): item for item in structured}
    output = []
    for candidate in sequence:
        first, last = _quantity_span(candidate)
        source = candidate["parts"]["quantity"]["source"]
        if anchor_filter and (first, last) not in prior and not anchor_filter(source):
            continue
        aligned = prior.get((first, last))
        if (candidate["kind"] == "none" and candidate["reading"] == "direct" and aligned
                and aligned["reading"] == "direct" and aligned["kind"] in recover):
            candidate = {**candidate, "kind": aligned["kind"]}
        output.append(candidate)
    return output


@cache
def predictions(text):
    return native(text), fixed_predictions(text, fixed)


ARMS = {
    "v014": lambda text: predictions(text)[1],
    "v015": lambda text: predictions(text)[0],
    "lexical_only": lambda text: reconcile(*predictions(text), anchor_filter=has_numeric_witness),
    "measurement_only": lambda text: reconcile(*predictions(text), recover={"measurement"}),
    "lexical_and_measurement": lambda text: reconcile(*predictions(text), anchor_filter=has_numeric_witness,
                                                     recover={"measurement"}),
    "all_nonhard": lambda text: reconcile(*predictions(text), anchor_filter=has_numeric_witness, recover=SOFT_RELATIONS),
    "open_unit_measurement": lambda text: reconcile(*predictions(text), anchor_filter=has_numeral,
                                                  recover={"measurement"}),
}


def labels(output):
    return [(*_quantity_span(item), item["kind"]) for item in output if item["kind"] != "none"]


def relation_regressions(synthetic):
    counts = Counter()
    for row in synthetic:
        actual = (labels(ARMS["v015"](row["text"])), labels(ARMS["v014"](row["text"])))
        expected = [(*row["quantity"], row["label"])] if row["label"] != "none" else []
        if actual[0] != expected and actual[1] == expected:
            cause = "no_relation" if not actual[0] else "extra_relations" if len(actual[0]) > len(expected) else "relation"
            counts[(row["family"], cause)] += 1
    return [{"family": family, "failure": cause, "turns": count} for (family, cause), count in sorted(counts.items())]


def runtime(rows):
    results = {}
    for name in ("v015", "lexical_and_measurement", "open_unit_measurement"):
        samples = []
        for text in rows:
            start = perf_counter()
            sequence = native(text)
            if name != "v015":
                witness = has_numeric_witness if name == "lexical_and_measurement" else has_numeral
                sequence = reconcile(sequence, fixed_predictions(text, fixed), anchor_filter=witness,
                                     recover={"measurement"})
            _ground(text, sequence)
            samples.append((perf_counter() - start) * 1000)
        results[name] = {"median_ms": round(median(samples), 3),
                         "p95_ms": round(sorted(samples)[(95 * len(samples) + 99) // 100 - 1], 3)}
    return results


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    started, cpu_at_start = perf_counter(), process_time()
    splits = corpus()
    synthetic = splits["dev"]
    diagnostic = annotated(DIAGNOSTIC)
    existing = {row[2] for path in PATHS for row in annotated(path)}
    existing.update(row["text"] for rows in splits.values() for row in rows)
    existing.update(row["text"] for row in old)
    existing.update(row[2] for row in new)
    diagnostic_texts = [row[2] for row in diagnostic]
    assert len(diagnostic_texts) == len(set(diagnostic_texts)) and not set(diagnostic_texts) & existing
    metrics = {}
    for name, predict in ARMS.items():
        metrics[name] = {
            "synthetic": evaluate(lambda text, _: labels(predict(text)), synthetic),
            "complex": structure_metrics(lambda text: {_quantity_span(item): (
                [item["kind"]], item["reading"], item["parts"]) for item in predict(text)}, old),
            "composed": composed_metrics(new, predict),
            "expression_families": composed_metrics(diagnostic, predict),
        }
    counts = {name: {group: {key: value for key, value in scores.items() if not key.startswith("latency_")}
                     for group, scores in groups.items()} for name, groups in metrics.items()}
    count_data = json.dumps(counts, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()
    peak_rss = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    result = {
        "scope": "AUTHOR_DEVELOPMENT_DIAGNOSTIC_NO_FIT",
        "frozen_models": {"v014": fixed.digest, "v015": model.digest},
        "diagnostic_sha256": sha256(DIAGNOSTIC.read_bytes()).hexdigest(),
        "diagnostic_text_overlap": 0,
        "synthetic_regression": relation_regressions(synthetic),
        "metrics": metrics,
        "deterministic_metrics_sha256": sha256(count_data).hexdigest(),
        "local_samples": runtime(diagnostic_texts),
        "wall_seconds": round(perf_counter() - started, 3),
        "cpu_seconds": round(process_time() - cpu_at_start, 3),
        "peak_rss_kib": peak_rss // 1024 if sys.platform == "darwin" else peak_rss,
    }
    args.output.write_text(json.dumps(result, ensure_ascii=False, sort_keys=True, indent=2) + "\n")


if __name__ == "__main__":
    main()
