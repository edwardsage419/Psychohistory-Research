"""Measure union span and tag compatibility on fixed public development arcs."""
import argparse
from collections import Counter, defaultdict
from hashlib import sha256
from itertools import product
import json
from pathlib import Path

from audit_cr01_ud_coordination import HASHES, NOMINAL, PREDICATE, split_sentences
from diagnose_cr06_syntax_gates import CHAR_HASH, LATTICE_HASH, ROOT
from diagnose_cr06_ud_coordination import family, gold_arcs
from psychohistory.decision_syntax_characters import character_words, load_character_model
from psychohistory.decision_syntax_zh import RADIUS, segment


def bridge_distances(paths, size):
    outgoing = defaultdict(set)
    for path in paths:
        for start, stop in path:
            outgoing[start].add(stop)
    distances = [{} for _ in range(size + 1)]
    for start in range(size, -1, -1):
        distances[start][start] = 0
        for stop in outgoing[start]:
            for end, distance in distances[stop].items():
                best = distances[start].get(end)
                if best is None or 1 + distance < best:
                    distances[start][end] = 1 + distance
    return distances


def audit(payload, segmenters):
    stats = defaultdict(Counter)
    for _, tokens, _ in split_sentences(payload):
        arcs = list(gold_arcs(tokens))
        arcs.extend((child, head, False, "nominal_modifier")
                    for child, (_, tag, head, relation) in tokens.items()
                    if relation == "nmod" and tag in NOMINAL and head and tokens[head][1] in NOMINAL)
        if not arcs:
            continue
        spans, text = {}, ""
        for index, (form, _, _, _) in tokens.items():
            spans[index] = (len(text), len(text) + len(form))
            text += form
        paths = [{(start, stop): tag for start, stop, tag in tokenize(text)} for tokenize in segmenters]
        distances = bridge_distances(paths, len(text))
        indexes = [{span: index for index, span in enumerate(path)} for path in paths]
        for child, head, explicit, expected in arcs:
            count = stats[expected]
            count["total"] += 1
            pairs = [(path.get(spans[child]), path.get(spans[head])) for path in paths]

            def compatible(left, right):
                if expected == "nominal_modifier":
                    return left in NOMINAL and right in NOMINAL
                return family(left, right, explicit) == expected

            single = [bool(left and right) for left, right in pairs]
            single_pos = [compatible(left, right) for left, right in pairs]
            cross = list(product(*(set(items) for items in zip(*pairs, strict=True))))
            union = any(left and right for left, right in cross)
            union_pos = any(compatible(left, right) for left, right in cross)
            first, second = sorted((spans[child], spans[head]))
            # Each endpoint belongs to an original full path, so only the bridge is uncertain.
            bridge = distances[first[1]].get(second[0]) if union else None
            joint_path = bridge is not None
            within_path = [compatible_pair and abs(index[spans[child]] - index[spans[head]]) <= RADIUS
                           for index, compatible_pair in zip(indexes, single_pos, strict=True)]
            joint_reachable = union_pos and bridge is not None and bridge < RADIUS
            assert not any(within_path) or joint_reachable
            gain = joint_reachable and not any(within_path)
            count.update(
                gained_by_spans=gain and not any(single),
                gained_by_pos=gain and any(single) and not any(single_pos),
                gained_by_distance=gain and any(single_pos),
            )
            count.update(character_spans=single[0], lattice_spans=single[1],
                         either_path_spans=any(single), union_spans=union,
                         character_pos=single_pos[0], lattice_pos=single_pos[1],
                         either_path_pos=any(single_pos), union_pos=union_pos,
                         joint_path_spans=joint_path, joint_path_pos=joint_path and union_pos,
                         character_radius=within_path[0], lattice_radius=within_path[1],
                         either_path_radius=any(within_path), joint_path_radius=joint_reachable,
                         ambiguous_family=union_pos and any(
                             left and right and not compatible(left, right) for left, right in cross
                         ))
    for count in stats.values():
        assert count["joint_path_radius"] - count["either_path_radius"] == sum(
            count[key] for key in ("gained_by_spans", "gained_by_pos", "gained_by_distance")
        )
    return stats


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dev", type=Path)
    raw = parser.parse_args().dev.read_bytes()
    assert sha256(raw).hexdigest() == HASHES["zh_gsd-ud-dev.conllu"]
    lattice_raw = (ROOT / "models/v15_ud_zh.json").read_bytes()
    assert sha256(lattice_raw).hexdigest() == LATTICE_HASH
    lattice = json.loads(lattice_raw)
    character = load_character_model(ROOT / "models/v15_ud_characters.json.gz", CHAR_HASH)
    assert 3 not in bridge_distances(({(0, 1), (1, 4)}, {(0, 3), (3, 4)}), 4)[1]
    assert bridge_distances(({(0, 1), (1, 2), (2, 4)}, {(0, 2), (2, 3), (3, 4)}), 4)[1][2] == 1
    stats = audit(raw, (lambda text: character_words(text, character), lambda text: segment(text, lattice)))
    print(json.dumps({"model_sha256": [CHAR_HASH, LATTICE_HASH], "radius": RADIUS, "scores": stats}, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
