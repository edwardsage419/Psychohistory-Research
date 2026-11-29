"""Compare exact modifier proposals from two independent predicted paths."""
import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path

from audit_cr01_ud_coordination import HASHES, NOMINAL, PREDICATE, split_sentences
from diagnose_cr06_syntax_gates import CHAR_HASH, LATTICE_HASH, ROOT
from psychohistory.decision_syntax_characters import character_words, load_character_model
from psychohistory.decision_syntax_zh import rank_heads, segment

KINDS = ("acl", "nmod")


def proposals(text, words, weights):
    words = [(-1, -1, "ROOT"), *words]
    tags = tuple(word[2] for word in words)
    prediction = {kind: set() for kind in KINDS}
    for child, scores in enumerate(rank_heads(tags, weights), 1):
        if child + 1 >= len(words) or text[slice(*words[child + 1][:2])] != "的":
            continue
        if tags[child] not in PREDICATE | NOMINAL:
            continue
        head = min((index for index in scores if index > child and tags[index] in NOMINAL),
                   key=lambda index: (-scores[index], index), default=None)
        if head is not None:
            kind = "acl" if tags[child] in PREDICATE else "nmod"
            prediction[kind].add((words[child][:2], words[head][:2]))
    return prediction


def audit(payload, character, lattice):
    counts = {kind: Counter() for kind in KINDS}
    for _, tokens, _ in split_sentences(payload):
        text, spans = "", {}
        for index, (form, _, _, _) in tokens.items():
            spans[index] = (len(text), len(text) + len(form))
            text += form
        first = proposals(text, character_words(text, character), character["arcs"])
        second = proposals(text, segment(text, lattice), lattice["arcs"])
        for kind, eligible in (("acl", PREDICATE), ("nmod", NOMINAL)):
            gold = {(spans[child], spans[head]) for child, (_, tag, head, relation) in tokens.items()
                    if relation == kind and tag in eligible and head and tokens[head][1] in NOMINAL}
            count = counts[kind]
            count["gold"] += len(gold)
            left, right = first[kind], second[kind]
            for name, candidates in (("character", left), ("lattice", right),
                                     ("intersection", left & right), ("union", left | right)):
                count[f"{name}_proposals"] += len(candidates)
                count[f"{name}_exact"] += len(candidates & gold)
    return counts


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dev", type=Path)
    raw = parser.parse_args().dev.read_bytes()
    assert sha256(raw).hexdigest() == HASHES["zh_gsd-ud-dev.conllu"]
    lattice_raw = (ROOT / "models/v15_ud_zh.json").read_bytes()
    assert sha256(lattice_raw).hexdigest() == LATTICE_HASH
    character = load_character_model(ROOT / "models/v15_ud_characters.json.gz", CHAR_HASH)
    stats = audit(raw, character, json.loads(lattice_raw))
    print(json.dumps({"model_sha256": [CHAR_HASH, LATTICE_HASH], "scores": stats}, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
