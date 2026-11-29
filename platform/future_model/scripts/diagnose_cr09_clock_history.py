"""Trace clock candidates through frozen conversation frame and obligation layers."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from diagnose_cr04_revisions import DIGEST, ROOT, call
from psychohistory.decision_conversation_api import create_conversation_root


CASES = {
    "merged": "原先九点开会目前十点开会。",
    "separated": "原先九点开会，目前十点开会。",
    "current": "目前十点开会。",
    "guarded": "如果场地开放，十点开会。",
    "reported": "主持人说十点开会。",
    "reported_broker": "中介说十点开会。",
    "reported_bound": "主持人说必须十点前开会。",
    "bound": "必须十点前开会。",
    "mixed_bounds": "以前必须九点前开会，现在必须十点前开会。",
    "duration_clock": "会议最多三十分钟，必须十点前开会。",
}


def clock(item):
    return {key: item.get(key) for key in ("source", "span", "local_time", "reading", "edge", "authority")}


def trace(hub, text):
    state = call(hub, "start", question=text)
    turn = state["semantic"]["turns"][-1]
    result = {
        "text": text,
        "clock_candidates": [clock(item) for item in turn["candidates"] if item["kind"] == "clock"],
        "frames": [
            {"source": item["source"], "state": item["epistemic"], "operator": item["operator"],
             "guard": bool(item["guard"]), "clock": clock(item["clock"]) if "clock" in item else None,
             "quantities": len(item["quantities"])}
            for item in turn["frames"]
        ],
        "obligations": [{key: item.get(key) for key in ("source", "field", "reason")}
                        for item in turn["obligations"]],
        "ledger": [{key: item.get(key) for key in ("source", "kind", "field", "status")}
                   for item in state["claims"]],
    }
    call(hub, "end", state)
    return result


def main():
    with TemporaryDirectory() as root:
        hub = create_conversation_root(Path(root), candidate_model=ROOT / "models/v15_sequence_zh.json",
                                       candidate_sha256=DIGEST)
        rows = {name: trace(hub, text) for name, text in CASES.items()}
    print(json.dumps(rows, ensure_ascii=False, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
