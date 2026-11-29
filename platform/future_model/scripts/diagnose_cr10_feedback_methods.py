"""Replay fictional outcomes and independently check local method-source gating."""
from datetime import UTC, datetime
import json
from pathlib import Path
from shutil import copyfile
from tempfile import TemporaryDirectory

from psychohistory.decision_knowledge import KnowledgeIndex, discover_knowledge
from psychohistory.decision_records import DecisionRecords
from test_decision_records import snapshot
from test_decision_resources_records import resource_payload

ROOT = Path(__file__).resolve().parents[3]
MANIFEST = Path("research/decision_hub/2026-11-24-method-corpus-index/corpus_index.json")
POLICY = Path("docs/PUBLICATION_POLICY.md")
GATE = Path("research/decision_methods/C028_INTERVAL_HARD_CONSTRAINT_FEASIBILITY_2026-11-20.md")


def feedback(root):
    store = DecisionRecords(root)
    epoch = store.grant()["epoch"]
    state, analysis = snapshot()
    identity = state["decision_id"]
    saved = {1: store.save(epoch, state, analysis, resource_state=resource_payload()),
             2: store.save(epoch, *snapshot(identity, 2), resource_state=resource_payload("95.05"))}
    store.action(epoch, identity, "a", datetime.now(UTC).isoformat(), 2)

    def replay(revision):
        result = store.resource_replay(epoch, identity, revision=revision)
        assert result["training"] == "DISABLED"
        assert result["matches_original"]
        assert result["original_prediction"] == saved[revision]["resource_prediction"]
        return {"coverage": result["outcome_coverage"], "reviews": [row["kind"] for row in result["reviews"]],
                "action_revision": result["actual_action"]["revision"] if result["actual_action"] else None}

    store.review(epoch, identity, "Fictional scenario description.", datetime.now(UTC).isoformat(), "synthetic")
    synthetic_only = replay(2)
    assert synthetic_only == {"coverage": {"a": "NO_REAL_REVIEW", "b": "UNOBSERVED"},
                              "reviews": ["synthetic"], "action_revision": 2}
    timestamp = datetime.now(UTC).isoformat()
    observation = "Fictional fixture for the user-reported channel."
    first = store.review(epoch, identity, observation, timestamp, "real")
    assert store.review(epoch, identity, observation, timestamp, "real") == first
    mixed = replay(2)
    assert mixed == {"coverage": {"a": "USER_REPORTED", "b": "UNOBSERVED"},
                     "reviews": ["synthetic", "real"], "action_revision": 2}
    previous = replay(1)
    assert previous == {"coverage": {"a": "UNOBSERVED", "b": "UNOBSERVED"},
                        "reviews": [], "action_revision": None}
    before_correction = store.export(epoch)
    revised = store.review(epoch, identity, "Fictional correction: the earlier report was reversed.",
                           datetime.now(UTC).isoformat(), "real")
    appended = store.resource_replay(epoch, identity, revision=2)
    assert appended["reviews"][-2:] == [first, revised]
    observation = "Fictional explicit correction of the original report."
    observed_at = datetime.now(UTC).isoformat()
    def correct(**overrides):
        args = {"review_index": 2, "action_revision": 2, "confirmed": True}
        return store.correct_review(epoch, identity, observation, observed_at, "real", **{**args, **overrides})
    for change, error in (({"confirmed": False}, PermissionError), ({"action_revision": 1}, ValueError),
                          ({"review_index": 1}, ValueError)):
        try:
            correct(**change)
        except error:
            pass
        else:
            raise AssertionError("Invalid outcome correction was accepted")
    corrected = correct()
    assert corrected["supersedes_review"] == 2 and correct() == corrected
    combined = store.resource_replay(epoch, identity, revision=2)
    assert combined["reviews"][-2:] == [revised, corrected]
    assert combined["review_history"][1:] == [first, revised, corrected]
    assert combined["outcome_coverage"] == {"a": "USER_REPORTED", "b": "UNOBSERVED"}
    assert store.resource_replay(epoch, identity, revision=1)["reviews"] == []
    assert not store.restore(epoch, before_correction)["eligible"]

    before_withdrawal = store.export(epoch)
    for index in (3, 4):
        receipt = store.withdraw_review(epoch, identity, review_index=index, action_revision=2, confirmed=True)
        assert store.withdraw_review(epoch, identity, review_index=index, action_revision=2, confirmed=True) == receipt
    withdrawn = store.resource_replay(epoch, identity, revision=2)
    assert withdrawn["outcome_coverage"] == {"a": "NO_REAL_REVIEW", "b": "UNOBSERVED"}
    assert [item["kind"] for item in withdrawn["reviews"]] == ["synthetic"]
    assert len(withdrawn["review_history"]) == 4 and withdrawn["actual_action"] == combined["actual_action"]
    assert not store.restore(epoch, before_withdrawal)["eligible"]
    current = store.export(epoch)
    (store.root / "records.sqlite3").unlink()
    assert store.restore(epoch, current)["eligible"]
    assert store.restore(epoch, current, confirm=True)["decision_count"] == 1
    recovered = store.resource_replay(epoch, identity, revision=2)
    assert recovered == withdrawn
    assert store.get(epoch, identity)["snapshots"][-1]["analysis_status"] == "RECOMPUTE_REQUIRED"
    store.delete(epoch, identity)
    assert not store.restore(epoch, current)["eligible"]
    return {"synthetic_only": synthetic_only, "mixed": mixed, "previous": previous,
            "correction_appended": True, "explicit_correction_kept_original_in_history": True,
            "withdrawn_outcomes": withdrawn["outcome_coverage"], "prior_export": "REFUSED", "export_after_record_deletion": "REFUSED"}


def methods(root):
    def discover(index):
        result = discover_knowledge("判断是否违反硬约束", index=index)
        method, = result["methods"]
        assert method["authority"] == result["authority"] == "NONE"
        return {"method": method["method"], "status": method["status"],
                "source_status": method["source_status"], "frontier": [item["id"] for item in method["frontier"]]}

    public = KnowledgeIndex(ROOT)
    baseline = discover(public)
    public_paths = [Path(item["path"]) for item in public.report()["documents"]]
    for relative in {MANIFEST, POLICY, *public_paths}:
        target = root / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        copyfile(ROOT / relative, target)
    control = discover(KnowledgeIndex(root))
    assert baseline == control and control["status"] == "NEEDS_SCOPE"
    with (root / GATE).open("ab") as source:
        source.write(b"\nFictional changed-source control.\n")
    changed = discover(KnowledgeIndex(root))
    assert changed["status"] == "REVIEW_REQUIRED" and changed["frontier"] == ["reviewSources"]
    copyfile(ROOT / GATE, root / GATE)
    restored = discover(KnowledgeIndex(root))
    assert restored == baseline
    return {"control": control, "changed": changed, "restored": restored}


if __name__ == "__main__":
    with TemporaryDirectory() as directory:
        root = Path(directory)
        print(json.dumps({"feedback": feedback(root / "personal"), "methods": methods(root / "public")},
                         ensure_ascii=False, indent=2))
