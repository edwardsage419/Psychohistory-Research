"""Measure cross-field and historical distractors for offline old-value ranking."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from diagnose_cr04_revisions import DIGEST, ROOT, call
from psychohistory.decision_conversation_api import create_conversation_root
from rank_cr04_reference_frames import rank


WALK = "步行最多二十分钟。"
TRAVEL = "通勤最多二十分钟。"
CHANGE = "把二十分钟的那个步行上限改为十二分钟。"
CONTROLS = (
    ("cross_field_tie", (WALK + TRAVEL,), WALK.rstrip("。")),
    ("cross_field_only", (TRAVEL,), None),
    ("earlier_target", (WALK, TRAVEL), WALK.rstrip("。")),
    ("historical_only", ("以前步行最多二十分钟。", "步行最多十五分钟。"), None),
    ("historical_alias", ("从前步行最多二十分钟。", "步行最多十五分钟。"), None),
    ("reported_only", ("中介说步行最多二十分钟。",), None),
    ("guarded_only", ("如果下雨，步行最多二十分钟。",), None),
    ("same_field_repeated", (WALK, WALK), None),
)


def score(history, current):
    frames = [frame for turn in history for frame in turn["frames"]]
    edits = current["edits"]
    target_span = edits[0].get("target", {}).get("span") if len(edits) == 1 else None
    concepts = {frame["concept"] for frame in current["frames"]
                if frame["span"] == target_span and frame["concept"]}
    typed = [frame for frame in frames if frame["concept"] in concepts and len(concepts) == 1]
    asserted = [frame for frame in typed
                if frame["epistemic"] == "ASSERTED" and not frame["actor"] and not frame["guard"]]
    options = {
        "latest": history[-1]["frames"],
        "all_history": frames,
        "same_concept": typed,
        "asserted_unguarded": asserted,
    }
    return {key: rank({"frames": candidates}, current)["old_value"]
            for key, candidates in options.items()}


def main():
    rows = []
    with TemporaryDirectory() as root:
        hub = create_conversation_root(Path(root), candidate_model=ROOT / "models/v15_sequence_zh.json",
                                       candidate_sha256=DIGEST)
        for name, texts, expected in CONTROLS:
            state = call(hub, "start", question=texts[0])
            for text in texts[1:]:
                state = call(hub, "turn", state, text=text)
            result = call(hub, "turn", state, text=CHANGE)
            turns = result["semantic"]["turns"]
            rows.append({"probe": name, "expected": expected, **score(turns[:-1], turns[-1]),
                         "prior_frames": [[frame["source"], frame["concept"], frame["epistemic"],
                                           bool(frame["guard"])] for turn in turns[:-1]
                                          for frame in turn["frames"]]})
            call(hub, "end", result)
    print(json.dumps(rows, ensure_ascii=False, sort_keys=True, indent=2))


if __name__ == "__main__":
    main()
