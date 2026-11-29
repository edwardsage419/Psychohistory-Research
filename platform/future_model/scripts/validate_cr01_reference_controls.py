"""Validate author-development reference anchors and transition labels."""

from collections import Counter
import hashlib
import json
from pathlib import Path
import unicodedata

from train_v15_sequence import annotated


DATA = Path(__file__).resolve().parents[1] / "data"


def normalized(text):
    return "".join(unicodedata.normalize("NFKC", text).split())


def require(condition, location, detail):
    if not condition:
        raise ValueError(f"{location}: {detail}")


def main():
    path = DATA / "cr01_reference_controls.json"
    prior_families = set()
    existing_texts = set()
    for sequence in sorted(DATA.glob("*sequence_*.tsv")):
        for family, _, text, _, _ in annotated(sequence):
            prior_families.add(family)
            existing_texts.add(normalized(text))

    families = json.loads(path.read_bytes())["families"]
    assertions = Counter()
    transitions = Counter()
    bindings = Counter()
    for family in families:
        name = family["id"]
        prior = family["prior"]
        targets = family["targets"]
        require(name not in prior_families, name, "repeated numeric sequence family")
        prior_families.add(name)
        require(len(set(targets.values())) == len(targets) >= 2, name, "competing anchors required")
        for target in targets.values():
            require(target and prior.count(target) == 1, name, "ambiguous antecedent span")
        for text in [prior, *(case["text"] for case in family["cases"])]:
            key = normalized(text)
            require(key and key not in existing_texts, name, "duplicate normalized text")
            existing_texts.add(key)
        for index, case in enumerate(family["cases"], 1):
            location = f"{name}/{index}"
            reference = case["reference"]
            candidates = case["candidates"]
            assertion = case["assertion"]
            operation = case["operation"]
            require(reference and case["text"].count(reference) == 1, location, "ambiguous reference span")
            require(len(set(candidates)) == len(candidates) and set(candidates) <= targets.keys(),
                    location, "invalid candidate set")
            target = candidates[0] if len(candidates) == 1 else None
            require(case["target"] == target, location, "target disagrees with candidate set")
            require(assertion in {"direct", "reported", "conditional"}, location, "invalid assertion")
            require(operation in {"replace", "retract"}, location, "invalid operation")
            transition = f"propose_{operation}" if target and assertion == "direct" else "preserve"
            require(case["transition"] == transition, location, "transition disagrees with eligibility")
            bindings[len(candidates)] += 1
            assertions[assertion] += 1
            transitions[transition] += 1

    print(json.dumps({"sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
                      "families": len(families), "candidate_counts": bindings,
                      "assertions": assertions, "transitions": transitions}, sort_keys=True))


if __name__ == "__main__":
    main()
