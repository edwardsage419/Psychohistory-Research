"""Audit modifier head recall through predicted span, tag, window and ranking stages."""
import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path

from audit_cr01_ud_coordination import HASHES, NOMINAL, PREDICATE, split_sentences
from diagnose_cr06_syntax_gates import CHAR_HASH, LATTICE_HASH, ROOT
from psychohistory.decision_syntax_characters import character_words, load_character_model
from psychohistory.decision_syntax_zh import rank_heads, segment


def evaluate(payload, tokenize, weights):
    counts = {"acl": Counter(), "nmod": Counter()}
    for _, tokens, _ in split_sentences(payload):
        spans, text = {}, ""
        for index, (form, _, _, _) in tokens.items():
            spans[index] = (len(text), len(text) + len(form))
            text += form
        words = tokenize(text)
        aligned = {(start, end): index for index, (start, end, _) in enumerate(words, 1)}
        tags = ("ROOT", *(tag for _, _, tag in words))
        rows = rank_heads(tags, weights)
        for child, (_, tag, head, relation) in tokens.items():
            if relation not in counts or not head or tokens[head][1] not in NOMINAL:
                continue
            eligible = PREDICATE if relation == "acl" else NOMINAL
            if tag not in eligible:
                continue
            count = counts[relation]
            count["total"] += 1
            left, right = aligned.get(spans[child]), aligned.get(spans[head])
            if left is None or right is None:
                continue
            count["both_spans"] += 1
            if tags[left] not in eligible or tags[right] not in NOMINAL:
                continue
            count["both_pos_eligible"] += 1
            row = rows[left - 1]
            if right not in row:
                continue
            count["reachable"] += 1
            local = min(row, key=lambda index: (-row[index], index))
            count["unfiltered_top1"] += local == right
            if right <= left:
                continue
            count["right_reachable"] += 1
            candidates = (index for index in row if index > left and tags[index] in NOMINAL)
            choice = min(candidates, key=lambda index: (-row[index], index))
            count["right_nominal_top1"] += choice == right
    return counts


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dev", type=Path)
    payload = parser.parse_args().dev.read_bytes()
    digest = sha256(payload).hexdigest()
    assert digest == HASHES["zh_gsd-ud-dev.conllu"]
    raw = (ROOT / "models/v15_ud_zh.json").read_bytes()
    assert sha256(raw).hexdigest() == LATTICE_HASH
    lattice = json.loads(raw)
    character = load_character_model(ROOT / "models/v15_ud_characters.json.gz", CHAR_HASH)
    print(json.dumps({"dev_sha256": digest, "model_sha256": [LATTICE_HASH, CHAR_HASH],
                      "lattice": evaluate(payload, lambda text: segment(text, lattice), lattice["arcs"]),
                      "character": evaluate(payload, lambda text: character_words(text, character),
                                            character["arcs"])}, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
