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


def sentence_proposals(payload, model, *, top_k=1, with_path=False, segmenter=character_words):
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
        bindings = [] if with_path else None
        words = [(-1, -1, "ROOT"), *segmenter(text, model)]
        rows = rank_heads(tuple(word[2] for word in words), model["arcs"])
        tree = rooted_heads(rows)
        de = {index for index, (start, end, _) in enumerate(words) if text[start:end] == "的"}
        de_parents = {tree[index - 1] for index in de}
        for child, row in enumerate(rows, 1):
            tag = words[child][2]
            if tag not in PREDICATE | NOMINAL:
                continue
            kind = "acl" if tag in PREDICATE else "nmod"
            candidates = (index for index in row if index > child and words[index][2] in NOMINAL)
            heads = sorted(candidates, key=lambda index: (-row[index], index))[:top_k]
            for rank, head in enumerate(heads, 1):
                proposal = (words[child][:2], words[head][:2], kind)
                proposals.append((kind, proposal in gold, child + 1 in de, child in de_parents,
                                  tag, words[head][2], head - child, (words[child][:2], kind) in targets, rank))
                if bindings is not None:
                    bindings.append((child, head))
        if bindings is None:
            yield identity, gold, proposals
        else:
            edges = {(spans[child], spans[head] if head else (-1, -1))
                     for child, (_, _, head, _) in tokens.items() if not head or head in spans}
            yield identity, gold, proposals, {"words": words, "heads": tree, "bindings": bindings, "gold_edges": edges}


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


def evaluate_shortlists(payload, model):
    limits = (1, 3, 5)
    gold_counts = Counter()
    scores = {limit: {kind: Counter() for kind in ("acl", "nmod")} for limit in limits}
    for _, gold, proposals in sentence_proposals(payload, model, top_k=max(limits)):
        gold_counts.update(kind for _, _, kind in gold)
        for kind, exact, adjacent, _, _, _, _, target_child, rank in proposals:
            for limit in limits:
                if rank <= limit:
                    scores[limit][kind].update(
                        proposals=1, exact=exact, wrong_head=target_child and not exact,
                        other_child=not target_child, adjacent=adjacent, adjacent_exact=adjacent and exact,
                    )
    return {"gold": gold_counts, "scores": scores}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dev", type=Path)
    parser.add_argument("--shortlists", action="store_true")
    args = parser.parse_args()
    raw = args.dev.read_bytes()
    digest = sha256(raw).hexdigest()
    assert digest == HASHES["zh_gsd-ud-dev.conllu"]
    model = load_character_model(ROOT / "models/v15_ud_characters.json.gz", CHAR_HASH)
    evaluate_mode = evaluate_shortlists if args.shortlists else evaluate
    print(json.dumps({"dev_sha256": digest, "model_sha256": CHAR_HASH, **evaluate_mode(raw, model)},
                     sort_keys=True, indent=2))


if __name__ == "__main__":
    main()
