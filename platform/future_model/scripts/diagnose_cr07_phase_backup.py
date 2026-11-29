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
    original_payload = json.loads(backup["payload"])
    assert original_payload["backup_version"] == "1.3.0"
    assert original_payload["coverage"]["analysis"] and original_payload["coverage"]["phase_audit"]
    [decision] = original_payload["decisions"]
    [original] = decision["snapshots"]
    receipt = original["analysis"]["conversation"]
    [dismissed] = receipt["dismissed_scope_candidates"]
    expected_audit = {key: receipt[key] for key in ("scope_phase", "dismissed_scope_candidates")}
    assert original["phase_audit"] == expected_audit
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
    assert snapshot["phase_audit"] == expected_audit
    assert snapshot["analysis"] is None and snapshot["analysis_status"] == "RECOMPUTE_REQUIRED"
    assert cold.records.restore(epoch, backup, confirm=True)["decision_count"] == 0

    exported_again = cold.records.export(epoch)
    second_payload = json.loads(exported_again["payload"])
    assert not second_payload["coverage"]["analysis"] and second_payload["coverage"]["phase_audit"]
    [second_record] = second_payload["decisions"]
    [second_snapshot] = second_record["snapshots"]
    assert second_snapshot == snapshot
    assert {key for key in original if original[key] != second_snapshot[key]} == {"analysis", "analysis_status"}

    database.rename(root / "first-restore.sqlite3")
    cold = create_conversation_root(root)
    preview_again = cold.records.restore(epoch, exported_again)
    assert preview_again["eligible"] and preview_again["isolated"] and not database.exists()
    assert cold.records.restore(epoch, exported_again, confirm=True)["decision_count"] == 1
    [recovered_again] = cold.records.get(epoch, decision["decision_id"])["snapshots"]
    assert recovered_again == second_snapshot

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
            "restored_phase_audit_preserved": True, "repeat_restore_count": 0, "old_dismissal_rejected": True,
            "reexport_analysis_coverage": False, "second_restore_matches_reexport": True}


if __name__ == "__main__":
    with TemporaryDirectory() as directory:
        print(json.dumps(run(Path(directory)), indent=2))
