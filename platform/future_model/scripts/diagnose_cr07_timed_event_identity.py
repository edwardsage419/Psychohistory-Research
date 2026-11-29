"""Trace same-name events with different date or clock anchors."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from diagnose_cr04_revisions import DIGEST, ROOT, call, create_conversation_root
from diagnose_cr07_event_identity import run


NARRATIVES = (
    ("same_clock_different_dates", "11月12日09:30开始设备交接，11月13日09:30开始设备交接。"),
    ("same_date_different_clocks", "11月12日09:30开始设备交接，11月12日15:30开始设备交接。"),
    ("date_missing", "09:30开始设备交接，15:30开始设备交接。"),
    ("unpunctuated", "11月12日09:30开始设备交接11月13日09:30开始设备交接。"),
)
INSTANCES = (
    ("same_clock_different_dates", ("11月12日九点半的设备交接", "11月13日九点半的设备交接")),
    ("same_date_different_clocks", ("11月12日九点半的设备交接", "11月12日下午三点半的设备交接")),
    ("same_date_ascii_clocks", ("11月12日09:30的设备交接", "11月12日15:30的设备交接")),
    ("same_date_fullwidth_clocks", ("11月12日09：30的设备交接", "11月12日15：30的设备交接")),
)


def narrative(hub, text):
    state = call(hub, "start", question=text)
    turn = state["semantic"]["turns"][-1]
    anchors = []
    for item in turn["candidates"]:
        if item["kind"] not in {"clock", "date"}:
            continue
        span = item["span"]
        if text[span["start"]:span["end"]] != item["source"]:
            raise ValueError(f"Invalid anchor: {item['source']}")
        anchors.append({key: item.get(key) for key in ("kind", "source", "local_time")})
    result = {
        "anchors": anchors,
        "frames": [{"source": item["source"], "clock": item.get("clock", {}).get("local_time"),
                    "subject": item["subject"]} for item in turn["frames"]],
        "ledger_claims": len(state["claims"]),
        "relation_kinds": [item["kind"] for item in turn["relations"]],
    }
    call(hub, "end", state)
    return result


def explicit_formats(hub):
    rows = {}
    for name, subject in (
        ("ascii", "11月12日09:30的设备交接"),
        ("fullwidth", "11月12日09：30的设备交接"),
        ("spoken", "11月12日九点半的设备交接"),
    ):
        state = call(hub, "start", question="我想核对设备交接记录。")
        state = call(hub, "turn", state, text=f"记录「{subject}」的「实测耗时」为15分钟。")
        rows[name] = [item["subject"] for item in state["claims"] if item["kind"] == "open_quantity"]
        call(hub, "end", state)
    return rows


def missing_identity(hub):
    state = call(hub, "start", question="我想核对设备交接记录。")
    for subject in INSTANCES[1][1]:
        state = call(hub, "turn", state, text=f"记录「{subject}」的「实测耗时」为15分钟。")
        [claim] = [item for item in state["claims"] if item["subject"] == subject]
        state = call(hub, "confirm", state, claim_ids=[claim["id"]])
    original_ids = {item["id"] for item in state["claims"]}
    controls = {}
    for name, subject in (("name_only", "设备交接"), ("clock_without_date", "九点半的设备交接")):
        state = call(hub, "turn", state, text=f"把「{subject}」的「实测耗时」改为12分钟。")
        state = call(hub, "turn", state, text="对。")
        controls[name] = {
            "confirmed_originals": sum(item["id"] in original_ids and item["status"] == "USER_CONFIRMED"
                                       for item in state["claims"]),
            "new_claims": sum(item["id"] not in original_ids for item in state["claims"]),
        }
    call(hub, "end", state)
    return controls


def main():
    with TemporaryDirectory() as directory:
        root = Path(directory)
        hub = create_conversation_root(root / "narratives", candidate_model=ROOT / "models/v15_sequence_zh.json",
                                       candidate_sha256=DIGEST)
        rows = {
            "narrative": {name: narrative(hub, text) for name, text in NARRATIVES},
            "explicit": {name: run(root / name, subjects, "实测耗时", "分钟") for name, subjects in INSTANCES},
            "explicit_formats": explicit_formats(hub),
            "missing_identity": missing_identity(hub),
        }
    print(json.dumps(rows, ensure_ascii=False, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
