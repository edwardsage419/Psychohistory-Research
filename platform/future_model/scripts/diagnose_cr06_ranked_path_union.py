"""Compare exact modifier proposals from two independent predicted paths."""
import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path

from audit_cr01_ud_coordination import HASHES, NOMINAL, PREDICATE, split_sentences
from diagnose_cr06_syntax_gates import CHAR_HASH, LATTICE_HASH, ROOT
from psychohistory.decision_syntax_characters import character_words, load_character_model
from psychohistory.decision_syntax_zh import rank_heads, rooted_heads, segment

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


def coordination(nodes, markers):
    result = set()
    for marker in markers:
        _, child = nodes[marker]
        if not child:
            continue
        child_tag, parent = nodes[child]
        if not parent:
            continue
        parent_tag, _ = nodes[parent]
        for name, choices in (("predicate", PREDICATE), ("nominal", NOMINAL)):
            if child_tag in choices and parent_tag in choices:
                result.add((name, marker, child, parent))
    return result


def predicted_coordination(words, weights):
    tags = ("ROOT", *(word[2] for word in words))
    scores = rank_heads(tags, weights)
    heads = rooted_heads(scores)
    spans = {index: word[:2] for index, word in enumerate(words, 1)}
    nodes = {index: (tag, head) for index, (tag, head) in enumerate(zip(tags[1:], heads, strict=True), 1)}
    proposals = {(name, spans[marker], spans[child], spans[parent])
                 for name, marker, child, parent in coordination(nodes, (i for i in nodes if tags[i] == "CCONJ"))}
    by_span = {word[:2]: (index, tags[index], heads[index - 1]) for index, word in enumerate(words, 1)}
    return proposals, (by_span, scores)


def count_stages(count, name, expected, prediction):
    path, scores = prediction
    for _, marker, child, parent in expected:
        connector, conjunct, head = (path.get(span) for span in (marker, child, parent))
        marker_pos = connector is not None and connector[1] == "CCONJ"
        both_links_visible = bool(marker_pos and conjunct and head)
        first = bool(both_links_visible and connector[2] == conjunct[0])
        second = bool(both_links_visible and conjunct[2] == head[0])
        count.update({
            f"{name}_marker_span": connector is not None,
            f"{name}_marker_pos": marker_pos,
            f"{name}_three_spans_with_marker_pos": both_links_visible,
            f"{name}_marker_link": first,
            f"{name}_endpoint_link": second,
            f"{name}_two_links": first and second,
        })
        if not both_links_visible:
            continue
        for arc, source, target, tree_correct in (
            ("marker", connector[0], conjunct[0], first),
            ("endpoint", conjunct[0], head[0], second),
        ):
            candidates = scores[source - 1]
            ranked = sorted(candidates, key=lambda index: (-candidates[index], index))
            local = ranked[0] == target
            count.update({
                f"{name}_{arc}_in_window": target in candidates,
                f"{name}_{arc}_local1": local,
                f"{name}_{arc}_local3": target in ranked[:3],
                f"{name}_{arc}_local5": target in ranked[:5],
                f"{name}_{arc}_tree_gains": tree_correct and not local,
                f"{name}_{arc}_tree_losses": local and not tree_correct,
            })


def audit_coordination(payload, character, lattice):
    counts = {kind: Counter() for kind in ("predicate", "nominal")}
    for _, tokens, _ in split_sentences(payload):
        text, spans = "", {}
        for index, (form, _, _, _) in tokens.items():
            spans[index] = (len(text), len(text) + len(form))
            text += form
        nodes = {i: (tag, head) for i, (_, tag, head, _) in tokens.items()}
        markers = [i for i, (_, _, head, relation) in tokens.items()
                   if relation == "cc" and head and tokens[head][3] == "conj"]
        gold = {(name, spans[marker], spans[child], spans[parent])
                for name, marker, child, parent in coordination(nodes, markers)}
        first, first_path = predicted_coordination(character_words(text, character), character["arcs"])
        second, second_path = predicted_coordination(segment(text, lattice), lattice["arcs"])
        for kind, count in counts.items():
            expected = {item for item in gold if item[0] == kind}
            count["gold"] += len(expected)
            count_stages(count, "character", expected, first_path)
            count_stages(count, "lattice", expected, second_path)
            for name, proposals in (("character", first), ("lattice", second),
                                    ("intersection", first & second), ("union", first | second)):
                candidates = {item for item in proposals if item[0] == kind}
                count[f"{name}_proposals"] += len(candidates)
                count[f"{name}_exact"] += len(candidates & gold)
    return counts


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dev", type=Path)
    parser.add_argument("--coordination", action="store_true")
    args = parser.parse_args()
    raw = args.dev.read_bytes()
    assert sha256(raw).hexdigest() == HASHES["zh_gsd-ud-dev.conllu"]
    lattice_raw = (ROOT / "models/v15_ud_zh.json").read_bytes()
    assert sha256(lattice_raw).hexdigest() == LATTICE_HASH
    character = load_character_model(ROOT / "models/v15_ud_characters.json.gz", CHAR_HASH)
    evaluate = audit_coordination if args.coordination else audit
    stats = evaluate(raw, character, json.loads(lattice_raw))
    print(json.dumps({"model_sha256": [CHAR_HASH, LATTICE_HASH], "scores": stats}, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
