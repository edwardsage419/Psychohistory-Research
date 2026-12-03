"""Measure which source roles are available before choosing a joint reading."""

import argparse
import asyncio
from collections import Counter, defaultdict
from hashlib import sha256
import json
from pathlib import Path
from time import perf_counter

from psychohistory.decision_parser_registry import RawTurn, _ground
from psychohistory.decision_sequence_language import MAX_TAG_PATHS, _quantity_span, tagged_spans
from psychohistory.decision_structured_language import hypotheses, load_candidate
from train_v14_language import read_split, span
from train_v15_sequence import PATHS, annotated
from evaluate_v07_public import bind
from verify_cg02_native_duration import confirm_all
from verify_v14_runtime import authenticated_api, offline_cli


DATA = Path(__file__).resolve().parents[1] / "data"
FIXED_COMPLEX = DATA / "v14_structured_dev.tsv"
FAMILIES = DATA / "cg02_open_role_families.tsv"


def candidate_paths(model, text):
    baseline = model.parse(RawTurn(text, "open-role-diagnosis", 1, 0, 1))
    _ground(text, baseline)
    projected = {_quantity_span(item): item for item in baseline}
    if not projected:
        return projected, {}, []
    structural = {span(item.parts["quantity"]): item.parts for item in hypotheses(
        text, qualify_unit_tails=True, extended_dimensions=True, complete_quantity_frames=True,
    )}
    paths = [set(tagged_spans(path)) for _, path in model.sequence.tag_variants(text, projected)]
    return projected, structural, paths


def diagnose(model, rows):
    totals, families = Counter(), defaultdict(Counter)
    for row in rows:
        observed, structured, paths = candidate_paths(model, row["text"])
        for expected in row["gold"]:
            quantity = expected["parts"]["quantity"]
            frame = observed.get(quantity, {})
            label_exact = (frame.get("kind"), frame.get("reading")) == (expected["label"], expected["scope"])
            counters = Counter(frames=1, exact_quantity=bool(frame), correct_relation_scope=label_exact)
            gaps = []
            for role, anchor in expected["parts"].items():
                if role == "quantity" or (part := frame.get("parts", {}).get(role)) and span(part) == anchor:
                    continue
                gaps.append(role)
                structural_role = structured.get(quantity, {}).get(role)
                present = structural_role is not None and span(structural_role) == anchor
                ranked = next((index for index, path in enumerate(paths, 1) if (role, *anchor) in path), None)
                local = frame and frame["start"] <= anchor[0] < anchor[1] <= frame["end"]
                counters.update(missing_roles=1, structural_support=bool(present),
                                first_path_support=ranked == 1, top_four_support=ranked is not None and ranked <= 4,
                                top_eight_support=ranked is not None, local_joint_pool=bool(local and (present or ranked)))
            counters["exact_frame"] = label_exact and not gaps
            totals.update(counters)
            families[row["scenario"]].update(counters)
    return {"totals": totals, "families": families}


def evaluate(model):
    fixed, families = read_split(FIXED_COMPLEX), read_split(FAMILIES)
    training = [item for path in PATHS for item in annotated(path)]
    authored = {row["text"] for row in families}
    assert len(authored) == len(families)
    assert authored.isdisjoint(row[2] for row in training)
    assert authored.isdisjoint(row["text"] for row in fixed)
    assert {row["scenario"] for row in families}.isdisjoint(row[0] for row in training)
    return {"width": MAX_TAG_PATHS, "fixed": diagnose(model, fixed), "author": diagnose(model, families),
            "author_fixture_sha256": sha256(FAMILIES.read_bytes()).hexdigest()}


async def replay(client):
    cases = []
    for text, expected in (
        ("清砂书社的志愿轮值间隔至少三天。", ("lower_inclusive", "direct")),
        ("清砂书社的志愿轮值间隔至少三天吗？", ("none", "question")),
    ):
        view = await client.request("start", {"question": text})
        [turn] = view["semantic"]["turns"]
        [reading] = [item for item in turn["alternative_parses"] if item["key"] == "sequence_fusion_zh@0.15.12"]
        [candidate] = reading["candidates"]
        assert (candidate["kind"], candidate["reading"]) == expected
        assert reading["authority"] == "NONE" and view["analysis"] is None and not view["state"]["confirmed"]
        for part in (*candidate["parts"].values(), *candidate["scopes"]):
            start, end = (part["span"][key] for key in ("start", "end"))
            assert text[start:end] == part["source"]
        if expected[1] == "direct":
            assert candidate["parts"]["subject"]["source"] == "清砂书社"
        cases.append(candidate)
        await client.request("end", bind(view))

    question = ("我想在「方案甲」和「方案乙」之间选一个。"
                "方案甲费用200元。方案乙费用300元。预算不能超过250元。")
    view = await confirm_all(client, await client.request("start", {"question": question}))
    assert [(row["id"], row["threshold"]) for row in view["state"]["constraints"]] == [("talk-cost_max", "250")]
    statuses = [row["status"] for row in view["analysis"]["feasibility"]]
    assert statuses == ["ACCEPT", "REJECT"]
    await client.request("end", bind(view))
    return {"cases": cases, "confirmed_budget_statuses": statuses}


async def native(path, digest):
    result = {}
    for transport in (authenticated_api, offline_cli):
        async with transport(path, digest) as client:
            result[transport.__name__] = await replay(client)
    assert result["authenticated_api"] == result["offline_cli"]
    encoded = json.dumps(result, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()
    return {**result, "sha256": sha256(encoded).hexdigest()}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("model", type=Path)
    parser.add_argument("sha256")
    parser.add_argument("--fixed", action="store_true")
    parser.add_argument("--native", action="store_true")
    args = parser.parse_args()
    path = args.model.resolve()
    model = load_candidate(path, args.sha256)
    start = perf_counter()
    receipt = evaluate(model)
    if args.fixed:
        from diagnose_cg02_attribution import fixed_scores

        receipt["regression"] = fixed_scores(path, args.sha256)
    if args.native:
        receipt["native"] = asyncio.run(native(path, args.sha256))
    print(json.dumps({**receipt, "elapsed_seconds": round(perf_counter() - start, 4)}, ensure_ascii=False, indent=2))
