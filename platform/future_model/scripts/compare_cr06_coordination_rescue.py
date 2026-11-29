"""Score conservative coordination rescue on pinned public development input."""
import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path

from audit_cr01_ud_coordination import HASHES, NOMINAL, PREDICATE, split_sentences
from diagnose_cr06_ranked_path_union import coordination, predicted_coordination
from diagnose_cr06_syntax_gates import CHAR_HASH, LATTICE_HASH, ROOT
from psychohistory.decision_syntax_characters import character_words, load_character_model
from psychohistory.decision_syntax_zh import segment


KINDS = {"predicate": PREDICATE, "nominal": NOMINAL}


def rescue(words, baseline, scores, width):
    already_linked = {item[1] for item in baseline}
    ranked = [sorted(options, key=lambda index: (-options[index], index))[:width] for options in scores]
    additions = set()
    for marker, word in enumerate(words, 1):
        if word[2] != "CCONJ" or word[:2] in already_linked:
            continue
        options = []
        for child_rank, child in enumerate(ranked[marker - 1]):
            if child <= marker:
                continue
            for head_rank, head in enumerate(ranked[child - 1]):
                if not 0 < head < marker or any(token[2] == "PUNCT" for token in words[head:child - 1]):
                    continue
                for kind, tags in KINDS.items():
                    if words[child - 1][2] in tags and words[head - 1][2] in tags:
                        rank = (child_rank + head_rank, child_rank, head_rank, child - head)
                        item = (kind, word[:2], words[child - 1][:2], words[head - 1][:2])
                        options.append((rank, item))
        if options:
            additions.add(min(options)[1])
    return baseline | additions


def measure(payload, character, lattice):
    counts = {kind: Counter() for kind in KINDS}
    for _, tokens, _ in split_sentences(payload):
        text, spans = "", {}
        for index, (form, _, _, _) in tokens.items():
            spans[index] = (len(text), len(text) + len(form))
            text += form
        nodes = {i: (tag, head) for i, (_, tag, head, _) in tokens.items()}
        markers = [i for i, (_, _, head, relation) in tokens.items()
                   if relation == "cc" and head and tokens[head][3] == "conj"]
        gold = {(kind, spans[marker], spans[child], spans[parent])
                for kind, marker, child, parent in coordination(nodes, markers)}
        char_words = character_words(text, character)
        char, (_, scores) = predicted_coordination(char_words, character["arcs"])
        other, _ = predicted_coordination(segment(text, lattice), lattice["arcs"])
        arms = {"character_tree": char, "path_union": char | other}
        for width in (1, 3, 5):
            arms[f"rescue_{width}"] = rescue(char_words, char, scores, width)
        for kind, count in counts.items():
            count["gold"] += sum(item[0] == kind for item in gold)
            for arm, predictions in arms.items():
                selected = {item for item in predictions if item[0] == kind}
                count[f"{arm}_proposed"] += len(selected)
                count[f"{arm}_exact"] += len(selected & gold)
    return counts


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dev", type=Path)
    args = parser.parse_args()
    raw = args.dev.read_bytes()
    if sha256(raw).hexdigest() != HASHES["zh_gsd-ud-dev.conllu"]:
        raise ValueError("Public development input does not match pinned digest")
    character = load_character_model(ROOT / "models/v15_ud_characters.json.gz", CHAR_HASH)
    lattice_raw = (ROOT / "models/v15_ud_zh.json").read_bytes()
    if sha256(lattice_raw).hexdigest() != LATTICE_HASH:
        raise ValueError("Lattice model does not match pinned digest")
    print(json.dumps(measure(raw, character, json.loads(lattice_raw)), indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
