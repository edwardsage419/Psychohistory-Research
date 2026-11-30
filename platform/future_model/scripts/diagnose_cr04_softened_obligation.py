"""Audit source-bound S10 softening without assigning a numeric duration or changing the ledger."""

import json
from pathlib import Path
from tempfile import TemporaryDirectory

from diagnose_cr04_revisions import DIGEST, ROOT, call, create_conversation_root
from evaluate_v07_public import CORPORA, load_corpus
from psychohistory.decision_obligation_revision import obligation_softening_candidate
from psychohistory.decision_parser_registry import RawTurn


def candidate(before, change):
    semantic = before["semantic"]
    turns = semantic["turns"]
    raw = RawTurn(change, before["session_instance"], before["revision"] + 1, len(turns),
                  before["result"]["authority_generation"]).describe()
    texts = (turn["text"] for turn in before["dialogue"] if turn["role"] == "user")
    proposal = obligation_softening_candidate(change, raw, turns, texts, semantic["blocking_obligations"])
    if proposal is None:
        return None
    return {key: proposal[key] for key in ("target", "meaning", "authority")} | {
        "prior": {key: proposal["prior"][key] for key in ("revision", "source", "span")}
    }


def replay(hub, original, change):
    before = call(hub, "start", question=original)
    receipt = candidate(before, change)
    after = call(hub, "turn", before, text=change)
    blockers = [[item["source"], item["reason"]] for item in after["semantic"]["blocking_obligations"]]
    goals = [[item["source"], item["status"]] for item in after["claims"] if item["field"] == "goal"]
    call(hub, "end", after)
    return {"receipt": receipt, "current_native_blockers": blockers, "current_native_goals": goals}


def main():
    [first, softened] = [turn["text"] for source in CORPORA for episode in load_corpus(*source)
                         if episode["id"] == "S10" for turn in episode["turns"]]
    with TemporaryDirectory(prefix="ph-s10-softening-") as workspace:
        hub = create_conversation_root(Path(workspace), candidate_model=ROOT / "models/v15_sequence_zh.json",
                                       candidate_sha256=DIGEST)
        public = replay(hub, first, softened)
        assert public["receipt"]["prior"]["source"] == "每周至少保留半天"
        assert public["current_native_blockers"] == [["每周至少保留半天", "VERIFY_BOUND"]]
        assert public["current_native_goals"] == []
        parallel = replay(hub, "每周至少留出半天。预算最多500元。", "半天这项只作为我的目标，不再作为硬条件。")
        assert parallel["receipt"]["prior"]["source"] == "每周至少留出半天"
        assert any("预算最多500元" == source for source, _ in parallel["current_native_blockers"])
        negative = {
            "reported_current": (first, f"朋友说：{softened}"),
            "conditional_current": (first, f"如果不出门，{softened}"),
            "question": (first, softened.rstrip("。") + "吗？"),
            "quoted": (first, f"‘{softened}’"),
            "another_quantity": (first, softened.replace("半天", "一天")),
            "no_origin": ("预算最多500元。", softened),
            "repeated": ("每周至少保留半天。每周至少留出半天。", softened),
            "conditional_prior": ("如果家人有空，每周至少保留半天。", softened),
            "reported_prior": ("朋友说每周至少保留半天。", softened),
            "example_prior": ("每周至少保留半天。这个只是示例。", softened),
        }
        controls = {name: replay(hub, before, after)["receipt"] for name, (before, after) in negative.items()}
        assert all(value is None for value in controls.values())
    print(json.dumps({"corpora": dict(CORPORA), "model_sha256": DIGEST, "public": public,
                     "independent_budget": parallel, "negative_controls": sorted(controls)},
                    ensure_ascii=False, sort_keys=True, indent=2))


if __name__ == "__main__":
    main()
