"""Compare structurally supported role spans on frozen and separate author data."""

import argparse
from collections import Counter
from functools import cache
from hashlib import sha256
import json
from pathlib import Path
import resource
import sys
from time import process_time

from diagnose_cg02_relation_fusion import ARMS, DIAGNOSTIC, labels
from diagnose_cg02_scope_alignment import proposals
from diagnose_cr04_fusion import fixed, new, old
from psychohistory.decision_parser_registry import RawTurn, _ground
from psychohistory.decision_sequence_fusion import SequenceFusionModel
from psychohistory.decision_sequence_language import _quantity_span, load_sequence, tagged_spans
from psychohistory.decision_sequence_roles import ROLES, SCHEMA, features, overlaps, rank_role_parts, span_options
from train_v15_sequence import PATHS, annotated, composed_metrics, corpus, evaluate, fit as fit_sequence, structure_metrics


@cache
def frames(text):
    inputs = proposals(text, time=True, uncertainty=True)
    structural = {_quantity_span(item): item for item in ARMS["v014"](text)}
    return [(row, structural.get(_quantity_span(row))) for row in inputs]


def role_gold(tags):
    roles = {}
    for role, start, end in tagged_spans(tags):
        if role in ROLES:
            roles[role] = (start, end)
        elif role == "quantity":
            yield (start, end), roles
            roles = {}


def fold_proposals(texts):
    families = sorted({row[0] for row in texts})
    for family in families:
        fitting = [row for row in texts if row[0] != family]
        training_digest = sha256(json.dumps(fitting, ensure_ascii=False).encode()).hexdigest()
        weights = fit_sequence(fitting, 10, training_digest)
        model_digest = sha256(weights).hexdigest()
        sequence = load_sequence(weights, model_digest)
        model = SequenceFusionModel(sequence, fixed, model_digest, aligned_scopes=True)
        for row in texts:
            if row[0] != family:
                continue
            text = row[2]
            earlier = {_quantity_span(item): item for item in ARMS["v014"](text)}
            result = model.parse(RawTurn(text, "cg02-domain-fold", 1, 1, 0))
            try:
                _ground(text, result)
            except ValueError:
                result = []
            yield row, [(item, earlier.get(_quantity_span(item))) for item in result]


def training_examples(*, leave_family_out):
    texts = [row for path in PATHS for row in annotated(path)]
    supported, kept = Counter(), []
    inputs = fold_proposals(texts) if leave_family_out else ((row, frames(row[2])) for row in texts)
    for (family, _, text, tags, _), predicted in inputs:
        gold = dict(role_gold(tags))
        for row, structural in predicted:
            roles = gold.get(_quantity_span(row), {})
            for role, expected in roles.items():
                options = span_options(role, row, structural["parts"] if structural else {})
                if len(options) != 2:
                    continue
                actual = [(option[1]["start"], option[1]["end"]) for option in options]
                supported[(role, "choice")] += 1
                if expected in actual:
                    supported[(role, "supervised")] += 1
                    kept.append((family, [features(text, row, role, option) for option in options],
                                 actual.index(expected)))
    return kept, {f"{role}/{key}": count for (role, key), count in sorted(supported.items())}


def fit(examples, epochs):
    weights = Counter()
    totals = Counter()
    for _ in range(epochs):
        for _, options, expected in examples:
            predicted = max(range(len(options)), key=lambda i: sum(weights[key] for key in options[i]))
            if predicted != expected:
                weights.update(options[expected])
                weights.subtract(options[predicted])
            totals.update(weights)
    return totals


def rank_readings(text, weights):
    output = [rank_role_parts(text, row, structural["parts"] if structural else {}, weights)
              for row, structural in frames(text)]
    _ground(text, output)
    return output


def boundary_substitution(text):
    output = []
    for row, structured in frames(text):
        parts = dict(row["parts"])
        if (structured and (structured["kind"], structured["reading"]) == (row["kind"], row["reading"])
                and structured["parts"].get("subject") == parts.get("subject")):
            alternative = structured["parts"]
            operator, old_operator = parts.get("operator"), alternative.get("operator")
            if old_operator and operator and overlaps(old_operator, operator):
                operator = old_operator
            metric, old_metric = parts.get("metric"), alternative.get("metric")
            if (old_metric and metric and operator and old_metric["end"] == operator["start"]
                    and overlaps(old_metric, metric) and not any(overlaps(node, old_metric) for node in row["scopes"])):
                metric = old_metric
            if not (metric and operator and overlaps(metric, operator)):
                for role, part in (("metric", metric), ("operator", operator)):
                    if part and row["start"] <= part["start"] < part["end"] <= row["end"]:
                        parts[role] = part
        output.append({**row, "parts": parts})
    _ground(text, output)
    return output


