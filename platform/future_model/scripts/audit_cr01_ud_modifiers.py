"""Count modifier arcs in pinned public train and development files."""
import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path

from audit_cr01_ud_coordination import HASHES, NOMINAL, PREDICATE, REVISION, split_sentences
from psychohistory.decision_syntax_zh import RADIUS


def audit(payload):
    totals = Counter()
    for _, tokens, _ in split_sentences(payload):
        markers = {head for form, _, head, _ in tokens.values() if form == "的"}
        present = set()
        for child, (_, tag, head, relation) in tokens.items():
            if not head or tokens[head][1] not in NOMINAL:
                continue
            if relation == "acl" and tag in PREDICATE:
                family = "clausal"
            elif relation == "nmod" and tag in NOMINAL:
                family = "nominal"
            else:
                continue
            present.add(family)
            totals[f"{family}_arcs"] += 1
            totals[f"{family}_within_radius"] += abs(child - head) <= RADIUS
            totals[f"{family}_child_has_dependent_de"] += child in markers
        totals.update(f"{family}_sentences" for family in present)
        totals["both_families_sentences"] += len(present) == 2
    return dict(totals)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source_dir", type=Path)
    path = parser.parse_args().source_dir
    source = {name: (path / name).read_bytes() for name in HASHES}
    if {name: sha256(data).hexdigest() for name, data in source.items()} != HASHES:
        raise ValueError("UD source digest differs from the pinned release")
    assert b"CC BY-SA 4.0" in source["README.md"]
    assert b"Attribution-ShareAlike" in source["LICENSE.txt"]
    print(json.dumps({
        "revision": REVISION, "sha256": HASHES, "license": "CC BY-SA 4.0", "radius": RADIUS,
        **{split: audit(source[f"zh_gsd-ud-{split}.conllu"]) for split in ("train", "dev")},
    }, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
