"""Measure bounded nonadjacent dictionary proposals without modifying a model."""
import argparse
from collections import Counter, defaultdict
from hashlib import sha256
import json
from pathlib import Path

from audit_cr01_cedict_spans import ARCHIVE_HASH, HEADWORD, adjacent, load_cedict_forms
from audit_cr01_ud_coordination import HASHES, NOMINAL
from audit_cr06_cedict_script_coverage import learned_markers
from compare_cr06_cedict_context import author_rows, public_rows
from diagnose_cr06_syntax_gates import CHAR_HASH, ROOT
from psychohistory.decision_syntax_characters import character_words, load_character_model


def proposals(text, words, markers, gap_limit):
    rows = set()
    for match in markers.finditer(text):
        start, end = match.span()
        for left_gap in range(min(gap_limit, start) + 1):
            left_end = start - left_gap
            if left_gap and not HEADWORD.fullmatch(text[left_end:start]):
                break
            heads = [(left_end - width, left_end) for width in range(2, min(8, left_end) + 1)
                     if text[left_end - width:left_end] in words]
            for right_gap in range(min(gap_limit - left_gap, len(text) - end) + 1):
                right_start = end + right_gap
                if right_gap and not HEADWORD.fullmatch(text[end:right_start]):
                    break
                children = [(right_start, right_start + width)
                            for width in range(2, min(8, len(text) - right_start) + 1)
                            if text[right_start:right_start + width] in words]
                rows.update((match.span(), child, head) for head in heads for child in children)
    return rows


def gap(candidate):
    marker, child, head = candidate
    return marker[0] - head[1] + child[0] - marker[1]


def phrase_proposals(tokens, choices):
    tags = {(lo, hi): tag for lo, hi, tag in tokens}
    boundaries = {0, *(end for _, end, _ in tokens)}
    rightmost = {end: (lo, tag) for lo, end, tag in tokens}
    return {item for item in choices if tags.get(item[0]) == "CCONJ"
            and all(lo in boundaries and hi in rightmost and lo <= rightmost[hi][0]
                    and rightmost[hi][1] in NOMINAL for lo, hi in item[1:])}


def measure(rows, dictionary, markers, model):
    counts = defaultdict(Counter)
    for text, gold in rows:
        tokens = character_words(text, model)
        baseline = adjacent(text, dictionary, 2, markers=markers)
        extended = proposals(text, dictionary, markers, 4)
        if {item for item in extended if gap(item) == 0} != baseline:
            raise ValueError("Zero-gap proposals do not reproduce the baseline")
        arms = {"adjacent": baseline}
        for limit in (1, 2, 4):
            arms[f"gap_{limit}"] = {item for item in extended if gap(item) <= limit}
        typed = phrase_proposals(tokens, arms["gap_2"])
        by_marker = defaultdict(list)
        for item in typed:
            by_marker[item[0]].append(item)
        arms["adjacent_typed"] = typed & baseline
        arms["gap_2_typed"] = typed
        arms["gap_2_typed_nearest"] = {min(items, key=lambda item: (gap(item), item)) for items in by_marker.values()}
        for name, items in arms.items():
            added = items - baseline
            counts[name].update(gold=len(gold), exact=len(items & gold), false=len(items - gold),
                                added_exact=len(added & gold), added_false=len(added - gold))
    return counts


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("source", type=Path)
    args = parser.parse_args()
    corpora = {split: (args.source / f"zh_gsd-ud-{split}.conllu").read_bytes() for split in ("train", "dev")}
    if any(sha256(raw).hexdigest() != HASHES[f"zh_gsd-ud-{split}.conllu"] for split, raw in corpora.items()):
        raise ValueError("Public input digest mismatch")
    forms, _ = load_cedict_forms(args.archive)
    dictionary = forms["simplified"] | forms["traditional"]
    markers = learned_markers(public_rows(corpora["train"]))
    model = load_character_model(ROOT / "models/v15_ud_characters.json.gz", CHAR_HASH)
    print(json.dumps({"dictionary_sha256": ARCHIVE_HASH, "model_sha256": CHAR_HASH,
                      "public": measure(public_rows(corpora["dev"]), dictionary, markers, model),
                      "authored": measure(author_rows(), dictionary, markers, model)},
                     indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
