"""Compare fixed token and character windows on pinned public development arcs."""
import argparse
from collections import Counter
from hashlib import sha256
import json
import re
from pathlib import Path

from audit_cr01_ud_coordination import NOMINAL, PREDICATE, split_sentences
from compare_cr03_ud_arc_labels import HASHES, TAGS
from diagnose_cr06_syntax_gates import CHAR_HASH, LATTICE_HASH, ROOT
from diagnose_cr06_ud_coordination import FAMILIES, gold_arcs
from psychohistory.decision_syntax_characters import character_words, load_character_model
from psychohistory.decision_syntax_zh import segment

WINDOWS = {"token4": ("token", 4), "token6": ("token", 6), "token8": ("token", 8),
           "char6": ("char", 6), "char8": ("char", 8), "char12": ("char", 12)}

CONNECTIVES = re.compile(r"以及|並且|并且|而且|或者|及|與|与|和|或")
EXTENSIONS = ("cross_predicted_cc", "cross_lexical", "cross_lexical_same_family")


def measure(payload, tokenize):
    counts = {name: Counter() for name in (*WINDOWS, "union_token4_char8", *EXTENSIONS)}
    totals, aligned = Counter(), Counter()
    for _, tokens, _ in split_sentences(payload):
        gold_spans = {}
        forms, cursor = [], 0
        for index, (form, _, _, _) in tokens.items():
            gold_spans[index] = (cursor, cursor + len(form))
            cursor += len(form)
            forms.append(form)
        text = "".join(forms)
        words = tokenize(text)
        assert "".join(text[start:end] for start, end, _ in words) == text
        positions = {(start, end): index for index, (start, end, _) in enumerate(words)}
        target = {}
        for child, parent, _, label in gold_arcs(tokens):
            totals[label] += 1
            first, second = positions.get(gold_spans[child]), positions.get(gold_spans[parent])
            if first is not None and second is not None:
                target[first, second] = label
                aligned[label] += 1
        boundaries = {0, *(end for _, end, _ in words)}
        lexical = [match.span() for match in CONNECTIVES.finditer(text)
                   if match.start() in boundaries and match.end() in boundaries]
        predicted_cc = [(start, end) for start, end, tag in words if tag == "CCONJ"]
        eligible = [(i, start, end, tag) for i, (start, end, tag) in enumerate(words) if tag in TAGS]
        for child, child_start, child_end, child_tag in eligible:
            for head, head_start, head_end, head_tag in eligible:
                if child == head:
                    continue
                token_distance, char_distance = abs(child - head), abs(child_start - head_start)
                if token_distance > 8 and char_distance > 12:
                    continue
                distances = {"token": token_distance, "char": char_distance}
                label = target.get((child, head), "negative")
                for arm, (unit, limit) in WINDOWS.items():
                    if distances[unit] <= limit:
                        counts[arm][label] += 1
                if token_distance <= 4 or char_distance <= 8:
                    counts["union_token4_char8"][label] += 1
                if token_distance <= 4:
                    for arm in EXTENSIONS:
                        counts[arm][label] += 1
                elif token_distance <= 8:
                    left, right = (child_end, head_start) if child < head else (head_end, child_start)
                    if any(left <= start < end <= right for start, end in predicted_cc):
                        counts["cross_predicted_cc"][label] += 1
                    if any(left <= start < end <= right for start, end in lexical):
                        counts["cross_lexical"][label] += 1
                        if ({child_tag, head_tag} <= NOMINAL or {child_tag, head_tag} <= PREDICATE):
                            counts["cross_lexical_same_family"][label] += 1
    assert [totals[label] for label in FAMILIES] == [19, 103, 179]
    baseline = counts["token4"]
    return {"gold": totals, "aligned": aligned, "windows": {
        arm: {"targets": {label: values[label] for label in FAMILIES}, "negatives": values["negative"],
              "pairs": sum(values.values()),
              "delta_targets_vs_token4": sum(values[label] - baseline[label] for label in FAMILIES),
              "delta_negatives_vs_token4": values["negative"] - baseline["negative"]}
        for arm, values in counts.items()
    }}


def run(source_dir):
    source = {name: (source_dir / name).read_bytes() for name in HASHES}
    if {name: sha256(value).hexdigest() for name, value in source.items()} != HASHES:
        raise ValueError("UD source digest differs from pinned release")
    char = load_character_model(ROOT / "models/v15_ud_characters.json.gz", CHAR_HASH)
    lattice_data = (ROOT / "models/v15_ud_zh.json").read_bytes()
    assert sha256(lattice_data).hexdigest() == LATTICE_HASH
    lattice = json.loads(lattice_data)
    dev = source["zh_gsd-ud-dev.conllu"]
    return {"source_hashes": HASHES, "model_hashes": [CHAR_HASH, LATTICE_HASH], "arms": {
        "character": measure(dev, lambda text: character_words(text, char)),
        "lattice": measure(dev, lambda text: segment(text, lattice)),
    }}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source_dir", type=Path)
    args = parser.parse_args()
    print(json.dumps(run(args.source_dir), sort_keys=True, indent=2))
