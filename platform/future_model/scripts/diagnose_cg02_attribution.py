"""Measure speaker and host qualification on author-written expression families."""

import argparse
import asyncio
from collections import Counter
from functools import cache
from hashlib import sha256
import json
from pathlib import Path
import resource
import sys
from tempfile import TemporaryDirectory
from time import perf_counter, process_time

from psychohistory.decision_conversation_api import create_conversation_root


FIXTURE = Path(__file__).resolve().parents[1] / "data" / "cg02_attribution_diagnostic.tsv"


def diagnose(path, digest, fixture):
    cases = [line.split("\t", 4) for line in fixture.read_text().splitlines() if not line.startswith("#")]
    counters = {}
    details = []
    started = perf_counter()
    with TemporaryDirectory(prefix="ph-cg02-attribution-") as directory:
        hub = create_conversation_root(Path(directory), candidate_model=path, candidate_sha256=digest)
        for family, expected, speaker, quantity, text in cases:
            assert text.count(quantity) == 1
            view = hub.start(text, release=True)
            [turn] = view["semantic"]["turns"]
            [model] = [alternative for alternative in turn["alternative_parses"]
                       if alternative["key"].startswith("sequence_fusion_zh@")]
            assert model["status"] == "NEEDS_CONFIRMATION" and model["authority"] == "NONE"
            readings = [(item["reading"], next((scope["source"] for scope in item["scopes"]
                                                if scope["kind"] == "speaker"), None), item["kind"])
                        for item in model["candidates"] if item["parts"]["quantity"]["source"] == quantity]
            actual = sorted({relation["actor"]["source"] for relation in turn["relations"]
                             if relation["kind"] == "attribution" and quantity in relation["target"]["source"]})
            for relation in turn["relations"]:
                if relation["kind"] == "attribution":
                    for edge in (relation["actor"], relation["target"]):
                        start, end = (edge["span"][key] for key in ("start", "end"))
                        assert text[start:end] == edge["source"]
            wanted = None if speaker == "-" else speaker
            model_match = len(readings) == 1 and readings[0][:2] == (expected, wanted)
            host_match = actual == ([] if wanted is None else [wanted])
            own_hard = any(item["hard"] and quantity in item["source"] for item in turn["obligations"])
            eligible_own_claim = any(quantity in claim["source"] and claim["kind"] in {"constraint", "revision", "strict_constraint"}
                                     for claim in view["claims"])
            counters.setdefault(family, Counter()).update({
                "examples": 1, "model": model_match, "host": host_match,
                "reported_as_hard": wanted is not None and own_hard,
                "reported_as_eligible_claim": wanted is not None and eligible_own_claim,
            })
            details.append({"family": family, "expectation": [expected, wanted], "quantity": quantity, "text": text,
                            "model": readings, "host": actual, "host_hard": own_hard,
                            "eligible_own_claim": eligible_own_claim})
            hub.end(view["session_id"], view["revision"], session_instance=view["session_instance"])
    return {"fixture_sha256": sha256(fixture.read_bytes()).hexdigest(), "model_sha256": digest,
            "seconds": round(perf_counter() - started, 4), "counts": counters, "details": details}


def fixed_scores(path, digest):
    from diagnose_cg02_relation_fusion import DIAGNOSTIC, labels
    from diagnose_cr04_fusion import new, old
    from psychohistory.decision_parser_registry import RawTurn, _ground
    from psychohistory.decision_sequence_language import _quantity_span
    from psychohistory.decision_structured_language import load_candidate
    from train_v15_sequence import annotated, composed_metrics, corpus, evaluate, structure_metrics

    model = load_candidate(path, digest)

    @cache
    def predict(text):
        proposals = model.parse(RawTurn(text, "cg02-attribution-score", 1, 1, 0))
        _ground(text, proposals)
        return proposals

    return {
        "synthetic": evaluate(lambda text, _: labels(predict(text)), corpus()["dev"]),
        "complex": structure_metrics(lambda text: {_quantity_span(item):
            ([item["kind"]], item["reading"], item["parts"]) for item in predict(text)}, old),
        "composed": composed_metrics(new, predict),
        "author_relation_families": composed_metrics(annotated(DIAGNOSTIC), predict),
    }


