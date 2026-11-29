"""Check native phase receipts in an authenticated backup and cold restore."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from diagnose_cr04_budget_scope import combined, reject
from diagnose_cr04_phase_stress import call, create_conversation_root, prepare


def run(root):
    hub = create_conversation_root(root)
    combined(hub)
    epoch = hub.records.grant()["epoch"]
    backup = hub.records.export(epoch)
    [decision] = json.loads(backup["payload"])["decisions"]
    [original] = decision["snapshots"]
    receipt = original["analysis"]["conversation"]
    [dismissed] = receipt["dismissed_scope_candidates"]
    assert receipt["scope_phase"]["phase"] == "正式交付"
    assert any(row["id"] == receipt["scope_phase"]["scope_claim_id"] for row in receipt["confirmed_sources"])

    database = hub.records.root / "records.sqlite3"
    database.rename(root / "pre-restore.sqlite3")
    cold = create_conversation_root(root)
    preview = cold.records.restore(epoch, backup)
    assert preview["eligible"] and preview["isolated"] and not database.exists()
    restored = cold.records.restore(epoch, backup, confirm=True)
    assert restored["decision_count"] == 1
    [snapshot] = cold.records.get(epoch, decision["decision_id"])["snapshots"]
    assert snapshot["state"] == original["state"]
    assert snapshot["analysis"] is None and snapshot["analysis_status"] == "RECOMPUTE_REQUIRED"
    assert cold.records.restore(epoch, backup, confirm=True)["decision_count"] == 0

    view, _, _ = prepare(cold, "方案乙费用为六百元。")
    source = "预算这项底线只用于正式上线，内部试运行不适用。"
    view = call(cold, "turn", view, text=source)
    [candidate] = view["semantic"]["pending_budget_scope_candidates"]
    assert candidate["source"] == source and candidate["id"] != dismissed
    reject(lambda: call(cold, "dismiss_scope_narrowing", view, candidate_id=dismissed, confirmed=True),
           "尚未确认且未略过")
    assert not view["semantic"].get("dismissed_scope_candidates")
    return {"backup_contains_phase_and_dismissal": True, "preview_isolated": True,
            "restored_state_equal": True, "restored_analysis": snapshot["analysis_status"],
            "restored_receipt_available": False, "repeat_restore_count": 0, "old_dismissal_rejected": True}


if __name__ == "__main__":
    with TemporaryDirectory() as directory:
        print(json.dumps(run(Path(directory)), indent=2))
