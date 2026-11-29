"""Replay outcome attribution on a cold-restored phase audit record."""
from datetime import UTC, datetime
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from diagnose_cr04_budget_scope import combined
from diagnose_cr04_phase_stress import create_conversation_root


def now():
    return datetime.now(UTC).isoformat()


def refused(operation):
    try:
        operation()
    except ValueError:
        return
    raise AssertionError("Invalid action or feedback provenance was accepted")


def run(root):
    hub = create_conversation_root(root)
    combined(hub)
    epoch = hub.records.grant()["epoch"]
    [record] = hub.records.list(epoch)
    identity = record["decision_id"]
    backup = hub.records.export(epoch)
    (hub.records.root / "records.sqlite3").rename(root / "pre-restore.sqlite3")
    records = create_conversation_root(root).records
    assert records.restore(epoch, backup, confirm=True)["decision_count"] == 1
    [before] = records.get(epoch, identity)["snapshots"]
    option = before["state"]["options"][0]["id"]
    revision = before["revision"]
    audit = before["phase_audit"]
    assert audit["scope_phase"]["phase"] == "正式交付"

    refused(lambda: records.review(epoch, identity, "虚构的先行回访", now(), "real"))
    refused(lambda: records.action(epoch, identity, option, now(), revision + 1))
    action = records.action(epoch, identity, option, now(), revision)
    synthetic = records.review(epoch, identity, "虚构情景试算", now(), "synthetic")
    observed = records.review(epoch, identity, "虚构用户报告原值", now(), "real")
    refused(lambda: records.correct_review(epoch, identity, "错误修订引用", now(), "real",
                                           review_index=2, action_revision=revision + 1, confirmed=True))
    correction = records.correct_review(epoch, identity, "虚构用户报告更正", now(), "real",
                                        review_index=2, action_revision=revision, confirmed=True)
    assert correction["supersedes_review"] == 2
    assert synthetic["option_id"] == observed["option_id"] == correction["option_id"] == option
    current = records.get(epoch, identity)
    assert current["action"] == action and current["reviews"] == [synthetic, observed, correction]
    [after] = current["snapshots"]
    assert after == before and after["analysis_status"] == "RECOMPUTE_REQUIRED" and after["analysis"] is None
    assert not records.restore(epoch, backup)["eligible"]

    updated = records.export(epoch)
    (records.root / "records.sqlite3").rename(root / "post-feedback.sqlite3")
    restored = create_conversation_root(root).records
    assert restored.restore(epoch, updated, confirm=True)["decision_count"] == 1
    assert restored.get(epoch, identity) == current
    return {"phase_audit_retained": True, "review_without_action": "REFUSED", "wrong_revision": "REFUSED",
            "action_revision": revision, "review_channels": [row["kind"] for row in current["reviews"]],
            "correction_target": correction["supersedes_review"], "analysis": after["analysis_status"],
            "stale_backup": "REFUSED", "cold_restore_preserved_attribution": True}


if __name__ == "__main__":
    with TemporaryDirectory() as directory:
        print(json.dumps(run(Path(directory)), ensure_ascii=False, indent=2))
