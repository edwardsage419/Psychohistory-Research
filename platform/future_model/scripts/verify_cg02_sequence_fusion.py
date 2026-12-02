"""Verify opt-in fusion and evidence isolation through the two native transports."""

import argparse
import asyncio
import json
from pathlib import Path

from evaluate_v07_public import bind
from verify_v14_runtime import authenticated_api, offline_cli


CASES = (
    ("102分钟是实测的苗圃灌溉延时", ("102分钟", "measurement", "direct")),
    ("室内乐团可以接受的联排时长至多有137小时", ("137小时", "upper_inclusive", "direct")),
    ("重新测完后，后者的夹具厚度改为六毫米。", ("六毫米", "revision", "conditional")),
    ("九十秒是冰芯分装的实测用时吗？", ("九十秒", "none", "question")),
)
SCOPE_CASE = ("合作社说，明年夏天东坡地的地租可能高于九百元。", ("九百元", "none", "estimated"))
ROLE_CASE = ("微光展的实地布置恰好一小时三十分钟，但琉璃展的撤场准备不能少过两小时。",
             ("一小时三十分钟", "measurement", "direct"))


async def replay(transport, model, digest, *, version):
    results = []
    async with transport(model, digest) as client:
        key = f"sequence_fusion_zh@{version}"
        cases = CASES if version == "0.15.1" else (*CASES, SCOPE_CASE)
        if version == "0.15.3":
            cases = (*cases, ROLE_CASE)
        for text, expected in cases:
            view = await client.request("start", {"question": text})
            [parse] = [item for item in view["semantic"]["turns"][0]["alternative_parses"] if item["key"] == key]
            if text == ROLE_CASE[0]:
                [proposal] = [item for item in parse["candidates"] if item["parts"]["quantity"]["source"] == expected[0]]
                assert [proposal["parts"][role]["source"] for role in ("subject", "metric", "operator")] == [
                    "微光展", "实地布置", "恰好",
                ]
            else:
                [proposal] = parse["candidates"]
            quantity = proposal["parts"]["quantity"]
            span = quantity["span"]
            assert text[span["start"]:span["end"]] == quantity["source"]
            assert (quantity["source"], proposal["kind"], proposal["reading"]) == expected
            assert parse["authority"] == "NONE" and view["analysis"] is None
            assert not any(item["status"] == "USER_CONFIRMED" for item in view["claims"])
            if text == SCOPE_CASE[0]:
                assert [(node["kind"], node["source"]) for node in proposal["scopes"]] == [
                    ("speaker", "合作社"), ("time", "明年夏天"), ("uncertainty", "可能"),
                ]
                assert proposal["parts"]["metric"]["source"] == "地租"
            results.append({"text": text, "candidate": proposal})
            await client.request("end", bind(view))
    return results


def scorer_parity(path, digest):
    from diagnose_cg02_relation_fusion import ARMS, DIAGNOSTIC, annotated, corpus, new, old
    from psychohistory.decision_parser_registry import RawTurn, _ground
    from psychohistory.decision_structured_language import load_candidate

    model = load_candidate(path, digest)
    if model.role_weights is not None:
        from compare_cg02_role_boundaries import rank_readings

        def predict(text):
            return rank_readings(text, model.role_weights)
    elif model.aligned_scopes:
        from diagnose_cg02_scope_alignment import proposals

        def predict(text):
            return proposals(text, time=True, uncertainty=True)
    else:
        predict = ARMS["open_unit_measurement"]
    texts = [row["text"] for row in corpus()["dev"]] + [row["text"] for row in old]
    texts.extend(row[2] for row in new + annotated(DIAGNOSTIC))
    for text in texts:
        actual = _ground(text, model.parse(RawTurn(text, "cg02-scorer-parity", 1, 1, 0)))
        expected = _ground(text, predict(text))
        assert actual == expected, text
    return len(texts)


async def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("model", type=Path)
    parser.add_argument("sha256")
    parser.add_argument("--score-parity", action="store_true")
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--aligned-scopes", action="store_const", const="0.15.2", dest="version")
    modes.add_argument("--ranked-roles", action="store_const", const="0.15.3", dest="version")
    parser.set_defaults(version="0.15.1")
    args = parser.parse_args()
    result = {entry.__name__: await replay(entry, args.model.resolve(), args.sha256, version=args.version)
              for entry in (authenticated_api, offline_cli)}
    assert result["authenticated_api"] == result["offline_cli"]
    if args.score_parity:
        result["matching_source_grounded_turns"] = scorer_parity(args.model.resolve(), args.sha256)
    print(json.dumps(result, ensure_ascii=False, sort_keys=True, indent=2))


if __name__ == "__main__":
    asyncio.run(main())
