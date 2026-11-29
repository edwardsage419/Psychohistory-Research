"""Compare offline historical cue rules against frozen frame boundaries."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from diagnose_cr04_revisions import DIGEST, ROOT, call
from psychohistory.decision_conversation_api import create_conversation_root


CONTROLS = (
    ("plain_alias", "从前步行最多二十分钟。", ("HISTORICAL",)),
    ("recognized", "以前步行最多二十分钟。", ("HISTORICAL",)),
    ("separate_frames", "从前步行最多二十分钟，现在步行最多十五分钟。", ("HISTORICAL", "ASSERTED")),
    ("unsplit_contrast", "从前步行最多二十分钟现在步行最多十五分钟。", ("HISTORICAL", "ASSERTED")),
    ("negated", "并不是从前步行最多二十分钟。", ("UNKNOWN",)),
    ("current", "当前步行最多二十分钟。", ("ASSERTED",)),
    ("reception", "从前台走到门口最多二十分钟。", ("ASSERTED",)),
    ("front_door", "从前门走到站台最多二十分钟。", ("ASSERTED",)),
    ("possessive", "从前的步行上限作废，现在步行最多十五分钟。", ("HISTORICAL", "ASSERTED")),
)


def prefix(frame):
    source = frame["source"]
    label = frame["epistemic"]
    if label == "ASSERTED" and source.startswith(("从前步行", "从前的步行")):
        if not any(cue in source for cue in ("现在", "目前", "当前")):
            return "HISTORICAL"
    return label


def main():
    rows = []
    with TemporaryDirectory() as root:
        hub = create_conversation_root(Path(root), candidate_model=ROOT / "models/v15_sequence_zh.json",
                                       candidate_sha256=DIGEST)
        for name, text, expected in CONTROLS:
            state = call(hub, "start", question=text)
            frames = state["semantic"]["turns"][-1]["frames"]
            rows.append({
                "probe": name, "expected": expected,
                "sources": [item["source"] for item in frames],
                "frozen": [item["epistemic"] for item in frames],
                "substring": ["HISTORICAL" if "从前" in item["source"] else item["epistemic"]
                              for item in frames],
                "restricted_prefix": [prefix(item) for item in frames],
                "ledger_claims": len(state["claims"]),
            })
            call(hub, "end", state)
    print(json.dumps(rows, ensure_ascii=False, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
