"""Offline preparation and fixture inference for a sparse structured ranker."""

import argparse
from contextlib import closing, contextmanager
import hashlib
import json
import math
from pathlib import Path
import re
import sqlite3
import unicodedata


MASSIVE_ARCHIVE = "https://amazon-massive-nlu-dataset.s3.amazonaws.com/amazon-massive-dataset-1.1.tar.gz"
MASSIVE_SOURCE = {
    "kind": "public", "id": "MASSIVE", "release": "1.1",
    "url": MASSIVE_ARCHIVE, "license": "CC-BY-4.0",
}
FIXTURE_SOURCE = {"kind": "synthetic_fixture", "id": "v12-ranker-fixture"}
SPACE = "sparse-structured-v1"
FIXTURE_WEIGHTS = {"distance": {"distance": -1}, "cue": {"distance": -1, "cue": 3}}


def _encode(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=False, allow_nan=False, separators=(",", ":"))


def digest(value):
    return hashlib.sha256(_encode(value).encode("utf-8")).hexdigest()


def _object(value, keys, name):
    if not isinstance(value, dict) or value.keys() != set(keys.split()):
        raise ValueError(f"invalid {name} fields")


def _text(value, name):
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"missing {name}")
    return value


def _normalized(value, name):
    return " ".join(unicodedata.normalize("NFKC", _text(value, name)).casefold().split())


def _check_source(source, receipt, examples_hash):
    if source == FIXTURE_SOURCE and receipt is None:
        return
    if source != MASSIVE_SOURCE:
        raise ValueError("unsupported source or license")
    _object(receipt, "source archive_sha256 license_sha256 examples_sha256 scope reviewer attribution", "license receipt")
    if (
        receipt["source"] != source
        or receipt["scope"] != "offline_ranker_training"
        or receipt["examples_sha256"] != examples_hash
    ):
        raise ValueError("license receipt does not cover these examples and purpose")
    for name in ("archive_sha256", "license_sha256"):
        if not isinstance(receipt[name], str) or not re.fullmatch(r"[0-9a-f]{64}", receipt[name]):
            raise ValueError(f"invalid license receipt {name}")
    for name in ("reviewer", "attribution"):
        _text(receipt[name], f"license receipt {name}")


def _candidates(candidates, *, labeled):
    if not isinstance(candidates, list) or not candidates:
        raise ValueError("expected a nonempty candidate list")
    ids = set()
    labels = set()
    for candidate in candidates:
        keys = "id features relevant" if labeled else "id features"
        _object(candidate, keys, "candidate")
        identity = _text(candidate["id"], "candidate id")
        if identity in ids:
            raise ValueError("duplicate candidate id")
        ids.add(identity)
        features = candidate["features"]
        if not isinstance(features, dict):
            raise ValueError("features must be a sparse mapping")
        for name, value in features.items():
            if not isinstance(name, str) or not re.fullmatch(r"[a-z][a-z0-9_.:-]{0,127}", name):
                raise ValueError("invalid feature name")
            # Bound the numeric contract so subtraction and fixture scoring stay finite.
            if type(value) not in (int, float) or not -1e12 <= value <= 1e12:
                raise ValueError("feature values must be finite numbers within ±1e12")
        if labeled:
            if type(candidate["relevant"]) is not bool:
                raise ValueError("relevance must be boolean")
            labels.add(candidate["relevant"])
    if labeled and labels != {True, False}:
        raise ValueError("each query needs a positive and a negative candidate")


def prepare(bundle, receipt=None):
    """Check a local train/dev bundle and return a deterministic preparation plan."""
    _object(bundle, "schema source examples", "bundle")
    if type(bundle["schema"]) is not int or bundle["schema"] != 1:
        raise ValueError("unsupported bundle schema")
    examples = bundle["examples"]
    if not isinstance(examples, list):
        raise ValueError("examples must be a list")
    counts = {"train": 0, "dev": 0}
    ids = set()
    assignments = {}
    pair_count = 0
    for example in examples:
        _object(example, "id split family source_group text candidates", "example")
        split = example["split"]
        if split not in ("train", "dev"):
            raise ValueError("only train/dev splits are accepted")
        identity = _normalized(example["id"], "example id")
        if identity in ids:
            raise ValueError("duplicate example id")
        ids.add(identity)
        for field in ("family", "source_group", "text"):
            key = field, _normalized(example[field], field)
            if assignments.setdefault(key, split) != split:
                raise ValueError(f"cross-split overlap in {field}")
        candidates = example["candidates"]
        _candidates(candidates, labeled=True)
        counts[split] += 1
        if split == "train":
            positives = sum(candidate["relevant"] for candidate in candidates)
            pair_count += positives * (len(candidates) - positives)
    if not all(counts.values()):
        raise ValueError("both train and dev must be populated")
    examples_hash = digest(examples)
    _check_source(bundle["source"], receipt, examples_hash)
    return {
        "feature_space": SPACE, "source": bundle["source"], "examples_sha256": examples_hash,
        "license_receipt_sha256": digest(receipt) if receipt is not None else None,
        "counts": counts, "train_pair_count": pair_count,
        "objective": "pairwise_logistic_l2", "fitting_performed": False,
        "examples": examples,
    }


def training_pairs(plan):
    """Stream sparse differences from a validated plan, with no optimizer."""
    if digest(plan["examples"]) != plan["examples_sha256"]:
        raise ValueError("prepared examples changed")
    for example in plan["examples"]:
        if example["split"] != "train":
            continue
        positives = [item["features"] for item in example["candidates"] if item["relevant"]]
        negatives = [item["features"] for item in example["candidates"] if not item["relevant"]]
        for positive in positives:
            for negative in negatives:
                difference = {}
                for name in sorted(positive.keys() | negative.keys()):
                    delta = positive.get(name, 0) - negative.get(name, 0)
                    if delta:
                        difference[name] = delta
                yield example["id"], difference


