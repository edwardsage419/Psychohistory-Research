"""Trace coordination span availability on authored decision controls."""
from collections import Counter
from hashlib import sha256
import json

from audit_cr01_ud_coordination import NOMINAL
from compare_cr06_decision_coordination_transfer import FAMILIES, span
from diagnose_cr06_ranked_path_union import predicted_coordination
from diagnose_cr06_syntax_gates import CHAR_HASH, LATTICE_HASH, ROOT
from psychohistory.decision_syntax_characters import character_words, load_character_model
from psychohistory.decision_syntax_zh import options, segment


def available_tags(text, model, spans):
    return [set(tag for end, scores in options(text, left, model["lexicon"], model["unknown"],
                                              model.get("morphology")) if end == right for tag in scores)
            for left, right in spans]


def trace(text, anchors, character, lattice):
    actual = [span(text, item) for item in anchors] if anchors else []
    gold = ("nominal", *actual) if actual else None
    paths = {"character": (character_words(text, character), character["arcs"]),
             "lattice": (segment(text, lattice), lattice["arcs"])}
    result = {"gold": int(bool(gold))}
    proposals = {}
    labels = {}
    for name, (words, weights) in paths.items():
        edges, (by_span, _) = predicted_coordination(words, weights)
        tags = [by_span[item][1] if item in by_span else None for item in actual]
        labels[name] = tags
        proposals[name] = {item for item in edges if item[0] == "nominal"}
        if gold:
            result[f"{name}_visible"] = int(all(tags))
            result[f"{name}_typed"] = int(tags[0] == "CCONJ" and all(tag in NOMINAL for tag in tags[1:]))
    if gold:
        available = available_tags(text, lattice, actual)
        left, right = labels["character"], labels["lattice"]
        result["any_complete_path"] = int(all(left) or all(right))
        result["mixed_spans"] = int(all(a or b for a, b in zip(left, right, strict=True)))
        result["lattice_available"] = int(all(available))
        result["lattice_types_available"] = int("CCONJ" in available[0] and
                                               all(tags & NOMINAL for tags in available[1:]))
        labels["lattice_options"] = [sorted(tags) for tags in available]
    proposals["intersection"] = proposals["character"] & proposals["lattice"]
    proposals["union"] = proposals["character"] | proposals["lattice"]
    for name, found in proposals.items():
        result[f"{name}_proposed"] = len(found)
        result[f"{name}_exact"] = int(gold in found)
    return {"tags": labels, "counts": result}


def main():
    char = load_character_model(ROOT / "models/v15_ud_characters.json.gz", CHAR_HASH)
    lattice_data = (ROOT / "models/v15_ud_zh.json").read_bytes()
    if sha256(lattice_data).hexdigest() != LATTICE_HASH:
        raise ValueError("Lattice model digest mismatch")
    lattice = json.loads(lattice_data)
    rows = {}
    totals = Counter()
    for family, cases in FAMILIES.items():
        rows[family] = {}
        for text, anchors in cases:
            result = trace(text, anchors, char, lattice)
            rows[family][text] = result
            totals.update(result["counts"])
    print(json.dumps({"model_sha256": [CHAR_HASH, LATTICE_HASH], "totals": totals, "families": rows},
                     ensure_ascii=False, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
