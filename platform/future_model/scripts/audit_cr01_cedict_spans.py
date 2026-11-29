"""Audit exact headword coverage of a pinned CC-CEDICT snapshot."""
import argparse
from collections import Counter
import gzip
from hashlib import sha256
import json
from pathlib import Path
import re

from compare_cr06_decision_coordination_transfer import FAMILIES, span
from diagnose_cr06_syntax_gates import LATTICE_HASH, ROOT


ARCHIVE_HASH = "00e6c188df0056c42c0448386d0b4f532aa805d9fdd87aef139f72b421ace2f4"
TEXT_HASH = "39ae78b16e30531af4a51c25f12c2d9a09225408bdda656a9173ef1f9965dc3b"
MARKERS = re.compile(r"以及|或者|和|与|與|或|跟|至")
HEADWORD = re.compile(r"[\u3400-\u9fff]{1,8}")


def load_cedict_forms(archive):
    raw = archive.read_bytes()
    if sha256(raw).hexdigest() != ARCHIVE_HASH:
        raise ValueError("Unexpected dictionary archive")
    text = gzip.decompress(raw)
    if sha256(text).hexdigest() != TEXT_HASH:
        raise ValueError("Unexpected dictionary content")
    metadata = {}
    simplified, traditional = set(), set()
    entries = 0
    for line in text.decode("utf-8-sig").splitlines():
        if line.startswith("#! "):
            key, value = line[3:].split("=", 1)
            metadata[key] = value
        if not line or line.startswith("#"):
            continue
        traditional_word, simplified_word, _ = line.split(maxsplit=2)
        if HEADWORD.fullmatch(traditional_word):
            traditional.add(traditional_word)
        if HEADWORD.fullmatch(simplified_word):
            simplified.add(simplified_word)
        entries += 1
    if entries != int(metadata["entries"]):
        raise ValueError("Dictionary header count does not match data")
    return {"simplified": simplified, "traditional": traditional}, metadata


def load_cedict(archive):
    forms, metadata = load_cedict_forms(archive)
    return forms["simplified"], metadata


def adjacent(text, words, minimum, *, markers=MARKERS):
    proposals = set()
    for match in markers.finditer(text):
        start, end = match.span()
        left = [(start - size, start) for size in range(minimum, min(8, start) + 1)
                if text[start - size:start] in words]
        right = [(end, end + size) for size in range(minimum, min(8, len(text) - end) + 1)
                 if text[end:end + size] in words]
        proposals.update((match.span(), child, head) for head in left for child in right)
    return proposals


def score(words):
    counts = Counter()
    for family in FAMILIES.values():
        for text, anchors in family:
            expected = tuple(span(text, anchor) for anchor in anchors) if anchors else None
            if expected:
                hits = sum(item in words for item in anchors[1:])
                counts.update(endpoint_slots=2, covered_slots=hits, both_endpoints=hits == 2)
            for minimum in (1, 2):
                predictions = adjacent(text, words, minimum)
                counts.update({f"len{minimum}_proposals": len(predictions),
                               f"len{minimum}_exact": expected in predictions,
                               f"len{minimum}_negative_cases": bool(predictions and expected is None)})
    return counts


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    args = parser.parse_args()
    words, metadata = load_cedict(args.archive)
    lattice = (ROOT / "models/v15_ud_zh.json").read_bytes()
    if sha256(lattice).hexdigest() != LATTICE_HASH:
        raise ValueError("Unexpected lattice data")
    frozen_words = {word for word in json.loads(lattice)["lexicon"] if HEADWORD.fullmatch(word)}
    print(json.dumps({"archive_sha256": ARCHIVE_HASH, "text_sha256": TEXT_HASH, "dictionary": metadata,
                      "headwords": {"cedict": len(words), "frozen": len(frozen_words)},
                      "scores": {"cedict": score(words), "frozen": score(frozen_words)}},
                     ensure_ascii=False, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
