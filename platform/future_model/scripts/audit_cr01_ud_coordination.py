"""Audit licensed public GSD v2.17 structural supervision without exporting text."""
import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
from unicodedata import normalize

from train_v14_ud import HASHES, REVISION

PREDICATE = {"VERB", "ADJ", "AUX"}
NOMINAL = {"NOUN", "PROPN", "PRON"}


def split_sentences(payload):
    for block in payload.decode("utf-8").strip().split("\n\n"):
        lines = block.splitlines()
        [identity] = [line.removeprefix("# sent_id = ") for line in lines if line.startswith("# sent_id = ")]
        tokens = {}
        for line in lines:
            if line.startswith("#"):
                continue
            fields = line.split("\t")
            if fields[0].isdecimal():
                tokens[int(fields[0])] = (fields[1], fields[3], int(fields[6]), fields[7].split(":")[0])
        assert list(tokens) == list(range(1, 1 + len(tokens)))
        assert all(head == 0 or head in tokens for _, _, head, _ in tokens.values())
        yield identity, tokens, any(line.startswith("# newdoc") for line in lines)


def audit(payload):
    identities, fingerprints = set(), set()
    families = Counter()
    with_document = 0
    total_tokens = 0
    for identity, tokens, document in split_sentences(payload):
        assert identity not in identities
        identities.add(identity)
        with_document += document
        total_tokens += len(tokens)
        forms = normalize("NFC", "".join(form for form, *_ in tokens.values()))
        fingerprints.add(sha256(forms.encode()).digest())
        explicit_cc = {head for _, _, head, relation in tokens.values() if relation == "cc"}
        present = Counter()
        for index, (_, tag, head, relation) in tokens.items():
            if not head:
                continue
            head_tag = tokens[head][1]
            if relation == "conj" and index in explicit_cc:
                if tag in PREDICATE and head_tag in PREDICATE:
                    present["predicate_coordination"] += 1
                if tag in NOMINAL and head_tag in NOMINAL:
                    present["nominal_coordination"] += 1
            elif relation == "acl" and tag in PREDICATE and head_tag in NOMINAL:
                present["embedded_nominal_predicate"] += 1
        for family, count in present.items():
            families[family + "_arcs"] += count
            families[family + "_sentences"] += 1
        if len(present) > 1:
            families["multiple_family_sentences"] += 1
    return identities, fingerprints, {"sentences": len(identities), "tokens": total_tokens,
                                      "unique_normalized_forms": len(fingerprints),
                                      "newdoc_markers": with_document, "families": dict(families)}


def run(source_dir):
    source = {name: (source_dir / name).read_bytes() for name in HASHES}
    if {name: sha256(data).hexdigest() for name, data in source.items()} != HASHES:
        raise ValueError("UD source digest differs from the pinned release")
    license_data = source["LICENSE.txt"].decode("utf-8")
    readme = source["README.md"].decode("utf-8")
    assert "CC BY-SA 4.0" in readme and "Attribution-ShareAlike" in license_data
    train_ids, train_forms, train = audit(source["zh_gsd-ud-train.conllu"])
    dev_ids, dev_forms, dev = audit(source["zh_gsd-ud-dev.conllu"])
    return {"revision": REVISION, "sha256": HASHES, "license": "CC BY-SA 4.0", "train": train, "dev": dev,
            "cross_split": {"shared_ids": len(train_ids & dev_ids),
                            "shared_normalized_forms": len(train_forms & dev_forms)}}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source_dir", type=Path)
    args = parser.parse_args()
    print(json.dumps(run(args.source_dir), sort_keys=True, indent=2))
