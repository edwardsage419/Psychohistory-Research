"""Evaluate frozen adjacency and a clause-chain candidate on new author families."""
import json
import re
from pathlib import Path
from tempfile import TemporaryDirectory

from diagnose_cr02_graph_edges import adjacent_chain, clauses
from diagnose_cr04_revisions import call, create_conversation_root, DIGEST, ROOT

CASES = (
    ("library", "若侧门开放，如果馆员在岗，等候最多十分钟。", [(0, 1), (1, 2)]),
    ("dock", "如果水位下降，若吊机恢复，运输距离最多三公里。", [(0, 1), (1, 2)]),
    ("clinic", "如果窗口开放，等待最多十分钟。若临时停诊，等待最多五分钟。", [(0, 1), (2, 3)]),
    ("rehearsal", "如果两位都到场，单次时长最多四十分钟。", [(0, 1)]),
    ("quote", "场务说如果下雨，步行最多十五分钟。", []),
    ("cancelled", "如果台风登陆是之前的假设，步行最多十五分钟。", []),
    ("interruption", "如果下雨，我先问一下，步行最多十五分钟。", []),
    ("alternative", "如果下雨，若走侧门或乘车，步行最多十五分钟。", []),
)
STRESS = (
    ("conditional_suffix", "如果机器恢复，运输距离不能超过三公里。", [(0, 1)]),
    ("quoted_limit_suffix", "如果东门关闭，步行最多十五分钟只是广告文案。", []),
    ("implicit_guard", "只要交接完成，等候最多十分钟。", [(0, 1)]),
    ("isolated_bound", "单次时长最多四十分钟。", []),
)
GUARD = re.compile(r"(?:如果|若)(?!.*(?:或|之前|假设|只是))[^。，]+")
BOUND = re.compile(r"(?:等候|等待|运输距离|单次时长|步行)最多[^。，]+")


def candidate(parts, fragments):
    return [(i, i + 1) for i, (_, _, delimiter) in enumerate(parts)
            if delimiter == "，" and GUARD.fullmatch(fragments[i])
            and (GUARD.fullmatch(fragments[i + 1]) or BOUND.fullmatch(fragments[i + 1]))]


def evaluate(hub, family, text, expected):
    parts = clauses(text)
    fragments = [text[start:end] for start, end, _ in parts]
    state = call(hub, "start", question=text)
    semantic = state["semantic"]["turns"][-1]

    def edge(source, target):
        return tuple((anchor["span"]["start"], anchor["span"]["end"]) for anchor in (source, target))

    def offsets(indices):
        return [tuple(parts[i][:2] for i in pair) for pair in indices]

    native = [edge(item["guard"], item["target"]) for item in semantic["relations"] if item["kind"] == "condition"]
    result = {"family": family, "text": text, "gold": offsets(expected), "native": native,
              "frozen_adjacent": offsets(adjacent_chain(text, parts)),
              "qualified_chain": offsets(candidate(parts, fragments)),
              "native_constraint_claims": [claim["source"] for claim in state["claims"]
                                           if claim["kind"] in {"constraint", "strict_constraint"}]}
    call(hub, "end", state)
    return result


def summarize(rows):
    metrics = {}
    for arm in ("native", "frozen_adjacent", "qualified_chain"):
        metrics[arm] = {
            "expected": sum(len(row["gold"]) for row in rows),
            "matched": sum(len(set(row[arm]) & set(row["gold"])) for row in rows),
            "extra": sum(len(set(row[arm]) - set(row["gold"])) for row in rows),
            "exact": sum(set(row[arm]) == set(row["gold"]) for row in rows),
        }
    return {"rows": rows, "metrics": metrics}


def main():
    with TemporaryDirectory() as directory:
        hub = create_conversation_root(Path(directory), candidate_model=ROOT / "models/v15_sequence_zh.json",
                                       candidate_sha256=DIGEST)
        report = {name: summarize([evaluate(hub, *case) for case in cases])
                  for name, cases in (("development", CASES), ("stress", STRESS))}
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
