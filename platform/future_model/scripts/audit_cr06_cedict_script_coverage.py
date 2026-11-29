"""Decompose public coordination coverage by dictionary script and marker inventory."""
import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import re

from audit_cr01_cedict_spans import ARCHIVE_HASH, MARKERS, adjacent, load_cedict_forms
from audit_cr01_ud_coordination import HASHES
from compare_cr06_cedict_context import public_rows


def learned_markers(rows):
    counts = Counter(text[slice(*marker)] for text, gold in rows for marker, _, _ in gold)
    forms = sorted((form for form, count in counts.items() if count >= 2), key=lambda form: (-len(form), form))
    return re.compile("|".join(map(re.escape, forms)))


def audit(rows, words, markers):
    totals = Counter()
    for text, gold in rows:
        marker_positions = {match.span() for match in markers.finditer(text)}
        proposed = adjacent(text, words, 2, markers=markers)
        totals.update(gold=len(gold), proposed=len(proposed), exact=len(proposed & gold))
        for marker, child, head in gold:
            endpoints = [text[slice(*item)] for item in (child, head)]
            has_words = all(item in words for item in endpoints)
            has_length = all(len(word) >= 2 for word in endpoints)
            has_marker = marker in marker_positions
            is_adjacent = head[1] == marker[0] and marker[1] == child[0]
            totals.update(
                words=has_words, min_length=has_length, marker=has_marker, adjacency=is_adjacent,
                words_and_length=has_words and has_length,
                words_length_marker=has_words and has_length and has_marker,
                words_length_marker_adjacency=has_words and has_length and has_marker and is_adjacent,
            )
    if totals["exact"] != totals["words_length_marker_adjacency"]:
        raise ValueError("Staged coverage and exact proposals disagree")
    return totals


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("source", type=Path)
    args = parser.parse_args()
    corpora = {split: (args.source / f"zh_gsd-ud-{split}.conllu").read_bytes() for split in ("train", "dev")}
    if any(sha256(raw).hexdigest() != HASHES[f"zh_gsd-ud-{split}.conllu"] for split, raw in corpora.items()):
        raise ValueError("Public input digest mismatch")
    forms, _ = load_cedict_forms(args.archive)
    forms["union"] = forms["simplified"] | forms["traditional"]
    development = list(public_rows(corpora["dev"]))
    expanded = learned_markers(public_rows(corpora["train"]))
    output = {key: {"headwords": len(words), "fixed_markers": audit(development, words, MARKERS),
                    "training_markers": audit(development, words, expanded)}
              for key, words in forms.items()}
    print(json.dumps({"archive_sha256": ARCHIVE_HASH, "source_sha256": {
        split: HASHES[f"zh_gsd-ud-{split}.conllu"] for split in corpora},
        "expanded_inventory": expanded.pattern.split("|"), "scores": output}, ensure_ascii=False,
        sort_keys=True, indent=2))


if __name__ == "__main__":
    main()
