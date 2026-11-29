"""Verify mixed authenticated phase, resource, and legacy records."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from diagnose_cr04_budget_scope import combined
from diagnose_cr04_phase_stress import create_conversation_root
from test_decision_records import snapshot
from test_decision_resources_records import resource_payload


def run(root):
    hub = create_conversation_root(root)
    records = hub.records
    epoch = records.grant()["epoch"]
    legacy = records.save(epoch, *snapshot())
    legacy_backup = records.export(epoch)
    assert legacy_backup["backup_version"] == "1.0.0"
    assert records.restore(epoch, legacy_backup)["eligible"]
    resource = records.save(epoch, *snapshot(), resource_state=resource_payload())
    resource_backup = records.export(epoch)
    assert resource_backup["backup_version"] == "1.2.0"
    assert records.restore(epoch, resource_backup)["eligible"]
    combined(hub)
    backup = records.export(epoch)
    data = json.loads(backup["payload"])
    assert backup["backup_version"] == data["backup_version"] == "1.3.0"
    assert all(data["coverage"][key] for key in ("resource_snapshots", "resource_predictions", "phase_audit", "analysis"))
    phase = next(record["snapshots"][0] for record in data["decisions"]
                 if "phase_audit" in record["snapshots"][0])
    original = {row["decision_id"]: row for row in (legacy, resource, phase)}

    database = records.root / "records.sqlite3"
    database.rename(root / "pre-restore.sqlite3")
    cold = create_conversation_root(root).records
    wrong_version = {**backup, "backup_version": "1.2.0"}
    assert not cold.restore(epoch, wrong_version)["eligible"]
    assert not cold.restore(epoch, resource_backup)["eligible"]
    preview = cold.restore(epoch, backup)
    assert preview["decision_count"] == 3 and preview["eligible"] and not database.exists()
    assert cold.restore(epoch, backup, confirm=True)["decision_count"] == 3
    for identity, before in original.items():
        [after] = cold.get(epoch, identity)["snapshots"]
        assert after == {**before, "analysis": None, "analysis_status": "RECOMPUTE_REQUIRED"}
    reexport = json.loads(cold.export(epoch)["payload"])
    assert reexport["backup_version"] == "1.3.0"
    assert not reexport["coverage"]["analysis"]
    assert all(reexport["coverage"][key] for key in ("resource_snapshots", "resource_predictions", "phase_audit"))

    return {"legacy_formats_preflight": ["1.0.0", "1.2.0"], "mixed_format": "1.3.0",
            "restored": len(original), "version_mismatch_rejected": True, "incomplete_old_backup_rejected": True,
            "phase_resource_core_preserved": True, "analysis_requires_recompute": True}


if __name__ == "__main__":
    with TemporaryDirectory() as directory:
        print(json.dumps(run(Path(directory)), indent=2))
