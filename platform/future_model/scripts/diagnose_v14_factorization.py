"""Replay the frozen v0.14 factor heads and ablate supervision and feature families."""
import argparse
from collections import Counter
import json
from pathlib import Path
from time import perf_counter

from psychohistory.decision_structured_language import StructuredModel, hypotheses
from train_v14_language import (
    ROOT, fit, modern_predictions, prepared, read_split, semantic_signature, stats,
    structure_metrics, structured_predictions,
)
from train_v13_language import evaluate
from v13_decision_corpus import corpus


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    benchmark = corpus()
    author, complex_dev = (read_split(ROOT / "data" / f"v14_structured_{split}.tsv")
                           for split in ("train", "dev"))
    signatures = {semantic_signature(row) for row in author}
    for row in complex_dev:
        row["composition"] = "seen" if semantic_signature(row) in signatures else "unseen"
    rows, missing = prepared(benchmark["train"], author)
    prefix = ("cue:", "scope:", "role:", "shape:", "unit:")
    count = lambda row: int(row[0].rsplit("/", 1)[1]) if row[0].startswith("train/") else 0
    two_templates = [row for row in rows if count(row) < 2]
    configurations = [
        ("two_templates", two_templates, 3),
        ("full_balanced", rows, 3),
        ("equal_weight", rows, 1),
        ("author_eight_passes", rows, 8),
        ("lexical_only", [(fam, tuple(k for k in keys if not k.startswith(prefix)), label, scope)
                          for fam, keys, label, scope in rows], 3),
        ("structured_only", [(fam, tuple(k for k in keys if k == "bias" or k.startswith(prefix)), label, scope)
                             for fam, keys, label, scope in rows], 3),
    ]
    outputs = {}
    start = perf_counter()
    for name, training, passes in configurations:
        weights, run = fit(training, author_passes=passes)
        model = StructuredModel(tuple(weights), "diagnostic-only")
        result = {"training": run, "author_passes": passes, "features_by_head": [len(head) for head in weights]}
        for mode in ("factor", "joint"):
            def rank(frame):
                return model.rank(frame, mode=mode)
            synthetic = evaluate(modern_predictions(rank), benchmark["dev"])
            structure = structure_metrics(lambda text: structured_predictions(rank, text), complex_dev)
            confused = Counter()
            for row in benchmark["dev"]:
                target = row["label"]
                predicted = {tuple((f.parts["quantity"][key] for key in ("start", "end"))): rank(f)[0][0]
                             for f in hypotheses(row["text"])}.get(tuple(row["quantity"]), "none")
                if predicted != target:
                    confused[f"{target}->{predicted}"] += 1
            result[mode] = {"synthetic": stats(synthetic), "confusion": dict(confused),
                            "complex": {k: structure.get(k, 0) for k in ("required_structure_exact",
                                        "structure_exact_turn", "hard_wrong_direction", "hard_wrong_boundary",
                                        "hard_false_proposal", "hard_miss")}}
        outputs[name] = result
        print(name, result["factor"]["synthetic"]["exact"], result["joint"]["synthetic"]["exact"], flush=True)
    args.output.write_text(json.dumps({"unrepresented_author_frames": missing, "arms": outputs,
                                      "wall_seconds": perf_counter() - start},
                                     ensure_ascii=False, sort_keys=True, indent=2) + "\n")


if __name__ == "__main__":
    main()
