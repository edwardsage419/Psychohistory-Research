"""Probe explicit event and destination identity using the native open-quantity ledger."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from diagnose_cr04_revisions import call, create_conversation_root


def run(root, subjects, field, unit):
    hub = create_conversation_root(root)
    state = call(hub, "start", question="我想核对安排。")
    ids = {}
    for idx, subject in enumerate(subjects):
        state = call(hub, "turn", state, text=f"记录「{subject}」的「{field}」为{15 + idx}{unit}。")
        [draft] = [item for item in state["claims"]
                   if item["kind"] == "open_quantity" and item["subject"] == subject]
        state = call(hub, "confirm", state, claim_ids=[draft["id"]])
        ids[subject] = draft["id"]

    first = subjects[0]
    state = call(hub, "turn", state, text=f"把「{first}」的「{field}」改为12{unit}。")
    [replacement] = [item for item in state["claims"] if item["kind"] == "revision"]
    assert replacement["prior_ids"] == [ids[first]] and not replacement["supersedes"]
    state = call(hub, "turn", state, text="对。")
    accepted = next(item for item in state["claims"] if item["id"] == replacement["id"])
    other = next(item for item in state["claims"] if item["id"] == ids[subjects[1]])
    assert accepted["supersedes"] == ids[first] and other["status"] == "USER_CONFIRMED"
    state = call(hub, "withdraw_evidence", state, confirmed=True, claim_ids=[replacement["id"]])
    state = call(hub, "turn", state, text=f"把「{first}」的「{field}」改为13{unit}。")
    assert not any(item["kind"] == "revision" and item["value"] == "13" for item in state["claims"])
    return {"explicit_identity_linked": True, "other_identity_unchanged": True,
            "withdrawn_identity_rejected": True, "analysis": bool(state["analysis"])}


def main():
    fixtures = {
        "destination": (("去车站的路线", "去诊所的路线"), "实测步行时长", "分钟"),
        "event_occurrence": (("周一的设备交接", "周四的设备交接"), "实测耗时", "分钟"),
    }
    with TemporaryDirectory() as directory:
        records = {name: run(Path(directory) / name, *fixture) for name, fixture in fixtures.items()}
    print(json.dumps(records, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
