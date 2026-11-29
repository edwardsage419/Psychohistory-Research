import json
import subprocess
import sys

import pytest

from psychohistory import sparse_ranker as ranker, sparse_ranker_fit as training
from test_v12_sparse_ranker import bundle


def inputs():
    data = bundle()
    data["source"] = dict(ranker.MASSIVE_SOURCE)
    license_receipt = {
        "source": data["source"], "archive_sha256": "a" * 64,
        "license_sha256": "b" * 64, "examples_sha256": ranker.digest(data["examples"]),
        "scope": "offline_ranker_training", "reviewer": "test-reviewer",
        "attribution": "Synthetic test data for receipt validation",
    }
    authorization = {
        "schema": 1, "purpose": training.PURPOSE,
        "bundle_sha256": ranker.digest(data),
        "license_receipt_sha256": ranker.digest(license_receipt),
        "owner": "synthetic test receipt",
        "configuration": {"iterations": 12, "l2": 0.1},
    }
    return data, license_receipt, authorization


def test_exact_dataset_gate_without_fitting():
    data, license_receipt, authorization = inputs()
    plan = training.authorize(data, license_receipt, authorization, explicit=True)
    assert plan["counts"] == {"train": 1, "dev": 1}
    assert plan["fitting_performed"] is False
    with pytest.raises(ValueError, match="explicit"):
        training.authorize(data, license_receipt, authorization, explicit=False)
    with pytest.raises(ValueError, match="authorization"):
        training.authorize(data, dict(license_receipt, reviewer="other"), authorization, explicit=True)
    data["examples"].reverse()
    license_receipt["examples_sha256"] = ranker.digest(data["examples"])
    with pytest.raises(ValueError, match="authorization"):
        training.authorize(data, license_receipt, authorization, explicit=True)
    with pytest.raises(ValueError, match="public"):
        training.authorize(bundle(), None, authorization, explicit=True)


@pytest.mark.parametrize("explicit", [False, True])
def test_cli_rejects_missing_explicit_flag_or_invalid_receipt(tmp_path, explicit):
    data, license_receipt, authorization = inputs()
    if explicit:
        authorization["bundle_sha256"] = "0" * 64
    paths = [tmp_path / name for name in ("bundle", "license", "authorization", "model")]
    for path, content in zip(paths, (data, license_receipt, authorization)):
        path.write_text(json.dumps(content))
    args = [
        sys.executable, "-m", "psychohistory.sparse_ranker_fit", "fit-eval",
        "--bundle", str(paths[0]), "--license-receipt", str(paths[1]),
        "--authorization", str(paths[2]), "--output", str(paths[3]),
    ]
    if explicit:
        args.append("--authorize-fit")
    result = subprocess.run(args, capture_output=True, text=True)
    assert result.returncode == 2
    assert ("authorization" if explicit else "explicit") in result.stderr
    assert not paths[3].exists()


def test_dev_evaluation_with_hand_authored_weights():
    plan = ranker.prepare(bundle())
    report = training.dev_metrics(plan, {"distance": -1, "cue": 3})
    assert report == {
        "queries": 1, "top1": 1.0, "mrr": 1.0,
        "distance_baseline": {"top1": 0.0, "mrr": 0.5},
    }


def test_check_and_evaluate_commands_never_call_optimizer(tmp_path, monkeypatch, capsys):
    def forbidden(*args):
        pytest.fail("optimizer must stay uncalled")

    monkeypatch.setattr(training, "_optimize", forbidden)
    data, license_receipt, authorization = inputs()
    source, license_path, auth_path, model_path = [
        tmp_path / name for name in ("bundle.json", "license.json", "authorization.json", "model.json")
    ]
    for path, content in zip((source, license_path, auth_path), (data, license_receipt, authorization)):
        path.write_text(json.dumps(content))
    common = ["--bundle", str(source), "--license-receipt", str(license_path)]
    training.main(["check", *common, "--authorization", str(auth_path), "--authorize-fit"])
    assert json.loads(capsys.readouterr().out)["fitting_performed"] is False

    # Exercise the model transport with hand-authored test weights only.
    model = {
        "schema": 1, "kind": training.MODEL_KIND, "feature_space": ranker.SPACE,
        "authorization": authorization, "weights": {"distance": -1, "cue": 3},
    }
    training._save_model(model_path, model)
    with pytest.raises(FileExistsError):
        training._save_model(model_path, model)
    training.main(["evaluate", *common, "--model", str(model_path)])
    report = json.loads(capsys.readouterr().out)
    assert report["fitting_performed"] is False
    assert report["dev"]["top1"] == 1.0

    envelope = json.loads(model_path.read_text())
    envelope["model"]["weights"]["cue"] = 4
    model_path.write_text(json.dumps(envelope))
    with pytest.raises(SystemExit) as stop:
        training.main(["evaluate", *common, "--model", str(model_path)])
    assert stop.value.code == 2
    assert "integrity" in capsys.readouterr().err
