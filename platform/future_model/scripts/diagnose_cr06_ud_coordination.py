"""Score frozen coordination evidence on public GSD development arcs."""
import argparse
from collections import Counter, defaultdict
from hashlib import sha256
import json
from pathlib import Path

from audit_cr01_ud_coordination import HASHES, NOMINAL, PREDICATE, split_sentences
from diagnose_cr06_syntax_gates import CHAR_HASH, LATTICE_HASH, ROOT
from psychohistory.decision_syntax_characters import load_character_model, parse
from psychohistory.decision_syntax_zh import parse_syntax

FAMILIES = ("predicate_coordination", "nominal_coordination", "embedded_nominal_predicate")


def family(child, parent, explicit):
    if explicit and child in PREDICATE and parent in PREDICATE:
        return FAMILIES[0]
    if explicit and child in NOMINAL and parent in NOMINAL:
        return FAMILIES[1]
    if not explicit and child in PREDICATE and parent in NOMINAL:
        return FAMILIES[2]
    return "OTHER"


def gold_arcs(tokens):
    markers = {head for _, _, head, relation in tokens.values() if relation == "cc"}
    for child, (_, tag, head, relation) in tokens.items():
        explicit = relation == "conj" and child in markers
        if head and (explicit or relation == "acl"):
            label = family(tag, tokens[head][1], explicit)
            if label != "OTHER":
                yield child, head, explicit, label


def run(source_dir):
    source = {name: (source_dir / name).read_bytes() for name in HASHES}
    if {name: sha256(data).hexdigest() for name, data in source.items()} != HASHES:
        raise ValueError("UD source digest differs from pinned release")
    char = load_character_model(ROOT / "models/v15_ud_characters.json.gz", CHAR_HASH)
    lattice_bytes = (ROOT / "models/v15_ud_zh.json").read_bytes()
    assert sha256(lattice_bytes).hexdigest() == LATTICE_HASH
    lattice = json.loads(lattice_bytes)
    parsers = {"character": lambda text: parse(text, char),
               "lattice": lambda text: parse_syntax(text, lattice)}

    counts = defaultdict(Counter)
    for _, tokens, _ in split_sentences(source["zh_gsd-ud-train.conllu"]):
        for form, tag, _, _ in tokens.values():
            counts[form][tag] += 1
    majority = {form: min(tags, key=lambda tag: (-tags[tag], tag)) for form, tags in counts.items()}

    scores = {arm: defaultdict(Counter) for arm in ("gold_span_lexical", *parsers)}
    for _, tokens, _ in split_sentences(source["zh_gsd-ud-dev.conllu"]):
        arcs = list(gold_arcs(tokens))
        if not arcs:
            continue
        spans, forms = {}, []
        cursor = 0
        for token, (form, _, _, _) in tokens.items():
            spans[token] = (cursor, cursor + len(form))
            cursor += len(form)
            forms.append(form)
        text = "".join(forms)
        outputs = {}
        for arm, parser in parsers.items():
            nodes = parser(text)
            assert "".join(node["source"] for node in nodes) == text
            outputs[arm] = {(node["start"], node["end"]): (index, node)
                            for index, node in enumerate(nodes, 1)}
        for child, parent, explicit, gold in arcs:
            projected = family(majority.get(tokens[child][0]), majority.get(tokens[parent][0]), explicit)
            scores["gold_span_lexical"][gold].update(total=1, exact_family=int(projected == gold))
            for arm, nodes in outputs.items():
                result = scores[arm][gold]
                result["total"] += 1
                left, right = nodes.get(spans[child]), nodes.get(spans[parent])
                if not left or not right:
                    continue
                result["both_spans"] += 1
                exact = family(left[1]["upos"], right[1]["upos"], explicit) == gold
                head = left[1]["head"] == right[0]
                result.update(exact_family=int(exact), exact_head=int(head), joint=int(exact and head))
    assert [scores["character"][label]["total"] for label in FAMILIES] == [19, 103, 179]
    return {"model_hashes": [CHAR_HASH, LATTICE_HASH], "source_hashes": HASHES, "scores": scores}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source_dir", type=Path)
    args = parser.parse_args()
    print(json.dumps(run(args.source_dir), sort_keys=True, indent=2))
