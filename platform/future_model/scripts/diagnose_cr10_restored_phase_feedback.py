"""Replay outcome attribution on a cold-restored phase audit record."""
from datetime import UTC, datetime
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from diagnose_cr04_budget_chain import FACTS
from diagnose_cr04_budget_scope import combined
from diagnose_cr04_phase_stress import call, create_conversation_root, phase, prepare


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


def run_multirevision(root):
    hub = create_conversation_root(root)
    records = hub.records
    epoch = records.grant()["epoch"]
    view, _, scope = prepare(hub, FACTS)
    view = call(hub, "turn", view, text="预算这项底线只用于正式上线，内部试运行不适用。")
    [candidate] = view["semantic"]["pending_budget_scope_candidates"]
    view = call(hub, "dismiss_scope_narrowing", view, candidate_id=candidate["id"], confirmed=True)
    view = call(hub, "confirm", view, accept_context=True)
    today = datetime.now(UTC).date().isoformat()
    view = call(hub, "update_resources", view, confirmed=True, resources={
        "as_of": today, "reserve": "20", "cash": {
            "currency": "CNY", "opening_balance": "80", "balance_includes_through": today,
        },
    })
    view = phase(hub, view, scope, "正式交付")
    first = call(hub, "save", view, epoch=epoch, save_confirmed=True)
    view = phase(hub, view, scope, "试验阶段")
    second = call(hub, "save", view, epoch=epoch, save_confirmed=True)
    identity = first["decision_id"]
    assert second["revision"] == 2 and second["decision_id"] == identity
    original = records.get(epoch, identity)["snapshots"]
    assert [item["phase_audit"]["scope_phase"]["phase"] for item in original] == ["正式交付", "试验阶段"]
    option = second["state"]["options"][0]["id"]
    refused(lambda: records.action(epoch, identity, option, now(), 1))
    records.action(epoch, identity, option, now(), 2)
    records.review(epoch, identity, "虚构用户报告", now(), "real")
    previous = records.resource_replay(epoch, identity, revision=1)
    reported = records.resource_replay(epoch, identity, revision=2)
    assert previous["actual_action"] is None and not previous["reviews"]
    assert set(previous["outcome_coverage"].values()) == {"UNOBSERVED"}
    assert reported["outcome_coverage"][option] == "USER_REPORTED"
    stale = records.export(epoch)
    refused(lambda: records.withdraw_review(epoch, identity, review_index=1, action_revision=1, confirmed=True))
    records.withdraw_review(epoch, identity, review_index=1, action_revision=2, confirmed=True)
    assert not records.restore(epoch, stale)["eligible"]
    withdrawn = records.resource_replay(epoch, identity, revision=2)
    assert withdrawn["outcome_coverage"][option] == "NO_REAL_REVIEW" and not withdrawn["reviews"]
    assert len(withdrawn["review_history"]) == 1 and withdrawn["review_history"][0].get("withdrawn_at")
    backup = records.export(epoch)
    (records.root / "records.sqlite3").rename(root / "before-cold.sqlite3")
    cold = create_conversation_root(root).records
    assert cold.restore(epoch, backup, confirm=True)["decision_count"] == 1
    assert cold.resource_replay(epoch, identity, revision=1) == previous
    assert cold.resource_replay(epoch, identity, revision=2) == withdrawn
    restored = cold.get(epoch, identity)["snapshots"]
    assert restored == [{**item, "analysis": None, "analysis_status": "RECOMPUTE_REQUIRED"} for item in original]
    return {"action_revision": 2, "previous_revision": "UNOBSERVED", "before_withdrawal": "USER_REPORTED",
            "after_withdrawal": "NO_REAL_REVIEW", "phase_audits_preserved": len(restored),
            "restored_analysis": "RECOMPUTE_REQUIRED"}


if __name__ == "__main__":
    with TemporaryDirectory() as directory:
        root = Path(directory)
        (root / "single").mkdir()
        (root / "multi").mkdir()
        print(json.dumps({"single": run(root / "single"), "multirevision": run_multirevision(root / "multi")},
                         ensure_ascii=False, indent=2))
