"""Compare descriptive frame rankings in an offline author-development probe."""
import json
import re
from pathlib import Path
from tempfile import TemporaryDirectory

from diagnose_cr04_revisions import DIGEST, ROOT, call
from psychohistory.decision_conversation_api import create_conversation_root


def quantities(items):
    for item in items:
        unit = item.get("unit_anchor")
        if item.get("reading") == "LITERAL" and unit and item["value"] is not None:
            yield (item["value"], item["unit"], item.get("period")), unit["span"]["end"]


def unique(frames):
    return frames[0]["source"] if len(frames) == 1 else None


def rank(prior, current):
    edits = current["edits"]
    frames = prior["frames"]
    if len(edits) != 1 or not edits[0].get("target"):
        return {"subject": None, "old_value": None}
    edit = edits[0]
    target = edit["target"]
    start = target["span"]["start"]
    # Host spans are UTF-16 offsets. Convert the local prefix length to the same unit.
    match = re.search(r"的那", target["source"])
    end = start + len(target["source"][:match.start()].encode("utf-16-le")) // 2 if match else None
    cues = {key for key, stop in quantities(current["candidates"])
            if end is not None and start < stop == end}
    subject = unique([frame for frame in frames
                      if frame["subject"] and frame["subject"] in target["source"]])
    by_value = unique([frame for frame in frames
                       if len(cues) == 1 and cues.intersection(key for key, _ in quantities(frame["quantities"]))])
    return {"subject": subject, "old_value": by_value}


def main():
    families = json.loads((ROOT / "data/cr01_reference_controls.json").read_bytes())["families"]
    with TemporaryDirectory() as root:
        hub = create_conversation_root(Path(root), candidate_model=ROOT / "models/v15_sequence_zh.json",
                                       candidate_sha256=DIGEST)
        rows = []
        for family in families:
            for case in family["cases"]:
                initial = call(hub, "start", question=family["prior"])
                result = call(hub, "turn", initial, text=case["text"])
                prior, current = [state["semantic"]["turns"][-1] for state in (initial, result)]
                rows.append({"family": family["id"], "assertion": case["assertion"],
                             "expected": family["targets"].get(case["target"]),
                             **rank(prior, current)})
                call(hub, "end", result)
        negative_probes = (
            ("duplicate_old_value", "赤铜批的静置时间定为六小时，青铜批的静置时间定为六小时。",
             "把六小时的那批静置时间改成九小时。"),
            ("new_value_only", "赤铜批的静置时间定为六小时，青铜批的静置时间定为八小时。",
             "把那批静置时间改成六小时。"),
            ("unit_mismatch", "赤铜批的静置时间定为六小时，青铜批的静置时间定为八小时。",
             "把六分钟的那批静置时间改成九小时。"),
        )
        for name, prior_text, text in negative_probes:
            initial = call(hub, "start", question=prior_text)
            result = call(hub, "turn", initial, text=text)
            prior, current = [state["semantic"]["turns"][-1] for state in (initial, result)]
            rows.append({"probe": name, "expected": None, **rank(prior, current)})
            call(hub, "end", result)
    print(json.dumps(rows, ensure_ascii=False, sort_keys=True, indent=2))


if __name__ == "__main__":
    main()
