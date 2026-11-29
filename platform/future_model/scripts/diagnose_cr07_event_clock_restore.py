"""Replay saved clock-bearing event recall and withdrawal in a temporary store."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from diagnose_cr04_revisions import call, create_conversation_root


SUBJECTS = ("11月12日09:30的设备交接", "11月12日15：30的设备交接")
QUESTION = "我该选「方案甲」，还是「方案乙」？方案甲每周到岗1天，方案乙每周到岗4天。我每周最多到岗2天。"
PROPERTY = "实测耗时"


def readback(hub, reader, epoch, decision_id, subject):
    result = call(hub, "recall_open_quantity", reader, epoch=epoch, decision_id=decision_id,
                  confirmed=True, text=f"查前次记录的「{subject}」的「{PROPERTY}」。")
    if result["authority"] != "NONE":
        raise ValueError("History receipt issued authority")
    return {"revision": result["record_revision"], "status": result["status"],
            "values": [item["value"] for item in result["values"]]}


def backup_shape(backup):
    payload = json.loads(backup["payload"])
    [decision] = payload["decisions"]
    latest = decision["snapshots"][-1]
    conversation = (latest["analysis"] or {}).get("conversation", {})
    return {
        "backup_version": backup["backup_version"],
        "analysis_available": latest["analysis"] is not None,
        "state_contains_open_quantity": "open_quantity:" in json.dumps(latest["state"], ensure_ascii=False),
        "active_open_sources": [
            [item["value"], item["status"], item["evidence_kind"], item["metadata"]["channel"]]
            for item in conversation.get("confirmed_sources", [])
            if item["field"].startswith("open_quantity:")
        ],
        "open_source_history": [
            [item["value"], item["status"]] for item in conversation.get("evidence_history", [])
            if item["field"].startswith("open_quantity:")
        ],
    }


def run(root):
    hub = create_conversation_root(root)
    owner = call(hub, "start", question=QUESTION)
    for subject, value in zip(SUBJECTS, (15, 21), strict=True):
        owner = call(hub, "turn", owner, text=f"记录「{subject}」的「{PROPERTY}」为{value}分钟。")
    owner = call(hub, "confirm", owner,
                 claim_ids=[item["id"] for item in owner["claims"] if item["status"] == "PROVISIONAL"],
                 option_ids=[item["id"] for item in owner["options"]], accept_context=True)
    epoch = hub.records.grant()["epoch"]
    decision_id = call(hub, "save", owner, epoch=epoch, save_confirmed=True)["decision_id"]
    reader = call(hub, "start", question="我想再次核对交接。")
    initial = [readback(hub, reader, epoch, decision_id, item) for item in SUBJECTS]
    incomplete = [readback(hub, reader, epoch, decision_id, item)
                  for item in ("设备交接", "09:30的设备交接", "11月12日15:30的设备交接")]
    old_backup = hub.records.export(epoch)

    [withdrawn] = [item for item in owner["claims"] if item["subject"] == SUBJECTS[0]]
    owner = call(hub, "withdraw_evidence", owner, claim_ids=[withdrawn["id"]], confirmed=True)
    unsaved = [readback(hub, reader, epoch, decision_id, item) for item in SUBJECTS]
    call(hub, "save", owner, epoch=epoch, save_confirmed=True)
    saved = [readback(hub, reader, epoch, decision_id, item) for item in SUBJECTS]
    active_backup = hub.records.export(epoch)
    old_eligible = hub.records.restore(epoch, old_backup)["eligible"]

    database = hub.records.root / "records.sqlite3"
    database.rename(root / "pre-restore.sqlite3")
    cold = create_conversation_root(root)
    preview = cold.records.restore(epoch, active_backup)
    if not (preview["eligible"] and preview["isolated"] and not database.exists()):
        raise ValueError("Current backup did not offer isolated preview")
    restored = cold.records.restore(epoch, active_backup, confirm=True)
    latest = cold.records.get(epoch, decision_id)["snapshots"][-1]
    cold_reader = call(cold, "start", question="我想再次核对交接。")
    after_restore = [readback(cold, cold_reader, epoch, decision_id, item) for item in SUBJECTS]
    reexported = cold.records.export(epoch)
    return {"backup_shape": {"before_withdrawal": backup_shape(old_backup),
                             "after_withdrawal": backup_shape(active_backup),
                             "after_restore": backup_shape(reexported)},
            "initial": initial, "incomplete": incomplete, "withdrawn_unsaved": unsaved,
            "withdrawn_saved": saved, "old_backup_eligible": old_eligible,
            "restored_decisions": restored["decision_count"], "analysis_status": latest["analysis_status"],
            "restored": after_restore}


if __name__ == "__main__":
    with TemporaryDirectory() as directory:
        print(json.dumps(run(Path(directory)), ensure_ascii=False, indent=2, sort_keys=True))
