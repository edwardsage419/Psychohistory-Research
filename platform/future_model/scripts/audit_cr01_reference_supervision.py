"""Inventory explicit supervision in the pinned public development inputs."""

from collections import Counter
import hashlib
import json
from pathlib import Path

from evaluate_v07_public import CORPORA, HARD, load_corpus
from train_v15_sequence import MARK_ROLES, annotated


def audit_public(path, blob):
    episodes = load_corpus(path, blob)
    counts = Counter()
    operations = Counter()
    roles = Counter()
    for episode in episodes:
        previous = {}
        for index, turn in enumerate(episode["turns"]):
            counts["turns"] += 1
            proposal = "proposal" in turn
            claims = turn["proposal"]["claims"] if proposal else turn["claims"]
            current = {}
            for position, claim in enumerate(claims, 1):
                counts["annotations"] += 1
                role = claim["role"] if proposal else claim["kind"]
                roles[role] += 1
                counts["hard_labels"] += role in HARD
                if proposal:
                    identity = f"{episode['id']}.{index + 1}.{position}"
                    target = claim["ref"]
                    operation = claim["op"]
                else:
                    identity = f"{episode['id']}:t{index}:{claim['field']}"
                    target = claim.get("supersedes")
                    operation = claim.get("operation")
                current.setdefault(identity, []).append(claim)
                if target is None:
                    continue
                operations[operation] += 1
                matches = previous.get(target, [])
                if len(matches) == 1:
                    counts["unique_earlier_targets"] += 1
                    if proposal:
                        old = matches[0]
                        counts["same_role_and_actor"] += (
                            old["role"] == role and old["actor"] == claim["actor"]
                        )
                counts["conditional_edits"] += claim.get("modality") == "conditional"
            previous.update(current)
    return {"blob": blob, "episodes": len(episodes), **counts,
            "link_operations": operations, "roles": roles}


def audit_author(path):
    rows = annotated(path)
    return {
        "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
        "rows": len(rows),
        "families": sorted({family for family, _, _, _, _ in rows}),
        "reference_spans": sum(tags.count("B:" + MARK_ROLES["F"]) for _, _, _, tags, _ in rows),
        "revision_relations": sum(label == "revision" for _, _, _, _, targets in rows
                                  for label, _ in targets),
        "target_columns": 0,
    }


if __name__ == "__main__":
    data = Path(__file__).resolve().parents[1] / "data"
    print(json.dumps({
        "public": {path: audit_public(path, blob) for path, blob in CORPORA},
        "author": {path.name: audit_author(path) for path in sorted(data.glob("cr01_sequence_*.tsv"))},
    }, sort_keys=True, indent=2))
