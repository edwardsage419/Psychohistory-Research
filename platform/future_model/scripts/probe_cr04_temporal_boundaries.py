"""Compare offline temporal boundary proposals against author-marked punctuation."""
import json
from pathlib import Path
import re
from tempfile import TemporaryDirectory

from diagnose_cr04_revisions import DIGEST, ROOT, call
from psychohistory.decision_conversation_api import create_conversation_root


# A vertical bar marks the author boundary and is removed before replay.
SAMPLES = (
    ("walk", "以前步行最多二十分钟|现在步行最多十五分钟"),
    ("schedule", "原先九点开会|目前十点开会"),
    ("budget", "过去预算上限是三千元|当前预算上限是两千元"),
    ("mixed", "以前步行最多二十分钟|现在预算上限是三千元"),
    ("ellipsis", "以前预算最多三千元|现在两千元"),
    ("current_only", "我确认现在步行最多十五分钟"),
    ("nested", "原先讨论过现在先开会这个安排"),
    ("quoted", "原先会议纪要写着“现在十点开会”"),
    ("no_old_cue", "步行最多二十分钟|现在步行最多十五分钟"),
)
CURRENT = re.compile(r"现在|目前|当前")
HISTORICAL = re.compile(r"^(?:以前|原先|过去)")
NUMERIC_END = re.compile(r"[零一二两三四五六七八九十百千万\d](?:分钟|元|点)$")
NUMERAL = re.compile(r"[零一二两三四五六七八九十百千万\d]")


def boundary(text):
    matches = list(CURRENT.finditer(text))
    return matches[0].start() if len(matches) == 1 and matches[0].start() > 0 else None


def guarded_boundary(text, offset):
    if offset is None:
        return None
    left, right = text[:offset], text[offset:]
    if HISTORICAL.match(left) and NUMERIC_END.search(left) and NUMERAL.search(right):
        return offset
    return None


def inspect(hub, text):
    state = call(hub, "start", question=text + "。")
    frames = state["semantic"]["turns"][-1]["frames"]
    out = [{"source": frame["source"], "state": frame["epistemic"],
            "quantities": [[q.get("value"), q.get("unit")] for q in frame["quantities"]]}
           for frame in frames]
    call(hub, "end", state)
    return out


def punctuate(text, offset):
    return text if offset is None else text[:offset] + "，" + text[offset:]


def main():
    with TemporaryDirectory() as directory:
        hub = create_conversation_root(Path(directory), candidate_model=ROOT / "models/v15_sequence_zh.json",
                                       candidate_sha256=DIGEST)
        rows = []
        for name, marked in SAMPLES:
            expected = marked.index("|") if "|" in marked else None
            text = marked.replace("|", "")
            naive = boundary(text)
            guarded = guarded_boundary(text, naive)
            rows.append({"case": name, "expected": expected, "naive": naive, "guarded": guarded,
                         "frozen_frames": inspect(hub, text),
                         "guarded_frames": inspect(hub, punctuate(text, guarded)),
                         "oracle_frames": inspect(hub, punctuate(text, expected))})
    print(json.dumps(rows, ensure_ascii=False, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
