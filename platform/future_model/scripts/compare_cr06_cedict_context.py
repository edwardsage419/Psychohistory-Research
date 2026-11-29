"""Compare context guards for source-anchored dictionary coordination candidates."""
import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import re

from audit_cr01_cedict_spans import ARCHIVE_HASH, FAMILIES, adjacent, load_cedict, span
from audit_cr01_ud_coordination import HASHES, NOMINAL, split_sentences
from diagnose_cr06_ranked_path_union import coordination
from diagnose_cr06_syntax_gates import CHAR_HASH, ROOT
from psychohistory.decision_syntax_characters import character_words, load_character_model


CLAUSE_END = re.compile(r"[，,。！？!?；;]")
COMPARE = re.compile(r"不一样|不同|不一致")
ARMS = ("adjacent", "exact_pos", "phrase_pos", "comparison_scope")


def public_rows(payload):
    for _, tokens, _ in split_sentences(payload):
        text, spans = "", {}
        for index, (form, _, _, _) in tokens.items():
            spans[index] = (len(text), len(text) + len(form))
            text += form
        nodes = {index: (tag, head) for index, (_, tag, head, _) in tokens.items()}
        markers = [index for index, (_, _, head, rel) in tokens.items()
                   if rel == "cc" and head and tokens[head][3] == "conj"]
        yield text, {(spans[marker], spans[child], spans[parent])
                     for kind, marker, child, parent in coordination(nodes, markers) if kind == "nominal"}


def author_rows():
    for cases in FAMILIES.values():
        for text, anchors in cases:
            yield text, {tuple(span(text, anchor) for anchor in anchors)} if anchors else set()


def compare(rows, dictionary, model):
    counts = {name: Counter() for name in ARMS}
    for text, gold in rows:
        words = character_words(text, model)
        tags = {(lo, hi): tag for lo, hi, tag in words}
        boundaries = {0, *(end for _, end, _ in words)}
        rightmost = {end: (lo, tag) for lo, end, tag in words}
        baseline = adjacent(text, dictionary, 2)
        exact_pos = set()
        phrase_pos = set()
        comparison_scope = set()
        for candidate in baseline:
            marker, child, head = candidate
            if tags.get(marker) == "CCONJ":
                if tags.get(child) in NOMINAL and tags.get(head) in NOMINAL:
                    exact_pos.add(candidate)
                if all(lo in boundaries and hi in rightmost and lo <= rightmost[hi][0]
                       and rightmost[hi][1] in NOMINAL for lo, hi in (child, head)):
                    phrase_pos.add(candidate)
            after = CLAUSE_END.split(text[child[1]:], maxsplit=1)[0]
            if not (head[0] and text[head[0] - 1] in "距离" and after.startswith("上")
                    and COMPARE.search(after)):
                comparison_scope.add(candidate)
        for name, values in zip(ARMS, (baseline, exact_pos, phrase_pos, comparison_scope), strict=True):
            counts[name].update(gold=len(gold), proposals=len(values), exact=len(values & gold),
                                false=len(values - gold), positive_sentences=bool(values))
    return counts


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("dev", type=Path)
    args = parser.parse_args()
    dev = args.dev.read_bytes()
    if sha256(dev).hexdigest() != HASHES["zh_gsd-ud-dev.conllu"]:
        raise ValueError("Public development digest mismatch")
    dictionary, _ = load_cedict(args.archive)
    model = load_character_model(ROOT / "models/v15_ud_characters.json.gz", CHAR_HASH)
    print(json.dumps({"dictionary_sha256": ARCHIVE_HASH, "model_sha256": CHAR_HASH,
                      "authored": compare(author_rows(), dictionary, model),
                      "public": compare(public_rows(dev), dictionary, model)}, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
