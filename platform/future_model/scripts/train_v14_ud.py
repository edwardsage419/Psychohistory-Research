"""Fit a delexicalized dependency head ranker on pinned UD Chinese GSD 2.17 annotations."""
import argparse
from collections import Counter
from hashlib import sha256
import json
from math import log
from pathlib import Path
import resource
from time import perf_counter

REVISION = "e0d85a020182e264d6384be2a59c0f4879a1cc35"
PREFIX = f"https://raw.githubusercontent.com/UniversalDependencies/UD_Chinese-GSD/{REVISION}"
HASHES = {
    "LICENSE.txt": "899b1804a12ebc090b96339614eede1b64b686721b650a71430b55b5235f7f79",
    "README.md": "f9748d8a752833c4fba6ecac6a15e1c87520c5f7ec39db73f6d84d3834e254f4",
    "zh_gsd-ud-train.conllu": "de36e605a4786edb00097165cfc0ee425ab668a2dfc1da7ce4652ba4d2585b1e",
    "zh_gsd-ud-dev.conllu": "09374c8361400861a536ae94a1d7710e1cdd72285c32b9764d94d2d956b4ae02",
}
RADIUS = 8


def read_annotations(data):
    """Ignore forms, lemmas, comments other than sentence IDs, enhanced arcs and pinyin."""
    result, ids = [], set()
    sentence_id = None
    tokens = []
    for line in data.splitlines() + [""]:
        if line.startswith("# sent_id = "):
            sentence_id = line.split(" = ", 1)[1]
        elif line.startswith("#"):
            continue
        elif line:
            fields = line.split("\t")
            if fields[0].isdecimal():
                tokens.append((int(fields[0]), fields[3], int(fields[6])))
        elif tokens:
            if not sentence_id or sentence_id in ids:
                raise ValueError("Missing or repeated training sentence identity")
            ids.add(sentence_id)
            if [idx for idx, *_ in tokens] != list(range(1, 1 + len(tokens))):
                raise ValueError("Unexpected UD token numbering")
            tags = ("ROOT", *(tag for _, tag, _ in tokens))
            heads = tuple(head for _, _, head in tokens)
            if any(not 0 <= head < len(tags) or head == index for index, head in enumerate(heads, 1)):
                raise ValueError("Invalid head in source annotations")
            result.append((tags, heads))
            tokens, sentence_id = [], None
    return result, ids


def candidates(tags, index):
    return [0, *(head for head in range(max(1, index - RADIUS), min(len(tags), index + RADIUS + 1)) if head != index)]


def features(tags, index, candidate):
    distance = candidate - index
    direction = "root" if candidate == 0 else "left" if distance < 0 else "right"
    offset = "root" if not candidate else str(min(abs(distance), 5))
    child, parent = tags[index], tags[candidate]
    return (f"direction:{direction}", f"offset:{direction}:{offset}", f"pair:{child}:{parent}:{direction}",
            f"child:{child}:{direction}:{offset}", f"parent:{parent}:{direction}:{offset}")


def fit_training(sentences):
    eligible, chosen = Counter(), Counter()
    for tags, heads in sentences:
        for index, true_head in enumerate(heads, 1):
            for candidate in candidates(tags, index):
                keys = features(tags, index, candidate)
                eligible.update(keys)
                if candidate == true_head:
                    chosen.update(keys)
    # Beta(1,1)-smoothed log odds of each candidate feature. A bounded context is
    # explicit; independent head rankings do not imply a valid dependency tree.
    return {key: round(log((1 + chosen[key]) / (1 + count - chosen[key])), 7)
            for key, count in sorted(eligible.items()) if count >= 3}


def assess(weights, sentences):
    totals = Counter()
    for tags, heads in sentences:
        exact = True
        for index, target in enumerate(heads, 1):
            options = candidates(tags, index)
            distance = lambda candidate: abs(candidate - index) if candidate else len(tags)
            nearest = sorted(options, key=lambda candidate: (distance(candidate), candidate))
            ranked = sorted(nearest, key=lambda candidate: -sum(weights.get(key, -2.75)
                                                               for key in features(tags, index, candidate)))
            totals.update(tokens=1, oracle=int(target in options), nearest=int(nearest[0] == target),
                          top1=int(ranked[0] == target), top3=int(target in ranked[:3]))
            exact &= ranked[0] == target
        totals["complete_sentences"] += exact
    return dict(totals)


def canonical(payload):
    return (json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False) + "\n").encode()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source_dir", type=Path)
    parser.add_argument("--weights", type=Path, required=True)
    parser.add_argument("--receipt", type=Path, required=True)
    args = parser.parse_args()
    source = {name: (args.source_dir / name).read_bytes() for name in HASHES}
    if {name: sha256(data).hexdigest() for name, data in source.items()} != HASHES:
        raise ValueError("UD source digest differs from the pinned release")
    train, train_ids = read_annotations(source["zh_gsd-ud-train.conllu"].decode("utf-8"))
    dev, dev_ids = read_annotations(source["zh_gsd-ud-dev.conllu"].decode("utf-8"))
    if train_ids & dev_ids:
        raise ValueError("UD sentence split overlap")
    curve = []
    for count in (len(train) // 4, len(train) // 2, len(train)):
        start = perf_counter()
        weights = fit_training(train[:count])
        curve.append({"sentences": count, "fit_seconds": round(perf_counter() - start, 5),
                      "weights": len(weights), "dev": assess(weights, dev)})
    payload = {"schema": "ud-zh-delexicalized-head-rank-v1", "admission": "NOT_ADMITTED", "radius": RADIUS,
               "source": PREFIX, "license": "CC BY-SA 4.0", "weights": weights}
    document = canonical(payload)
    args.weights.write_bytes(document)
    receipt = {"artifact_sha256": sha256(document).hexdigest(), "artifact_bytes": len(document),
               "train_sentences": len(train), "dev_sentences": len(dev), "source_sha256": HASHES,
               "source_bytes": {name: len(data) for name, data in source.items()}, "revision": REVISION,
               "learning_curve": curve, "max_rss_kib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
               "train_dev_shared_sentence_ids": 0, "feature_scope": "UPOS, head index, direction and distance"}
    args.receipt.write_text(json.dumps(receipt, indent=2, sort_keys=True) + "\n")
    print(json.dumps({"artifact": receipt["artifact_sha256"], "curve": curve}))


if __name__ == "__main__":
    main()
