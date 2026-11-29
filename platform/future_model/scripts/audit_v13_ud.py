"""Measure head-generation coverage using only pinned UD annotation columns."""
import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import re


FILES = {
    "README.md": "dd74b1b70a6daa0ab3c7d6e53d2048aec1610c55071135ed619734e37500e463",
    "LICENSE.txt": "b3d1b0f4c6ae151f7eb78738f46ebd5ee140f8a7f76501ba26af123140d35ae7",
    "en_ewt-ud-train.conllu": "6fe5692f2e02198262483daba0626efe346dd19f0ce6c3ee7728b08af9b90a9c",
    "en_ewt-ud-dev.conllu": "de507882611c54f19934f9a65d654b37f55a5c315da1794b9f13348b28b39c12",
}
COMMIT = "c5baffde1e106bcd828c520109eb905bfc3ac06f"


def audit(content):
    summary, groups, relations = Counter(), set(), Counter()
    for sentence in content.decode("utf-8").strip().split("\n\n"):
        identity = re.search(r"^# sent_id = (.+)-[0-9]+\s*$", sentence, re.MULTILINE)
        if not identity:
            raise ValueError("Missing source document ID")
        groups.add(identity[1])
        summary["sentences"] += 1
        for row in sentence.splitlines():
            if row.startswith("#"):
                continue
            columns = row.split("\t")
            if not columns[0].isdecimal():
                continue
            ident, head, relation = int(columns[0]), int(columns[6]), columns[7].split(":")[0]
            summary["words"] += 1
            relations[relation] += 1
            if head == 0:
                summary["root"] += 1
            else:
                summary["heads_non_root"] += 1
                for radius in (1, 2, 4, 8):
                    summary[f"head_within_{radius}"] += abs(head - ident) <= radius
    return {"groups": len(groups), **summary, "relation_counts": dict(relations)}, groups


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    args = parser.parse_args()
    data = {}
    for name, pin in FILES.items():
        blob = (args.source / name).read_bytes()
        if sha256(blob).hexdigest() != pin:
            raise ValueError(f"Pinned source mismatch for {name}")
        data[name] = blob
    train, train_groups = audit(data["en_ewt-ud-train.conllu"])
    dev, dev_groups = audit(data["en_ewt-ud-dev.conllu"])
    print(json.dumps({
        "revision": COMMIT, "sha256": FILES, "bytes": {name: len(blob) for name, blob in data.items()},
        "license": "CC BY-SA 4.0 for UD English Web Treebank annotations and database rights",
        "annotation_attribution": "© 2013–2021 The Board of Trustees of the Leland Stanford Junior University",
        "train_fitting": False, "validation_only": True, "train": train, "dev": dev,
        "shared_document_ids": len(train_groups & dev_groups),
    }, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
