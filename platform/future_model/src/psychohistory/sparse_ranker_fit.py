"""Explicitly authorized offline fitting and development evaluation."""

import argparse
import math
import os
from pathlib import Path
import re
from tempfile import NamedTemporaryFile

from . import sparse_ranker as ranker


PURPOSE = "offline_sparse_ranker_fit_eval"
MODEL_KIND = "offline_fitted_sparse_ranker"
BASELINE = {"distance": -1}


def _sha256(value):
    return isinstance(value, str) and re.fullmatch(r"[a-f0-9]{64}", value) is not None


def _check_manifest(manifest):
    ranker._object(
        manifest, "schema purpose owner bundle_sha256 license_receipt_sha256 configuration",
        "authorization receipt",
    )
    if (
        type(manifest["schema"]) is not int or manifest["schema"] != 1
        or manifest["purpose"] != PURPOSE
        or not _sha256(manifest["bundle_sha256"])
    ):
        raise ValueError("invalid authorization receipt")
    ranker._text(manifest["owner"], "authorization receipt owner")
    config = manifest["configuration"]
    ranker._object(config, "iterations l2", "optimizer configuration")
    iterations, l2 = config["iterations"], config["l2"]
    if (
        type(iterations) is not int or not 1 <= iterations <= 10_000
        or type(l2) not in (int, float) or not 1e-12 <= l2 <= 1e12
    ):
        raise ValueError("invalid optimizer configuration")
    if not _sha256(manifest["license_receipt_sha256"]):
        raise ValueError("authorization requires a pinned license receipt")


def authorize(bundle, license_receipt, manifest, *, explicit):
    """Validate authorization and data without running an optimizer."""
    if explicit is not True:
        raise ValueError("explicit --authorize-fit is required")
    _check_manifest(manifest)
    if not isinstance(bundle, dict) or bundle.get("source") != ranker.MASSIVE_SOURCE:
        raise ValueError("fitting requires a reviewed public source")
    if (
        ranker.digest(bundle) != manifest["bundle_sha256"]
        or ranker.digest(license_receipt) != manifest["license_receipt_sha256"]
    ):
        raise ValueError("authorization does not cover this exact bundle and license receipt")
    return ranker.prepare(bundle, license_receipt)


def _optimize(plan, configuration):
    # Mean pairwise logistic loss with L2 regularization. A conservative
    # smoothness bound gives a fixed step size with no dev-set tuning.
    pairs = [features for _, features in ranker.training_pairs(plan)]
    vocabulary = sorted({name for pair in pairs for name in pair})
    weights = dict.fromkeys(vocabulary, 0.0)
    l2 = configuration["l2"]
    smoothness = l2 + max(math.fsum(value * value for value in pair.values()) for pair in pairs) / 4
    for _ in range(configuration["iterations"]):
        gradient = {name: l2 * weight for name, weight in weights.items()}
        for pair in pairs:
            margin = math.fsum(weights[name] * value for name, value in pair.items())
            exponential = math.exp(-abs(margin))
            probability = exponential / (1 + exponential) if margin >= 0 else 1 / (1 + exponential)
            for name, value in pair.items():
                gradient[name] -= probability * value / len(pairs)
        weights = {name: weight - gradient[name] / smoothness for name, weight in weights.items()}
    ranker._candidates([{"id": "weights", "features": weights}], labeled=False)
    return weights


def dev_metrics(plan, weights):
    """Measure top-1 and reciprocal rank on dev against a distance baseline."""
    queries = [example for example in plan["examples"] if example["split"] == "dev"]

    def summarize(model_weights):
        ranks = []
        for query in queries:
            candidates = query["candidates"]
            relevant = {candidate["id"] for candidate in candidates if candidate["relevant"]}
            ranking = ranker._rank(candidates, model_weights)
            ranks.append(next(i for i, (name, _) in enumerate(ranking, 1) if name in relevant))
        return {
            "top1": sum(position == 1 for position in ranks) / len(ranks),
            "mrr": math.fsum(1 / position for position in ranks) / len(ranks),
        }

    return {"queries": len(queries), **summarize(weights), "distance_baseline": summarize(BASELINE)}


def _save_model(path, model):
    envelope = {"model": model, "sha256": ranker.digest(model)}
    with NamedTemporaryFile(dir=path.parent) as temporary:
        temporary.write((ranker._encode(envelope) + "\n").encode("utf-8"))
        temporary.flush()
        os.fsync(temporary.fileno())
        os.link(temporary.name, path)
    return envelope["sha256"]


def _load_model(path, bundle, receipt):
    envelope = ranker._read_json(path)
    ranker._object(envelope, "model sha256", "model envelope")
    model = envelope["model"]
    ranker._object(
        model, "schema kind feature_space authorization weights", "offline model",
    )
    if (
        type(model["schema"]) is not int or model["schema"] != 1
        or model["kind"] != MODEL_KIND or model["feature_space"] != ranker.SPACE
        or envelope["sha256"] != ranker.digest(model)
    ):
        raise ValueError("invalid offline model integrity or compatibility")
    plan = authorize(bundle, receipt, model["authorization"], explicit=True)
    ranker._candidates([{"id": "weights", "features": model["weights"]}], labeled=False)
    return plan, model


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    for command in ("check", "fit-eval", "evaluate"):
        option = commands.add_parser(command)
        option.add_argument("--bundle", type=Path, required=True)
        option.add_argument("--license-receipt", type=Path)
        if command == "evaluate":
            option.add_argument("--model", type=Path, required=True)
        else:
            option.add_argument("--authorization", type=Path, required=True)
            option.add_argument("--authorize-fit", action="store_true")
        if command == "fit-eval":
            option.add_argument("--output", type=Path)
    args = parser.parse_args(argv)
    try:
        if args.command != "evaluate":
            try:
                manifest = ranker._read_json(args.authorization)
            except (OSError, ValueError) as exc:
                raise ValueError(f"cannot read authorization receipt: {exc}") from exc
            _check_manifest(manifest)
            if not args.authorize_fit:
                raise ValueError("explicit --authorize-fit is required")
        if args.license_receipt is None:
            raise ValueError("--license-receipt is required")
        bundle = ranker._read_json(args.bundle)
        receipt = ranker._read_json(args.license_receipt)
        if args.command == "evaluate":
            plan, model = _load_model(args.model, bundle, receipt)
            result = {"fitting_performed": False, "dev": dev_metrics(plan, model["weights"])}
        else:
            plan = authorize(bundle, receipt, manifest, explicit=args.authorize_fit)
            result = {"counts": plan["counts"], "fitting_performed": False}
            if args.command == "fit-eval":
                if args.output is not None and os.path.lexists(args.output):
                    raise ValueError("model output already exists")
                weights = _optimize(plan, manifest["configuration"])
                result.update(fitting_performed=True, dev=dev_metrics(plan, weights))
                if args.output is not None:
                    model = {
                        "schema": 1, "kind": MODEL_KIND, "feature_space": ranker.SPACE,
                        "authorization": manifest, "weights": weights,
                    }
                    result["model_sha256"] = _save_model(args.output, model)
    except (OSError, ValueError, OverflowError) as exc:
        parser.exit(2, f"{exc}\n")
    print(ranker._encode(result))


if __name__ == "__main__":
    main()
