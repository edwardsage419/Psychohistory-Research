import copy
import json
import sqlite3
import subprocess
import sys

import pytest

from psychohistory import sparse_ranker as ranker


def bundle():
    return {
        "schema": 1,
        "source": {"kind": "synthetic_fixture", "id": "v12-ranker-fixture"},
        "examples": [
            {
                "id": f"query-{split}", "split": split, "family": f"family-{split}",
                "source_group": f"source-{split}", "text": f"fixture text {split}",
                "candidates": [
                    {"id": "near", "features": {"distance": 1}, "relevant": False},
                    {"id": "cue", "features": {"distance": 2, "cue": 1}, "relevant": True},
                ],
            }
            for split in ("train", "dev")
        ],
    }


def test_prepare_preserves_groups_and_produces_train_only_pair_differences():
    plan = ranker.prepare(bundle())
    assert plan["counts"] == {"train": 1, "dev": 1}
    assert list(ranker.training_pairs(plan)) == [
        ("query-train", {"cue": 1, "distance": 1})
    ]
    assert plan["fitting_performed"] is False


@pytest.mark.parametrize("field,value", [
    ("split", "independent_holdout"),
    ("family", "family-train"),
    ("source_group", "source-train"),
    ("text", "  ＦＩＸＴＵＲＥ   text TRAIN  "),
    ("id", "query-train"),
])
def test_split_leakage_fails_closed(field, value):
    data = bundle()
    data["examples"][1][field] = value
    with pytest.raises(ValueError):
        ranker.prepare(data)


def test_missing_negative_and_nonfinite_features_fail():
    for mutation in ({"relevant": True}, {"features": {"cue": float("nan")}}):
        data = bundle()
        data["examples"][0]["candidates"][0].update(mutation)
        with pytest.raises(ValueError):
            ranker.prepare(data)


def test_public_license_receipt_is_bound_to_rows():
    data = bundle()
    data["source"] = {
        "kind": "public", "id": "MASSIVE", "release": "1.1",
        "url": ranker.MASSIVE_ARCHIVE, "license": "CC-BY-4.0",
    }
    with pytest.raises(ValueError):
        ranker.prepare(data)
    receipt = {
        "source": data["source"], "archive_sha256": "a" * 64,
        "license_sha256": "b" * 64, "examples_sha256": ranker.digest(data["examples"]),
        "scope": "offline_ranker_training", "reviewer": "fixture-reviewer",
        "attribution": "FitzGerald et al., Amazon MASSIVE 1.1",
    }
    assert ranker.prepare(data, receipt)["source"] == data["source"]
    changed = copy.deepcopy(data)
    changed["examples"][0]["text"] += " modified"
    with pytest.raises(ValueError, match="receipt"):
        ranker.prepare(changed, receipt)


def test_fixture_artifact_rollback_and_tamper_rejection(tmp_path):
    path = tmp_path / "ranker.sqlite"
    candidates = [
        {"id": row["id"], "features": row["features"]}
        for row in bundle()["examples"][0]["candidates"]
    ]
    first = ranker.activate(path, "distance", expected=None)
    second = ranker.activate(path, "cue", expected=first)
    assert ranker.infer(path, candidates)[0] == ("cue", 1.0)
    with pytest.raises(ValueError, match="active"):
        ranker.rollback(path, expected=first)
    assert ranker.rollback(path, expected=second) == first
    assert ranker.infer(path, candidates)[0] == ("near", -1.0)
    assert ranker.rollback(path, expected=first) is None
    with pytest.raises(ValueError, match="active"):
        ranker.infer(path, candidates)
    ranker.activate(path, "distance", expected=None)
    with sqlite3.connect(path) as db:
        db.execute("UPDATE artifacts SET payload = '{}'")
    with pytest.raises(ValueError, match="artifact"):
        ranker.infer(path, candidates)


def test_cli_preflight(tmp_path):
    source = tmp_path / "bundle.json"
    source.write_text(json.dumps(bundle()))
    result = subprocess.run(
        [sys.executable, "-m", "psychohistory.sparse_ranker", "validate", str(source), "--emit-pairs"],
        check=True, capture_output=True, text=True,
    )
    report = json.loads(result.stdout)
    assert report["counts"] == {"train": 1, "dev": 1}
    assert report["pairs"] == [["query-train", {"cue": 1, "distance": 1}]]


def test_rollback_recovers_corrupt_current_and_rejects_corrupt_predecessor(tmp_path):
    path = tmp_path / "ranker.sqlite"
    first = ranker.activate(path, "distance", expected=None)
    second = ranker.activate(path, "cue", expected=first)
    with sqlite3.connect(path) as db:
        original = db.execute("SELECT payload FROM artifacts WHERE id = ?", (first,)).fetchone()[0]
        db.execute("UPDATE artifacts SET payload = '{}' WHERE id = ?", (first,))
    with pytest.raises(ValueError, match="integrity"):
        ranker.rollback(path, expected=second)
    with sqlite3.connect(path) as db:
        db.execute("UPDATE artifacts SET payload = ? WHERE id = ?", (original, first))
        db.execute("UPDATE artifacts SET payload = '{}' WHERE id = ?", (second,))
    assert ranker.rollback(path, expected=second) == first
