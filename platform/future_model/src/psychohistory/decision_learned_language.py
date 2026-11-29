"""Offline structured quantity candidates. All outputs are provisional."""
from dataclasses import dataclass
from hashlib import sha256
import hmac
import json
from math import isfinite
from pathlib import Path
from unicodedata import normalize

from .decision_language import _lexical_candidates, _parts
from .decision_parser_registry import ParserSpec
from .decision_quantities import quantity_expression
from .decision_semantics import source_anchor


LABELS = ("none", "measurement", "upper_inclusive", "upper_strict", "lower_inclusive",
          "lower_strict", "preference", "revision")
SCHEMA = "quantity-relation-loglinear-v1"
MAX_MODEL_BYTES = 2_000_000
MAX_INPUT_BYTES = 12_000
# Do not cut at commas within quotations or digit groups (handled by _parts).
DELIMITERS = "。！？!?；;，,\n"


@dataclass(frozen=True)
class QuantitySite:
    source: str
    start: int
    quantity: dict
    following: str

    def anchor(self):
        anchor = self.quantity["anchor"]
        return {"source": anchor["source"], **anchor["span"]}

    def candidate(self, label):
        return {"source": self.source, "start": self.start, "end": self.start + len(self.source),
                "kind": label, "parts": {"quantity": self.anchor()}}


def sites(text: str) -> list[QuantitySite]:
    """Enumerate dimensioned quantities with their original clause and exact spans."""
    if len(text.encode("utf-8")) > MAX_INPUT_BYTES:
        return []
    digest = sha256(text.encode("utf-8")).hexdigest()
    result = []
    for clause, start in _parts(text, DELIMITERS):
        if len(clause) > 400:
            continue
        numbers = _lexical_candidates(clause, digest, compose=True)
        quantity = quantity_expression(clause, 0, numbers, digest)
        if not quantity or not quantity["unit"]:
            continue
        anchor = quantity["anchor"]
        quantity["anchor"] = source_anchor(anchor["source"], start + anchor["span"]["start"], digest)
        if scope := quantity.get("period_scope"):
            for key in ("anchor", "count_anchor"):
                if key in scope:
                    anchor = scope[key]
                    scope[key] = source_anchor(anchor["source"], start + anchor["span"]["start"], digest)
        following = text[start + len(clause):].lstrip()[:1]
        result.append(QuantitySite(clause, start, quantity, following))
        if len(result) > 96:
            return []
    return result


def features(site: QuantitySite) -> tuple[str, ...]:
    """Character context around a masked quantity, with directional position."""
    anchor = site.anchor()
    left = normalize("NFKC", site.source[:anchor["start"] - site.start]).casefold()
    right = normalize("NFKC", site.source[anchor["end"] - site.start:]).casefold()
    compact = "".join(("^" + left[-48:] + "◇" + right[:48] + "$" + site.following).split())
    keys = {"bias", "shape:" + site.quantity["kind"]}
    for size in (1, 2, 3):
        keys.update(f"{size}:{compact[i:i + size]}" for i in range(len(compact) - size + 1))
    return tuple(sorted(keys))


def model_document(weights: dict, training_sha256: str) -> bytes:
    payload = {"schema": SCHEMA, "labels": LABELS, "train_sha256": training_sha256, "weights": weights}
    return (json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":"),
                       allow_nan=False) + "\n").encode()


@dataclass(frozen=True)
class QuantityRelationModel:
    weights: dict
    digest: str

    def scores(self, keys):
        scores = dict.fromkeys(LABELS, 0.0)
        for key in keys:
            for label, weight in self.weights.get(key, {}).items():
                scores[label] += weight
        return scores

    def label(self, keys):
        scores = self.scores(keys)
        return max(LABELS, key=scores.__getitem__)

    def parse(self, raw):
        return [site.candidate(label) for site in sites(raw.text)
                if (label := self.label(features(site))) != "none"]


def load_model(path: Path, expected_sha256: str) -> QuantityRelationModel:
    with path.open("rb") as file:
        data = file.read(MAX_MODEL_BYTES + 1)
    digest = sha256(data).hexdigest()
    if len(data) > MAX_MODEL_BYTES or not hmac.compare_digest(digest, expected_sha256):
        raise ValueError("Candidate model size or digest mismatch")
    payload = json.loads(data)
    if (not isinstance(payload, dict) or set(payload) != {"schema", "labels", "train_sha256", "weights"}
            or payload["schema"] != SCHEMA or payload["labels"] != list(LABELS)):
        raise ValueError("Unsupported candidate model")
    training = payload["train_sha256"]
    if not isinstance(training, str) or len(training) != 64 or any(c not in "0123456789abcdef" for c in training):
        raise ValueError("Invalid training digest")
    weights = payload["weights"]
    if not isinstance(weights, dict):
        raise ValueError("Invalid candidate weights")
    for key, row in weights.items():
        if not 1 <= len(key) <= 40 or not isinstance(row, dict) or not row or not set(row) <= set(LABELS):
            raise ValueError("Invalid candidate weight row")
        if any(type(value) not in (float, int) or abs(value) > 1000 or not isfinite(value) for value in row.values()):
            raise ValueError("Invalid candidate weight")
    return QuantityRelationModel(weights, digest)


def register_candidate(registry, model):
    spec = ParserSpec("learned_quantity_zh", "0.13.0", "sha256:" + model.digest,
                      ("open_quantity_relation_proposals",), MAX_INPUT_BYTES)
    registry.register(spec, model.parse)
    registry.enable(spec.key)


def main():
    """Model-only inference for a local line of text, independent of the app."""
    import argparse
    import sys

    parser = argparse.ArgumentParser(description=main.__doc__)
    parser.add_argument("model", type=Path)
    parser.add_argument("sha256")
    args = parser.parse_args()
    try:
        model = load_model(args.model, args.sha256)
        text = sys.stdin.buffer.read(MAX_INPUT_BYTES + 1).decode("utf-8")
        if len(text.encode("utf-8")) > MAX_INPUT_BYTES:
            raise ValueError("Candidate input exceeds the local byte limit")
    except (OSError, ValueError) as error:
        parser.error(str(error))
    results = []
    for site in sites(text):
        scores = model.scores(features(site))
        labels = sorted(LABELS, key=lambda label: -scores[label])
        results.append({"source": site.source, "quantity": site.quantity, "top": labels[0],
                        "ranked_alternatives": [label for label in labels if scores[label] > scores["none"]]})
    print(json.dumps({"admission": "NOT_ADMITTED", "authority": "NONE", "artifact_sha256": model.digest,
                      "sites": results}, ensure_ascii=False))


if __name__ == "__main__":
    main()
