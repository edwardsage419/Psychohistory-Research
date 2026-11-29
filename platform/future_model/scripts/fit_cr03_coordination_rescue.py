"""Fit and calibrate lightweight coordination gates on pinned public training data."""
import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path

from audit_cr01_ud_coordination import HASHES, split_sentences
from compare_cr06_coordination_rescue import KINDS, rescue_additions
from diagnose_cr06_ranked_path_union import coordination, predicted_coordination
from diagnose_cr06_syntax_gates import CHAR_HASH, ROOT
from fit_cr03_modifier_eligibility import THRESHOLDS
from psychohistory.decision_syntax_characters import character_words, load_character_model


def sentence_candidates(text, model):
    words = character_words(text, model)
    baseline, (_, scores) = predicted_coordination(words, model["arcs"])
    tags = {word[:2]: word[2] for word in words}
    candidates = []
    for item, rank in rescue_additions(words, baseline, scores, 5):
        kind, connector, child, head = item
        distance = rank[3]
        geometry = (kind, min(distance, 5), rank[0])
        lexical = (text[slice(*connector)], tags[child], tags[head])
        candidates.append((item, distance, geometry, lexical))
    return tags, baseline, candidates


def examples(payload, model):
    for _, tokens, _ in split_sentences(payload):
        text, spans = "", {}
        for index, (form, _, _, _) in tokens.items():
            spans[index] = (len(text), len(text) + len(form))
            text += form
        nodes = {i: (tag, head) for i, (_, tag, head, _) in tokens.items()}
        markers = [i for i, (_, _, head, relation) in tokens.items()
                   if relation == "cc" and head and tokens[head][3] == "conj"]
        gold = {(kind, spans[marker], spans[child], spans[parent])
                for kind, marker, child, parent in coordination(nodes, markers)}
        _, baseline, candidates = sentence_candidates(text, model)
        additions = [(item[0], item in gold, distance, geometry, lexical)
                     for item, distance, geometry, lexical in candidates]
        size = {kind: (sum(item[0] == kind for item in gold), sum(item[0] == kind for item in baseline),
                       sum(item[0] == kind for item in baseline & gold)) for kind in KINDS}
        yield sha256(text.encode()).hexdigest(), size, additions


def estimate(rows, lexical):
    counts, hits = Counter(), Counter()
    for _, _, items in rows:
        for proposal in items:
            key = proposal[3:] if lexical else proposal[3]
            counts[key] += 1
            hits[key] += proposal[1]

    def predict(proposal):
        key = proposal[3:] if lexical else proposal[3]
        return (1 + hits[key]) / (10 + counts[key])

    weight_rows = [(key, counts[key], hits[key]) for key in sorted(counts)]
    digest = sha256(json.dumps(weight_rows, ensure_ascii=False).encode()).hexdigest()
    return predict, digest, counts, hits


def score(rows, kind, accept):
    gold = proposed = exact = accepted = correct = 0
    for _, counts, items in rows:
        natural, base_count, base_exact = counts[kind]
        gold += natural
        proposed += base_count
        exact += base_exact
        for item in items:
            if item[0] == kind and accept(item):
                accepted += 1
                correct += item[1]
    return {"gold": gold, "proposed": proposed + accepted, "exact": exact + correct,
            "added": accepted, "added_exact": correct}


def grade(row):
    return 2 * row["exact"] / (row["proposed"] + row["gold"] or 1)


def support_breakdown(rows, kind, counts, arms):
    buckets = {}
    for _, _, items in rows:
        for item in items:
            if item[0] != kind:
                continue
            support = counts[item[3:]]
            group = "0" if support == 0 else "1-2" if support <= 2 else "3-9" if support <= 9 else "10+"
            bucket = buckets.setdefault(group, Counter())
            bucket.update(proposed=1, exact=item[1])
            for name, (predict, threshold) in arms.items():
                accepted = predict(item) >= threshold
                bucket.update({f"{name}_accepted": accepted, f"{name}_exact": accepted and item[1]})
    return buckets


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("--backoff", action="store_true")
    args = parser.parse_args()
    public = {name: (args.source / name).read_bytes() for name in HASHES}
    if {name: sha256(data).hexdigest() for name, data in public.items()} != HASHES:
        raise ValueError("Public source digest mismatch")
    model = load_character_model(ROOT / "models/v15_ud_characters.json.gz", CHAR_HASH)
    fit, calibration = [], []
    for example in examples(public["zh_gsd-ud-train.conllu"], model):
        (calibration if int(example[0][:4], 16) % 5 == 0 else fit).append(example)
    development = list(examples(public["zh_gsd-ud-dev.conllu"], model))
    arms = {}
    for kind in KINDS:
        arms[kind] = {
            "tree": score(development, kind, lambda _: False),
            "all": score(development, kind, lambda _: True),
            "distance_3": score(development, kind, lambda row: row[2] <= 3),
        }
    geometry, geometry_digest, _, _ = estimate(fit, False)
    lexical, lexical_digest, counts, hits = estimate(fit, True)
    models = {"geometry": (geometry, geometry_digest), "lexical": (lexical, lexical_digest)}
    if args.backoff:
        def hard_backoff(proposal):
            return lexical(proposal) if counts[proposal[3:]] >= 3 else geometry(proposal)

        def shrink(proposal):
            key = proposal[3:]
            return (hits[key] + 10 * geometry(proposal)) / (counts[key] + 10)

        models.update(hard_backoff=(hard_backoff, lexical_digest), shrink=(shrink, lexical_digest))
    decisions = {kind: {} for kind in KINDS}
    for name, (predict, digest) in models.items():
        for kind in KINDS:
            curve = [(cutoff, score(calibration, kind, lambda row: predict(row) >= cutoff))
                     for cutoff in THRESHOLDS]
            threshold, result = max(curve, key=lambda pair: (grade(pair[1]), pair[0]))
            decisions[kind][name] = predict, threshold
            arms[kind][name] = {
                "weights_sha256": digest, "threshold": threshold, "calibration": result,
                "dev": score(development, kind, lambda row: predict(row) >= threshold),
            }
    if args.backoff:
        for kind in KINDS:
            arms[kind]["lexical_support"] = support_breakdown(development, kind, counts, decisions[kind])
    print(json.dumps({"source": HASHES, "model": CHAR_HASH, "fit_sentences": len(fit),
                      "calibration_sentences": len(calibration), "development_sentences": len(development),
                      "development_text_overlap": len({row[0] for row in development}
                                                      & {row[0] for row in (*fit, *calibration)}),
                      "results": arms}, sort_keys=True, indent=2))


if __name__ == "__main__":
    main()
