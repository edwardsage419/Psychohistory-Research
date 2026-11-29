"""Reproduce public morphology counts and compare open word coverage."""
import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path

from compare_cr06_decision_coordination_transfer import FAMILIES
from diagnose_cr06_decision_lattice import trace
from diagnose_cr06_syntax_gates import CHAR_HASH, LATTICE_HASH, ROOT
from psychohistory.decision_syntax_characters import load_character_model
from train_v15_ud import HASHES, evaluate, fit_morphology, word_annotations


def authored(character, lattice):
    totals = Counter()
    missing = Counter()
    for cases in FAMILIES.values():
        for text, anchors in cases:
            row = trace(text, anchors, character, lattice)
            totals.update(row["counts"])
            if anchors:
                options = row["tags"]["lattice_options"]
                totals["nominal_slots"] += 2
                totals["available_nominal_slots"] += sum(bool(tags) for tags in options[1:])
                for word, tags in zip(anchors[1:], options[1:], strict=True):
                    if not tags:
                        missing[word] += 1
    return {"scores": totals, "missing_nominal_slots": missing}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    args = parser.parse_args()
    files = {name: (args.source / name).read_bytes() for name in HASHES}
    if {name: sha256(payload).hexdigest() for name, payload in files.items()} != HASHES:
        raise ValueError("Pinned public input digest mismatch")
    raw_lattice = (ROOT / "models/v15_ud_zh.json").read_bytes()
    if sha256(raw_lattice).hexdigest() != LATTICE_HASH:
        raise ValueError("Pinned lattice model digest mismatch")
    character = load_character_model(ROOT / "models/v15_ud_characters.json.gz", CHAR_HASH)
    lattice = json.loads(raw_lattice)
    training, development = (word_annotations(files[f"zh_gsd-ud-{split}.conllu"].decode())
                             for split in ("train", "dev"))
    morphology = fit_morphology(training)
    arms = {"closed": lattice}
    for name, offset in (("strict_open", -12.0), ("open", -10.0)):
        arms[name] = {**lattice, "morphology": {**morphology, "offset": {"2": offset, "3": offset - 1.5}}}
    result = {name: {"public": evaluate(model, development)["lattice"],
                     "authored": authored(character, model)} for name, model in arms.items()}
    print(json.dumps({"morphology_sha256": sha256(json.dumps(morphology, sort_keys=True).encode()).hexdigest(),
                      "source_sha256": HASHES, "lattice_sha256": LATTICE_HASH, "results": result},
                     ensure_ascii=False, sort_keys=True, indent=2))


if __name__ == "__main__":
    main()
