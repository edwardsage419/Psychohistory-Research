"""Compare explicit graph endpoints on small, fictional condition and revision controls."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from diagnose_cr04_revisions import call, create_conversation_root, DIGEST, ROOT

CASES = (
    ("single", "如果下雨，步行最多十五分钟。", [(0, 1)]),
    ("nested", "如果下雨，如果车站开放，步行最多十五分钟。", [(0, 1), (1, 2)]),
    ("conjoined", "如果下雨而且车站开放，步行最多十五分钟。", [(0, 1)]),
    ("reset", "如果下雨，步行最多十五分钟。若晴天，步行最多二十分钟。", [(0, 1), (2, 3)]),
    ("replacement", "如果下雨，步行最多十五分钟。刚才说的只是举例。", [(0, 1)]),
)


def clauses(text):
    parts = []
    start = 0
    for index, char in enumerate(text):
        if char in "，。":
            parts.append((start, index, char))
            start = index + 1
    assert start == len(text)
    return parts


def adjacent_chain(text, parts):
    """Diagnostic bounded syntax arm. Each prospective edge has no execution authority."""
    out = []
    for index, (start, end, stop) in enumerate(parts):
        if not text[start:end].startswith(("如果", "若")) or stop != "，":
            continue
        next_start, next_end, _ = parts[index + 1]
        if text[next_start:next_end].startswith(("如果", "若", "步行最多")):
            out.append((index, index + 1))
    return out


def scoped_cases(hub):
    for label, text, gold in CASES:
        parts = clauses(text)
        state = call(hub, "start", question=text)
        semantic = state["semantic"]["turns"][-1]
        indices = {(start, end): index for index, (start, end, _) in enumerate(parts)}

        def endpoint(anchor):
            lo, hi = anchor["span"]["start"], anchor["span"]["end"]
            assert text[lo:hi] == anchor["source"]
            return indices[lo, hi]

        native = [(endpoint(item["guard"]), endpoint(item["target"]))
                  for item in semantic["relations"] if item["kind"] == "condition"]
        assert not any(claim["kind"] in {"constraint", "strict_constraint"} for claim in state["claims"])
        call(hub, "end", state)
        yield {"case": label, "text": text, "clauses": parts, "gold": gold,
               "native": native, "adjacent_chain": adjacent_chain(text, parts)}


def revisions(hub):
    cases = (
        ("explicit_match", "把前者的保温层厚度改为3米。", True),
        ("different_object", "把后者的保温层厚度改为3米。", False),
        ("reported", "邻居说把前者的保温层厚度改为3米。", False),
    )
    for name, edit, expected in cases:
        state = call(hub, "start", question="我想在青榆棚和远杉棚之间选。")
        state = call(hub, "turn", state, text="记录青榆棚的保温层厚度为2米。")
        [old] = [claim for claim in state["claims"] if claim["kind"] == "open_quantity"]
        state = call(hub, "confirm", state, claim_ids=[old["id"]])
        state = call(hub, "turn", state, text=edit)
        pending = [claim for claim in state["claims"] if claim["kind"] == "revision"]
        linked = len(pending) == 1 and pending[0]["prior_ids"] == [old["id"]]
        assert not any(claim["supersedes"] for claim in pending)
        assert linked == expected and len(pending) == int(expected), name
        call(hub, "end", state)
        yield {"case": name, "source": edit, "expected_cross_turn_edge": expected, "observed_cross_turn_edge": linked}


def main():
    with TemporaryDirectory() as directory:
        hub = create_conversation_root(Path(directory), candidate_model=ROOT / "models/v15_sequence_zh.json",
                                       candidate_sha256=DIGEST)
        rows = list(scoped_cases(hub))
        edits = list(revisions(hub))
    metrics = {}
    for arm in ("native", "adjacent_chain"):
        metrics[arm] = {
            "expected_edges": sum(len(row["gold"]) for row in rows),
            "matched_edges": sum(len(set(row[arm]) & set(row["gold"])) for row in rows),
            "extra_edges": sum(len(set(row[arm]) - set(row["gold"])) for row in rows),
            "exact_graphs": sum(set(row[arm]) == set(row["gold"]) for row in rows),
        }
    print(json.dumps({"condition_cases": rows, "condition_metrics": metrics, "revision_cases": edits},
                     ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