def available_roles(rows):
    counts = Counter()
    for text, expected in rows:
        for row, structural in frames(text):
            for role, span in expected.get(_quantity_span(row), {}).items():
                if role not in ROLES:
                    continue
                options = span_options(role, row, structural["parts"] if structural else {})
                actual = [(anchor["start"], anchor["end"]) if anchor else None for _, anchor in options]
                counts[(role, "count")] += 1
                counts[(role, "current_matches")] += actual[0] == span
                counts[(role, "alternative_matches")] += actual[0] != span and span in actual[1:]
    return {f"{role}/{key}": count for (role, key), count in sorted(counts.items())}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--leave-family-out", action="store_true")
    parser.add_argument("--weights-output", type=Path)
    args = parser.parse_args()
    started = process_time()
    examples, coverage = training_examples(leave_family_out=args.leave_family_out)
    one_pass = fit(examples, 1)
    four_pass = fit(examples, 4)
    measure = {}
    for name, predict in (
        ("baseline", lambda text: [item for item, _ in frames(text)]),
        ("substitution", boundary_substitution),
        ("one_pass", lambda text: rank_readings(text, one_pass)),
        ("four_pass", lambda text: rank_readings(text, four_pass)),
    ):
        metrics = {
            "synthetic": evaluate(lambda text, _: labels(predict(text)), corpus()["dev"]),
            "complex": structure_metrics(lambda text: {
                _quantity_span(item): ([item["kind"]], item["reading"], item["parts"]) for item in predict(text)
            }, old),
            "composed": composed_metrics(new, predict),
            "families": composed_metrics(annotated(DIAGNOSTIC), predict),
        }
        measure[name] = {group: {key: value for key, value in scores.items() if not key.startswith("latency_")}
                         for group, scores in metrics.items()}
    weights = {name: sorted((role, key, value) for (role, key), value in model.items() if value)
               for name, model in (("one_pass", one_pass), ("four_pass", four_pass))}
    proposal_ceiling = {
        "complex": available_roles((row["text"], {entry["parts"]["quantity"]: entry["parts"]
                                                  for entry in row["gold"]}) for row in old),
        "composed": available_roles((text, dict(role_gold(tags))) for _, _, text, tags, _ in new),
        "new_families": available_roles((text, dict(role_gold(tags))) for _, _, text, tags, _ in annotated(DIAGNOSTIC)),
    }
    encoded = json.dumps({"weights": weights, "metrics": measure, "proposal_ceiling": proposal_ceiling},
                         sort_keys=True, ensure_ascii=False)
    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    result = {"scope": ("PROJECT_AUTHORED_LEAVE_STORY_OUT_SEQUENCE_PROPOSALS" if args.leave_family_out
                        else "PROJECT_AUTHORED_TRAINING_WITH_FROZEN_BASE_PROPOSALS"),
              "training_coverage": coverage,
              "training_families": dict(sorted(Counter(family for family, _, _ in examples).items())),
              "training_labels": {"current": sum(index == 0 for _, _, index in examples),
                                  "structured_alternative": sum(index == 1 for _, _, index in examples)},
              "proposal_ceiling": proposal_ceiling,
              "joint_score_sha256": sha256(encoded.encode()).hexdigest(), "metrics": measure, "weights": weights,
              "cpu_seconds": round(process_time() - started, 3),
              "peak_rss_kib": peak // 1024 if sys.platform == "darwin" else peak}
    args.output.write_text(json.dumps(result, sort_keys=True, ensure_ascii=False, indent=2) + "\n")
    if args.weights_output is not None:
        artifact = {"schema": SCHEMA, "training_receipt_sha256": result["joint_score_sha256"], "weights": weights["four_pass"]}
        args.weights_output.write_text(json.dumps(artifact, ensure_ascii=False, separators=(",", ":")) + "\n")


if __name__ == "__main__":
    main()
