"""Compare lexicon segmentation against directly supervised character decoding."""
import argparse
from collections import Counter
from gzip import compress
from hashlib import sha256
import json
from pathlib import Path
from random import Random
import resource
from time import perf_counter, process_time

import numpy as np

from psychohistory.decision_sequence_language import features
from psychohistory.decision_syntax_characters import SCHEMA, character_words, load_character_model
from psychohistory.decision_syntax_zh import rank_heads, rooted_heads, segment
from train_v14_ud import HASHES, REVISION, canonical
from train_v15_sequence import ROOT, annotated, tagged_spans
from train_v15_ud import word_annotations

SNAPSHOTS = (1, 3, 6)
SEED = 1561


def corpus_rows(sentences, label_ids):
    for sentence in sentences:
        text = "".join(word for word, _, _ in sentence)
        if len(text) > 512 or any(char.isspace() for char in text):
            continue
        labels = [item for word, tag, _ in sentence for item in [label_ids[tag], *([0] * (len(word) - 1))]]
        yield text, tuple(features(text)), np.asarray(labels)


class AveragedTable:
    def __init__(self, rows, columns):
        self.weights = np.zeros((rows, columns), dtype=np.int32)
        self.total = np.zeros(self.weights.size, dtype=np.int64)
        self.previous = np.zeros(self.weights.size, dtype=np.int32)
        self.flat = self.weights.reshape(-1)
        self.columns = columns

    def update(self, rows, targets, predictions, step):
        if not len(rows):
            return
        updates = Counter((rows * self.columns + targets).ravel().tolist())
        updates.subtract((rows * self.columns + predictions).ravel().tolist())
        offsets = np.fromiter(updates.keys(), dtype=np.int64)
        self.total[offsets] += (step - self.previous[offsets]) * self.flat[offsets]
        self.previous[offsets] = step
        self.flat[offsets] += np.fromiter(updates.values(), dtype=np.int32)

    def average(self, step):
        return ((self.total + (step - self.previous) * self.flat) / step).reshape(self.weights.shape)


def decode(emissions, transitions, *, structured=True):
    if not structured:
        outputs = emissions.argmax(axis=1)
        outputs[0] = 1 + emissions[0, 1:].argmax()
        return outputs
    states = transitions.shape[1]
    columns = np.arange(states)
    paths = np.empty((len(emissions), states), dtype=np.int32)
    scores = (transitions[-1] + emissions[0]).astype(float)
    scores[0] = -np.inf
    for index, point in enumerate(emissions[1:], 1):
        candidates = scores[:, None] + transitions[:-1]
        parents = candidates.argmax(axis=0)
        paths[index] = parents
        scores = candidates[parents, columns] + point
    result = np.empty(len(emissions), dtype=np.int32)
    result[-1] = scores.argmax()
    for index in range(len(result) - 1, 0, -1):
        result[index - 1] = paths[index, result[index]]
    return result


def tag_paths(ids, labels):
    starts = [(index, labels[tag]) for index, tag in enumerate(ids) if tag]
    return [(first, end, tag) for (first, tag), (end, _) in zip(starts, [*starts[1:], (len(ids), None)])]


def score(words, predictions, arcs):
    totals = Counter()
    for sentence, predicted in zip(words, predictions):
        text = "".join(word for word, _, _ in sentence)
        if len(text) > 512 or any(char.isspace() for char in text):
            totals["skipped"] += 1
            continue
        first = 0
        gold = []
        for word, tag, _ in sentence:
            end = first + len(word)
            gold.append((first, end, tag))
            first = end
        offsets = [(a, b) for a, b, _ in gold]
        predicted_offsets = [(a, b) for a, b, _ in predicted]
        gold_heads = {span: offsets[head - 1] if head else None
                      for span, (_, _, head) in zip(offsets, sentence)}
        heads = rooted_heads(rank_heads(("ROOT", *(tag for _, _, tag in predicted)), arcs))
        predicted_heads = {span: predicted_offsets[head - 1] if head else None
                           for span, head in zip(predicted_offsets, heads)}
        common = gold_heads.keys() & predicted_heads.keys()
        correct = sum(gold_heads[span] == predicted_heads[span] for span in common)
        totals.update(sentences=1, gold_tokens=len(gold), predicted_tokens=len(predicted),
                      word_exact=len(common), tagged_exact=len(set(gold) & set(predicted)),
                      complete_segmentation=offsets == predicted_offsets, complete_upos=gold == predicted,
                      head_exact=correct, complete_tree=correct == len(gold) and offsets == predicted_offsets)
    return {**totals, "word_f1": 2 * totals["word_exact"] / (totals["gold_tokens"] + totals["predicted_tokens"]),
            "tagged_f1": 2 * totals["tagged_exact"] / (totals["gold_tokens"] + totals["predicted_tokens"])}


