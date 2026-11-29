"""Compare equal-budget fictional supervision on separated author development families."""
from hashlib import sha256
import json
from time import process_time
from unicodedata import normalize

from psychohistory.decision_sequence_language import load_sequence
from train_v15_sequence import PATHS, ROOT, annotated, composed_metrics, fit

NEW_TRAIN = ROOT / "data/cr01_sequence_train.tsv"
NEW_DEV = ROOT / "data/cr01_sequence_dev.tsv"
OLD_DEV = ROOT / "data/v15_sequence_dev.tsv"
KEYS = ("frames", "anchor_recall", "required_frame_exact", "combined_scope_exact",
        "extra_anchors", "hard_false_proposal", "hard_miss")


def main():
    paths = (*PATHS, NEW_TRAIN, OLD_DEV, NEW_DEV)
    splits = {path: annotated(path) for path in paths}
    old_train = [*splits[PATHS[0]], *splits[PATHS[1]]]
    extra = splits[NEW_TRAIN]
    train = old_train + extra
    dev = splits[OLD_DEV] + splits[NEW_DEV]
    canonical = {"".join(normalize("NFKC", row[2]).split()) for row in train + dev}
    if len(canonical) != len(train + dev):
        raise ValueError("Duplicate normalized text in the selected corpora")
    if ({row[0] for row in splits[NEW_DEV]} & {row[0] for row in train + splits[OLD_DEV]}
            or {row[0] for row in extra} & {row[0] for row in old_train + dev}):
        raise ValueError("New author families overlap an existing split")
    print(json.dumps({path.name: {"rows": len(splits[path]), "sha256": sha256(path.read_bytes()).hexdigest()}
                      for path in paths}, ensure_ascii=False))
    baseline = (ROOT / "models/v15_sequence_zh.json").read_bytes()
    baseline_hash = "d9be4da83b893b1c6a2006bc6bb769c3549c013e2fe3f65fa0f3cdd657141fd5"
    for name, rows, epochs, constrained in (
        ("v15", None, 0, True),
        ("added_equal_size", old_train[:-len(extra)] + extra, 10, True),
        ("added_all", train, 10, True),
        ("added_all_short", train, 4, True),
        ("added_all_tokenwise", train, 10, False),
    ):
        started = process_time()
        if rows is None:
            payload, digest = baseline, baseline_hash
        else:
            training_digest = sha256(json.dumps(rows, ensure_ascii=False).encode()).hexdigest()
            payload = fit(rows, epochs, training_digest, sequence=constrained)
            digest = sha256(payload).hexdigest()
        model = load_sequence(payload, digest)
        fit_seconds = process_time() - started
        for strategy in ("learned", "hybrid"):
            if strategy == "hybrid" and not constrained:
                continue
            predict = model.hybrid_readings if strategy == "hybrid" else (
                lambda text: model.readings(text, constrained=constrained)
            )
            metrics = {path.name: {key: result[key] for key in KEYS}
                       for path in (OLD_DEV, NEW_DEV)
                       for result in [composed_metrics(splits[path], predict)]}
            print(json.dumps({"arm": name, "strategy": strategy, "rows": len(rows or old_train),
                              "epochs": epochs, "model_sha256": digest,
                              "cpu_seconds": round(fit_seconds, 3), "metrics": metrics}, ensure_ascii=False))


if __name__ == "__main__":
    main()
