"""Test predicate evidence as a guard for nominal dictionary proposals."""
import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path

from audit_cr01_cedict_spans import ARCHIVE_HASH, load_cedict_forms
from audit_cr01_ud_coordination import HASHES, PREDICATE
from audit_cr06_cedict_script_coverage import learned_markers
from compare_cr06_cedict_context import author_rows, public_rows
from compare_cr06_cedict_offsets import phrase_proposals, proposals
from diagnose_cr06_dictionary_marker_groups import public_annotations
from diagnose_cr06_ranked_path_union import predicted_coordination
from diagnose_cr06_syntax_gates import CHAR_HASH, LATTICE_HASH, ROOT
from psychohistory.decision_syntax_characters import character_words, load_character_model
from psychohistory.decision_syntax_zh import segment


def predicate_markers(edges):
    return {marker for kind, marker, _, _ in edges if kind == "predicate"}


def neighboring_predicates(words):
    markers = set()
    for index, (start, end, tag) in enumerate(words):
        if tag != "CCONJ":
            continue
        left = words[max(0, index - 2):index]
        right = words[index + 1:index + 3]
        if (any(item[2] in PREDICATE for item in left) and any(item[2] in PREDICATE for item in right)
                and all(item[2] != "PUNCT" for item in (*left, *right))):
            markers.add((start, end))
    return markers


def measure(rows, dictionary, markers, character, lattice):
    counts = {}
    for text, gold, annotations in rows:
        char = character_words(text, character)
        typed = phrase_proposals(char, proposals(text, dictionary, markers, 2))
        if not typed:
            continue
        groups = {marker for marker, _, _ in typed}
        gold_groups = {marker for marker, _, _ in gold}
        correct_pairs = {marker for marker, _, _ in typed & gold}
        char_edges, _ = predicted_coordination(char, character["arcs"])
        lattice_edges, _ = predicted_coordination(segment(text, lattice), lattice["arcs"])
        first = predicate_markers(char_edges)
        second = predicate_markers(lattice_edges)
        arms = {"baseline": set(), "character_tree": first, "lattice_tree": second,
                "either_tree": first | second, "both_trees": first & second,
                "neighboring_predicates": neighboring_predicates(char)}
        for name, matched in arms.items():
            blocked = groups & matched
            count = counts.setdefault(name, Counter())
            count.update(proposed=len(groups - blocked), exact_available=len(correct_pairs - blocked),
                         blocked_groups=len(blocked), blocked_gold_markers=len(blocked & gold_groups),
                         blocked_without_gold=len(blocked - gold_groups),
                         blocked_predicate_gold=sum(annotations.get(marker) == "predicate_coordination"
                                                    for marker in blocked - gold_groups))
    return counts


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("source", type=Path)
    args = parser.parse_args()
    data = {split: (args.source / f"zh_gsd-ud-{split}.conllu").read_bytes() for split in ("train", "dev")}
    if any(sha256(text).hexdigest() != HASHES[f"zh_gsd-ud-{split}.conllu"] for split, text in data.items()):
        raise ValueError("Public input digest mismatch")
    forms, _ = load_cedict_forms(args.archive)
    dictionary = forms["simplified"] | forms["traditional"]
    markers = learned_markers(public_rows(data["train"]))
    character = load_character_model(ROOT / "models/v15_ud_characters.json.gz", CHAR_HASH)
    raw = (ROOT / "models/v15_ud_zh.json").read_bytes()
    if sha256(raw).hexdigest() != LATTICE_HASH:
        raise ValueError("Lattice model digest mismatch")
    lattice = json.loads(raw)
    print(json.dumps({"dictionary_sha256": ARCHIVE_HASH, "model_sha256": [CHAR_HASH, LATTICE_HASH],
                      "public": measure(public_annotations(data["dev"]), dictionary, markers, character, lattice),
                      "author": measure(((text, gold, {}) for text, gold in author_rows()),
                                        dictionary, markers, character, lattice)}, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
