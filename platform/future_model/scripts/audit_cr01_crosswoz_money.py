"""Audit original-span alignment of pinned CrossWOZ financial slot annotations."""
import argparse
from collections import Counter, defaultdict
from decimal import Decimal
from hashlib import sha256
import json
from pathlib import Path
import re

from audit_cr01_crosswoz_spans import HASHES, canonical, load_dialogues, source_span, user_texts
from psychohistory.decision_language import _lexical_candidates
from psychohistory.decision_quantities import quantity_edges, quantity_expression

FINANCIAL = {"人均消费", "价格", "门票"}
DEC = r"[0-9]+(?:\.[0-9]+)?"
PATTERNS = {
    "range": re.compile(rf"{DEC}\s*[-~～—－到至]\s*{DEC}\s*元"),
    "inclusive_upper": re.compile(rf"{DEC}\s*元(?:以内|以下)"),
    "inclusive_lower": re.compile(rf"{DEC}\s*元以上"),
    "approximate": re.compile(rf"(?:约|大约)?{DEC}\s*元(?:左右|上下)"),
}
SUFFIX = {"inclusive_upper": ("以内", "以下"), "inclusive_lower": ("以上",)}


def scan(rows, shared, run_native):
    counts, seen = defaultdict(Counter, {name: Counter(labels=0) for name in PATTERNS}), set()
    for item in rows.values():
        for turn in item["messages"]:
            if turn["role"] != "usr":
                continue
            text = turn["content"]
            normalized = canonical(text)
            for intent, _, slot, value in turn["dialog_act"]:
                if intent != "Inform" or slot not in FINANCIAL or not isinstance(value, str):
                    continue
                name = next((key for key, pattern in PATTERNS.items() if pattern.fullmatch(value)), "other")
                count = counts[name]
                count["labels"] += 1
                if normalized in shared or name == "other":
                    continue
                span = source_span(text, value, PATTERNS[name])
                if span is None:
                    continue
                count["unique_raw_alignments"] += 1
                key = (normalized, slot, value)
                if key in seen:
                    continue
                seen.add(key)
                count["deduplicated_alignments"] += 1
                if run_native and name != "approximate":
                    lo, hi = span
                    if suffix := SUFFIX.get(name):
                        hi -= len(next(item for item in suffix if value.endswith(item)))
                    digest = sha256(text.encode()).hexdigest()
                    quantities = [item for item in _lexical_candidates(text, digest, compose=True)
                                  if item["kind"] == "quantity"
                                  and lo <= quantity_edges(item)[0] <= quantity_edges(item)[1] <= hi]
                    expression = quantity_expression(text[lo:hi], lo, quantities, digest)
                    expected = re.findall(DEC, value)
                    if len(expected) == 1:
                        expected *= 2
                    count["native_exact_values_and_span"] += bool(
                        expression and expression["unit"] == "CNY"
                        and list(map(Decimal, (expression["lower"], expression["upper"]))) == list(map(Decimal, expected))
                        and expression["anchor"]["span"] == {"start": lo, "end": hi}
                    )
    return {key: dict(counts[key]) for key in sorted(counts)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    directory = parser.parse_args().directory
    if any(sha256((directory / file).read_bytes()).hexdigest() != digest for file, digest in HASHES.items()):
        raise ValueError("Unexpected source bytes")
    train, val = [load_dialogues(directory, split) for split in ("train", "val")]
    shared = user_texts(train) & user_texts(val)
    print(json.dumps({"overlap_excluded": len(shared), "train": scan(train, shared, False),
                      "public_validation": scan(val, shared, True)}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
