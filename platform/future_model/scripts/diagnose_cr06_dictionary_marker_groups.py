"""Separate false marker groups from absent nominal endpoint candidates."""
import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path

from audit_cr01_cedict_spans import ARCHIVE_HASH, load_cedict_forms
from audit_cr01_ud_coordination import HASHES, PREDICATE, split_sentences
from audit_cr06_cedict_script_coverage import learned_markers
from compare_cr06_cedict_context import author_rows, public_rows
from compare_cr06_cedict_offsets import phrase_proposals, proposals
from diagnose_cr06_syntax_gates import CHAR_HASH, ROOT
from psychohistory.decision_syntax_characters import character_words, load_character_model


def public_annotations(payload):
    for (text, gold), (_, tokens, _) in zip(public_rows(payload), split_sentences(payload), strict=True):
        annotations = {}
        cursor = 0
        for word, tag, child, relation in tokens.values():
            end = cursor + len(word)
            label = f"{tag}/{relation}"
            if relation == "cc" and child:
                child_tag, parent = tokens[child][1:3]
                label = ("predicate_coordination" if parent and tokens[child][3] == "conj" and child_tag in PREDICATE
                         and tokens[parent][1] in PREDICATE else "other_coordination")
            annotations[cursor, end] = label
            cursor = end
        if cursor != len(text):
            raise ValueError("Public sentence spans do not align")
        yield text, gold, annotations


def gold_status(text, item, marker_positions, dictionary, candidates, typed, tags):
    marker, child, head = item
    if marker not in marker_positions:
        return "marker_inventory"
    if any(hi - lo < 2 for lo, hi in (child, head)):
        return "short_endpoint"
    if any(text[lo:hi] not in dictionary for lo, hi in (child, head)):
        return "missing_headword"
    if item not in candidates:
        return "offset_or_order"
    if item in typed:
        return "available"
    return "marker_pos" if tags.get(marker) != "CCONJ" else "endpoint_boundary_or_pos"


def analyze(dataset, dictionary, markers, model):
    groups, absent_labels, gold_stages, included_without_pair = (Counter() for _ in range(4))
    for text, gold, annotations in dataset:
        tokens = character_words(text, model)
        tags = {(lo, hi): tag for lo, hi, tag in tokens}
        candidates = proposals(text, dictionary, markers, 2)
        typed = phrase_proposals(tokens, candidates)
        group_markers = {item[0] for item in typed}
        gold_markers = {item[0] for item in gold}
        possible = {item[0] for item in typed & gold}
        marker_positions = {match.span() for match in markers.finditer(text)}
        groups.update(
            proposed=len(group_markers), exact_candidate=len(possible),
            no_gold_marker=len(group_markers - gold_markers),
            gold_marker_no_pair=len((gold_markers & group_markers) - possible),
        )
        for marker in group_markers - gold_markers:
            category = annotations.get(marker) if annotations is not None else None
            if annotations is None:
                label = "no_author_nominal_marker"
            elif category is None:
                label = "span_mismatch"
            else:
                label = category
            absent_labels[label] += 1
        for item in gold:
            status = gold_status(text, item, marker_positions, dictionary, candidates, typed, tags)
            gold_stages[status] += 1
            if item[0] in group_markers - possible:
                included_without_pair[status] += 1
    return {"groups": groups, "no_gold_marker_annotations": absent_labels,
            "gold_stages": gold_stages, "present_marker_missing_gold": included_without_pair}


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
    output = {"public": analyze(public_annotations(corpora["dev"]), dictionary, markers, model),
              "authored": analyze(((text, gold, None) for text, gold in author_rows()), dictionary, markers, model),
              "model_sha256": CHAR_HASH, "dictionary_sha256": ARCHIVE_HASH}
    print(json.dumps(output, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