async def native_replay(path, digest):
    from evaluate_v07_public import bind
    from verify_v14_runtime import authenticated_api, offline_cli

    receipts = {}
    for transport in (authenticated_api, offline_cli):
        async with transport(path, digest) as client:
            start = await client.request("start", {"question": (
                "我想在「方案甲」和「方案乙」之间选一个。方案甲费用为二百五十元。方案乙费用为三百五十元。"
            )})
            text = "馆员提到，等待至多两分钟，而且费用不到一百元，但我的实际预算不能超过三百元。"
            draft = await client.request("turn", {**bind(start), "text": text})
            [budget] = [item for item in draft["claims"] if item["field"] == "cost_max"]
            assert budget["value"] == "300" and budget["status"] == "PROVISIONAL" and draft["analysis"] is None
            turn = draft["semantic"]["turns"][-1]
            [candidate] = [item for item in turn["alternative_parses"] if item["key"] == "sequence_fusion_zh@0.15.4"]
            reports = [item for item in candidate["candidates"] if item["reading"] == "reported"]
            assert candidate["authority"] == "NONE" and len(reports) == 2
            for item in reports:
                speaker = item["parts"]["speaker"]
                assert speaker["source"] == text[speaker["span"]["start"]:speaker["span"]["end"]] == "馆员"
                assert item["kind"] == "none"
            verified = await client.request("confirm", {**bind(draft), "accept_context": True,
                "option_ids": [item["id"] for item in draft["options"]], "claim_ids": [item["id"] for item in draft["claims"]]})
            initial = [item["status"] for item in verified["analysis"]["feasibility"]]
            assert initial == ["ACCEPT", "REJECT"]
            report = await client.request("turn", {**bind(verified), "text": "此前接待员指出，预算上限改为一百元。"})
            assert report["claims"] == verified["claims"] and report["analysis"] is None
            assert not report["semantic"]["blocking_obligations"]
            [edit] = report["semantic"]["turns"][-1]["edits"]
            assert edit["status"] == "UNRESOLVED_TARGET" and edit["authority"] == "NONE"
            rechecked = await client.request("confirm", {**bind(report), "accept_context": True})
            assert [item["status"] for item in rechecked["analysis"]["feasibility"]] == initial
            update = await client.request("turn", {**bind(rechecked), "text": "预算上限改为360元。"})
            [replacement] = [item for item in update["claims"] if item["kind"] == "revision" and item["status"] == "PROVISIONAL"]
            assert replacement["prior_ids"] == [budget["id"]]
            checked = await client.request("confirm", {**bind(update), "accept_context": True,
                "corrections": [{"claim_id": replacement["id"], "supersedes": budget["id"]}]})
            final = [item["status"] for item in checked["analysis"]["feasibility"]]
            assert final == ["ACCEPT", "ACCEPT"]
            await client.request("end", bind(checked))
            receipts[transport.__name__] = {"original": initial, "corrected": final, "report_anchors": reports,
                                            "report_edit": edit, "threshold_before": "300", "threshold_after": "360"}
    assert receipts["authenticated_api"] == receipts["offline_cli"]
    encoded = json.dumps(receipts, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return {"sha256": sha256(encoded.encode()).hexdigest(), **receipts}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("model", type=Path)
    parser.add_argument("sha256")
    parser.add_argument("--fixture", type=Path, default=FIXTURE)
    parser.add_argument("--fixed", action="store_true")
    parser.add_argument("--native", action="store_true")
    args = parser.parse_args()
    started, cpu = perf_counter(), process_time()
    model_path = args.model.resolve()
    result = diagnose(model_path, args.sha256, args.fixture)
    if args.fixed:
        result["fixed_scores"] = fixed_scores(model_path, args.sha256)
    if args.native:
        result["native"] = asyncio.run(native_replay(model_path, args.sha256))
    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    result["resources"] = {"peak_rss_kib": peak // 1024 if sys.platform == "darwin" else peak,
                           "cpu_seconds": round(process_time() - cpu, 4), "wall_seconds": round(perf_counter() - started, 4)}
    print(json.dumps(result, indent=2, ensure_ascii=False, sort_keys=True))