def fit(rows, dev, vocabulary, labels, syntax, *, structured):
    weights = AveragedTable(len(vocabulary) + 1, len(labels))
    transitions = AveragedTable(len(labels) + 1, len(labels))
    step, rng = 0, Random(SEED)
    reports = {}
    order = list(range(len(rows)))
    for epoch in range(1, SNAPSHOTS[-1] + 1):
        rng.shuffle(order)
        for j in order:
            keys, gold = rows[j]
            scores = weights.weights[keys].sum(axis=1)
            possible = decode(scores, transitions.weights, structured=structured)
            different = gold != possible
            if different.any():
                weights.update(keys[different], gold[different, None], possible[different, None], step)
                if structured:
                    origin = np.concatenate(([len(labels)], gold[:-1]))
                    other_origin = np.concatenate(([len(labels)], possible[:-1]))
                    gold_edges = origin * len(labels) + gold
                    predicted_edges = other_origin * len(labels) + possible
                    pairs = Counter(gold_edges.tolist())
                    pairs.subtract(predicted_edges.tolist())
                    for offset, change in pairs.items():
                        transitions.total[offset] += (step - transitions.previous[offset]) * transitions.flat[offset]
                        transitions.previous[offset] = step
                        transitions.flat[offset] += change
            step += 1
        if epoch in SNAPSHOTS:
            averaged, edge = weights.average(step), transitions.average(step)
            predictions = [tag_paths(decode(averaged[keys].sum(axis=1), edge, structured=structured), labels)
                           for keys in dev]
            reports[str(epoch)] = score(syntax["sentences"], predictions, syntax["arcs"])
            print("structured" if structured else "tokenwise", epoch, reports[str(epoch)], flush=True)
    return reports, weights.average(step), transitions.average(step), step


def model_document(vocabulary, labels, weights, transitions, step, arcs):
    scores, edges = (np.rint(table * step).astype(np.int64) for table in (weights, transitions))
    rows = {key: {str(tag): int(row[tag]) for tag in row.nonzero()[0]}
            for key, index in {"": 0, **vocabulary}.items() if (row := scores[index]).any() or key == ""}
    model = {"schema": SCHEMA, "source_revision": REVISION, "license": "CC BY-SA 4.0",
             "tags": labels, "weights": rows, "transitions": edges.tolist(), "arcs": arcs}
    return compress(canonical(model), mtime=0)


def span_retention(model, predict):
    """A syntax word boundary may rule out a gold semantic span."""
    result = Counter()
    source = ROOT / "data/v15_sequence_dev.tsv"
    for _, _, text, tags, _ in annotated(source):
        ends = {0, *(last for _, last, _ in predict(text, model))}
        for role, first, last in tagged_spans(tags):
            result["roles"] += 1
            result[role + "_total"] += 1
            hit = first in ends and last in ends
            result["within_word_boundaries"] += hit
            result[role + "_within_word_boundaries"] += hit
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source_dir", type=Path)
    parser.add_argument("--existing-model", type=Path, required=True)
    parser.add_argument("--model", type=Path, required=True)
    parser.add_argument("--receipt", type=Path, required=True)
    args = parser.parse_args()
    wall, cpu = perf_counter(), process_time()
    source = {key: (args.source_dir / key).read_bytes() for key in HASHES}
    if {key: sha256(data).hexdigest() for key, data in source.items()} != HASHES:
        raise ValueError("Unexpected UD file identities")
    train, dev = [word_annotations(source[f"zh_gsd-ud-{split}.conllu"].decode()) for split in ("train", "dev")]
    labels = ("I", *sorted({tag for sentence in train for _, tag, _ in sentence}))
    label_ids = {tag: idx for idx, tag in enumerate(labels)}
    label_ids.update({tag: label_ids["X"] for s in dev for _, tag, _ in s if tag not in label_ids})
    training = list(corpus_rows(train, label_ids))
    valid_dev = list(corpus_rows(dev, label_ids))
    dev = [sentence for sentence in dev if len(text := "".join(word for word, _, _ in sentence)) <= 512
           and not any(char.isspace() for char in text)]
    counts = Counter(key for _, sentence, _ in training for row in sentence for key in row)
    vocab = {key: index for index, key in enumerate(sorted(key for key, count in counts.items() if count >= 2), 1)}
    def transform(rows):
        return np.asarray([[vocab.get(key, 0) for key in row] for row in rows], dtype=np.int32)
    prepared = [(transform(rows), labels) for _, rows, labels in training]
    dev_feats = [transform(rows) for _, rows, _ in valid_dev]
    model_bytes = args.existing_model.read_bytes()
    if sha256(model_bytes).hexdigest() != "9fcc97e4c2eece5a697cbac537025d3697eec802c4dd6ceb08638aa2e5ebf43c":
        raise ValueError("Expected the fixed v0.15 UD lattice artifact")
    existing = json.loads(model_bytes)
    downstream = {"sentences": dev, "arcs": existing["arcs"]}
    baseline = score(dev, [segment(text, existing) for text, _, _ in valid_dev], existing["arcs"])
    tokenwise, *_ = fit(prepared, dev_feats, vocab, labels, downstream, structured=False)
    structured, weights, edges, step = fit(prepared, dev_feats, vocab, labels, downstream, structured=True)
    document = model_document(vocab, labels, weights, edges, step, existing["arcs"])
    digest = sha256(document).hexdigest()
    args.model.write_bytes(document)
    exported = load_character_model(args.model, digest)
    exported_scores = score(dev, [character_words(text, exported) for text, _, _ in valid_dev], exported["arcs"])
    print("exported", exported_scores, digest, flush=True)
    variants = {"tokenwise_characters": tokenwise, "character_transition_decode": structured}
    args.receipt.write_bytes(canonical({"scope": "PUBLIC_UD_DEVELOPMENT", "source_revision": REVISION,
                                      "source_sha256": HASHES, "train": len(training), "dev": len(dev),
                                      "seed": SEED, "features": len(vocab), "numpy": np.__version__,
                                      "fixed_word_lattice": baseline, "variants": variants,
                                      "exported_structured_six_epoch": exported_scores,
                                      "author_decision_span_boundary_retention": {
                                          "lattice": span_retention(existing, segment),
                                          "character": span_retention(exported, character_words),
                                      },
                                      "artifact_sha256": digest, "artifact_bytes": len(document),
                                      "wall_seconds": perf_counter() - wall, "cpu_seconds": process_time() - cpu,
                                      "peak_rss_kib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss}))


if __name__ == "__main__":
    main()
