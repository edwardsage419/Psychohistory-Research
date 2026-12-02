"""Ablate time and uncertainty scope reconciliation against frozen scores."""

import argparse
from hashlib import sha256
import json
from pathlib import Path

from diagnose_cg02_relation_fusion import ARMS, DIAGNOSTIC, labels
from diagnose_cr04_fusion import new, old
from psychohistory.decision_parser_registry import _ground
from psychohistory.decision_sequence_fusion import align_scopes
from psychohistory.decision_sequence_language import _quantity_span
from train_v15_sequence import annotated, composed_metrics, corpus, evaluate, structure_metrics


def proposals(text, *, time, uncertainty):
    rows = ARMS["open_unit_measurement"](text)
    result = [align_scopes(text, row, time=time, uncertainty=uncertainty) for row in rows]
    _ground(text, result)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    synthetic = corpus()["dev"]
    results = {}
    for label, time, uncertainty in (
        ("baseline", False, False), ("time_only", True, False),
        ("uncertainty_only", False, True), ("joint", True, True),
    ):
        def predict(text):
            return proposals(text, time=time, uncertainty=uncertainty)

        outcomes = {
            "synthetic": evaluate(lambda text, _: labels(predict(text)), synthetic),
            "complex": structure_metrics(lambda text: {_quantity_span(item): (
                [item["kind"]], item["reading"], item["parts"]) for item in predict(text)}, old),
            "composed": composed_metrics(new, predict),
            "expression_families": composed_metrics(annotated(DIAGNOSTIC), predict),
        }
        results[label] = {name: {key: val for key, val in row.items() if not key.startswith("latency_")}
                          for name, row in outcomes.items()}
    data = json.dumps(results, ensure_ascii=False, sort_keys=True, indent=2) + "\n"
    args.output.write_text(data)
    print(sha256(data.encode()).hexdigest())


if __name__ == "__main__":
    main()