def _fixture_payload(name):
    if name not in FIXTURE_WEIGHTS:
        raise ValueError("unknown fixture artifact")
    return {
        "schema": 1, "kind": "hand_authored_fixture", "feature_space": SPACE,
        "name": name, "weights": FIXTURE_WEIGHTS[name],
    }


@contextmanager
def _store(path, *, write=False):
    if not write and not Path(path).is_file():
        raise ValueError("no active fixture artifact")
    with closing(sqlite3.connect(path)) as db, db:
        db.execute("BEGIN IMMEDIATE" if write else "BEGIN")
        if write:
            db.execute("CREATE TABLE IF NOT EXISTS artifacts (id TEXT PRIMARY KEY, payload TEXT NOT NULL)")
            db.execute(
                "CREATE TABLE IF NOT EXISTS history "
                "(step INTEGER PRIMARY KEY, artifact_id TEXT NOT NULL)"
            )
        yield db


def _active(db):
    return db.execute("SELECT step, artifact_id FROM history ORDER BY step DESC LIMIT 1").fetchone()


def _load(db, artifact_id):
    row = db.execute("SELECT payload FROM artifacts WHERE id = ?", (artifact_id,)).fetchone()
    if row is not None:
        for name in FIXTURE_WEIGHTS:
            payload = _fixture_payload(name)
            if digest(payload) == artifact_id and _encode(payload) == row[0]:
                return payload
    raise ValueError("invalid fixture artifact integrity or compatibility")


def _check_expected(current, expected):
    if (current[1] if current else None) != expected:
        raise ValueError("active artifact changed")


def activate(path, name, *, expected):
    """Select a built-in fixture by name using an expected active digest."""
    payload = _fixture_payload(name)
    artifact_id = digest(payload)
    with _store(path, write=True) as db:
        current = _active(db)
        _check_expected(current, expected)
        if current is not None:
            _load(db, current[1])
        db.execute("INSERT OR IGNORE INTO artifacts VALUES (?, ?)", (artifact_id, _encode(payload)))
        _load(db, artifact_id)
        if artifact_id != expected:
            db.execute("INSERT INTO history (artifact_id) VALUES (?)", (artifact_id,))
    return artifact_id


def rollback(path, *, expected):
    """Restore the preceding verified fixture, or clear the first activation."""
    with _store(path, write=True) as db:
        current = _active(db)
        _check_expected(current, expected)
        if current is None:
            raise ValueError("no active fixture artifact")
        db.execute("DELETE FROM history WHERE step = ?", (current[0],))
        previous = _active(db)
        if previous is not None:
            _load(db, previous[1])
    return previous[1] if previous else None


def _active_weights(path):
    with _store(path) as db:
        current = _active(db)
        if current is None:
            raise ValueError("no active fixture artifact")
        return _load(db, current[1])["weights"]


def _rank(candidates, weights):
    scores = [
        (item["id"], math.fsum(weights.get(name, 0) * value for name, value in item["features"].items()))
        for item in candidates
    ]
    return sorted(scores, key=lambda item: (-item[1], item[0]))


def infer(path, candidates):
    """Score unlabeled synthetic candidates with the verified active fixture."""
    _candidates(candidates, labeled=False)
    return _rank(candidates, _active_weights(path))


def _unique_keys(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate JSON key")
        result[key] = value
    return result


def _read_json(path):
    return json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=_unique_keys)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    validate = commands.add_parser("validate")
    validate.add_argument("bundle", type=Path)
    validate.add_argument("--receipt", type=Path)
    validate.add_argument("--emit-pairs", action="store_true", help="Include train-only sparse differences")
    select = commands.add_parser("activate")
    select.add_argument("store", type=Path)
    select.add_argument("fixture", choices=FIXTURE_WEIGHTS)
    select.add_argument("--expect", required=True, help="Active digest, or 'none'")
    undo = commands.add_parser("rollback")
    undo.add_argument("store", type=Path)
    undo.add_argument("--expect", required=True)
    score = commands.add_parser("infer")
    score.add_argument("store", type=Path)
    score.add_argument("bundle", type=Path)
    args = parser.parse_args(argv)
    try:
        if args.command == "validate":
            receipt = _read_json(args.receipt) if args.receipt else None
            result = prepare(_read_json(args.bundle), receipt)
            if args.emit_pairs:
                result["pairs"] = list(training_pairs(result))
            del result["examples"]
        elif args.command == "activate":
            result = {"active": activate(args.store, args.fixture, expected=None if args.expect == "none" else args.expect)}
        elif args.command == "rollback":
            result = {"active": rollback(args.store, expected=args.expect)}
        else:
            bundle = _read_json(args.bundle)
            if not isinstance(bundle, dict) or bundle.get("source") != FIXTURE_SOURCE:
                raise ValueError("inference requires a synthetic fixture bundle")
            plan = prepare(bundle)
            weights = _active_weights(args.store)
            result = {
                "kind": "hand_authored_fixture", "authority": "NONE",
                "rankings": {row["id"]: _rank(row["candidates"], weights) for row in plan["examples"]},
            }
    except (ValueError, OSError, sqlite3.Error) as exc:
        parser.exit(2, f"{exc}\n")
    print(_encode(result))


if __name__ == "__main__":
    main()
