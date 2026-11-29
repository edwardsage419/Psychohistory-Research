"""Score typed modifier proposals without supplied target children."""
import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path

from audit_cr01_ud_coordination import HASHES, NOMINAL, PREDICATE, split_sentences
from diagnose_cr06_syntax_gates import CHAR_HASH, ROOT
from psychohistory.decision_syntax_characters import character_words, load_character_model
from psychohistory.decision_syntax_zh import rank_heads, rooted_heads


def sentence_proposals(payload, model):
    for identity, tokens, _ in split_sentences(payload):
        spans, text = {}, ""
        for index, (form, _, _, _) in tokens.items():
            spans[index] = (len(text), len(text) + len(form))
            text += form
        gold = {(spans[child], spans[head], relation)
                for child, (_, tag, head, relation) in tokens.items()
                if head and tokens[head][1] in NOMINAL
                and ((relation == "acl" and tag in PREDICATE) or (relation == "nmod" and tag in NOMINAL))}
        targets = {(child_span, kind) for child_span, _, kind in gold}
        proposals = []
        words = [(-1, -1, "ROOT"), *character_words(text, model)]
        rows = rank_heads(tuple(word[2] for word in words), model["arcs"])
        tree = rooted_heads(rows)
        de = {index for index, (start, end, _) in enumerate(words) if text[start:end] == "的"}
        de_parents = {tree[index - 1] for index in de}
        for child, row in enumerate(rows, 1):
            tag = words[child][2]
            if tag not in PREDICATE | NOMINAL:
                continue
            kind = "acl" if tag in PREDICATE else "nmod"
            head = min((index for index in row if index > child and words[index][2] in NOMINAL),
                       key=lambda index: (-row[index], index), default=None)
            if head is None:
                continue
            proposal = (words[child][:2], words[head][:2], kind)
            proposals.append((kind, proposal in gold, child + 1 in de, child in de_parents,
                              tag, words[head][2], head - child, (words[child][:2], kind) in targets))
        yield identity, gold, proposals


def evaluate(payload, model):
    gold_counts = Counter()
    scores = {name: {kind: Counter() for kind in ("acl", "nmod")}
              for name in ("pos", "adjacent_de", "tree_de")}
    for _, gold, proposals in sentence_proposals(payload, model):
        gold_counts.update(kind for _, _, kind in gold)
        for kind, exact, adjacent, tree, *_ in proposals:
            for name, accepted in (("pos", True), ("adjacent_de", adjacent), ("tree_de", tree)):
                if accepted:
                    scores[name][kind]["proposals"] += 1
                    scores[name][kind]["exact"] += exact
    return {"gold": gold_counts, "scores": scores}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dev", type=Path)
    raw = parser.parse_args().dev.read_bytes()
    digest = sha256(raw).hexdigest()
    assert digest == HASHES["zh_gsd-ud-dev.conllu"]
    model = load_character_model(ROOT / "models/v15_ud_characters.json.gz", CHAR_HASH)
    print(json.dumps({"dev_sha256": digest, "model_sha256": CHAR_HASH, **evaluate(raw, model)},
                     sort_keys=True, indent=2))


if __name__ == "__main__":
    main()
