"""Audit source-bound S10 softening without assigning a numeric duration or changing the ledger."""

from hashlib import sha256
import json
from pathlib import Path
import re
from tempfile import TemporaryDirectory

from diagnose_cr04_revisions import DIGEST, ROOT, call, create_conversation_root
from evaluate_v07_public import CORPORA, load_corpus
from psychohistory.decision_semantics import source_anchor


_ORIGINAL = re.compile(r"每周至少(?:保留|留出)半天")
_SOFTEN = re.compile(r"(?P<target>半天)这项(?:只是我希望做到的目标|只作为我的目标)[，,]"
                     r"(?:不作为强制条件了|不再作为硬条件)[。！!]?")
_QUALIFIED = re.compile(r"如果|要是|除非|朋友说|同事说|只是建议|仅供参考|示例|假设|[？?]")


def candidate(before, change):
    trimmed = change.strip()
    if (replacement := _SOFTEN.fullmatch(trimmed)) is None:
        return None
    semantic = before["semantic"]
    texts = [turn["text"] for turn in before["dialogue"] if turn["role"] == "user"]
    active = {(item["source"], item["id"]) for item in semantic["blocking_obligations"]}
    matches = []
    for text, turn in zip(texts, semantic["turns"], strict=True):
        raw = turn["raw_turn"]
        if _QUALIFIED.search(text) or sha256(text.encode()).hexdigest() != raw["raw_sha256"]:
            continue
        for item in turn["obligations"]:
            source, span = item["source"], item["span"]
            if (item["hard"] and item["field"] == "constraint" and not item["subject"] and _ORIGINAL.fullmatch(source)
                    and (source, item["id"]) in active and text[span["start"]:span["end"]] == source):
                matches.append({"revision": raw["revision"], "source": source, "span": span})
    if len(matches) != 1:
        return None
    (prior,) = matches
    target = source_anchor(replacement["target"], len(change) - len(change.lstrip()), sha256(change.encode()).hexdigest())
    return {"prior": prior, "target": target, "meaning": "qualitative_goal", "authority": "NONE"}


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
        assert public["current_native_goals"] == [["半天这项只是我希望做到的目标", "PROVISIONAL"]]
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
