"""Fit lattice segmentation, UPOS and dependency arcs on pinned public UD Chinese GSD."""
import argparse
from collections import Counter, defaultdict
from hashlib import sha256
import json
from math import log
from pathlib import Path
from random import Random
import resource
from time import perf_counter, process_time

from psychohistory.decision_syntax_zh import arc_features, arc_options, parse_syntax, rank_heads, rooted_heads, segment, shape
from train_v14_ud import HASHES, PREFIX, REVISION, assess, canonical, read_annotations
from train_v15_sequence import AveragedWeights


def word_annotations(source):
    sentences, tokens = [], []
    for line in source.splitlines() + [""]:
        if line and not line.startswith("#"):
            fields = line.split("\t")
            if fields[0].isdecimal():
                tokens.append((fields[1], fields[3], int(fields[6])))
        elif not line and tokens:
            sentences.append(tokens)
            tokens = []
    return sentences


def fit_lattice(sentences):
    lexicon, tags, transitions = defaultdict(Counter), Counter(), defaultdict(Counter)
    for sentence in sentences:
        left = "^"
        for word, tag, _ in sentence:
            lexicon[word][tag] += 1
            tags[tag] += 1
            transitions[left][tag] += 1
            left = tag
        transitions[left]["$"] += 1
    # Lexical tag likelihood and word frequency, calibrated against a smoothed
    # tag transition. Unknown single-character words retain common open tags.
    words = {word: {tag: round(log((count + 0.2) / (tags[tag] + 16)) + 0.8 * (len(word) - 1), 6)
                    for tag, count in counts.items()}
             for word, counts in lexicon.items() if len(word) == 1 or (len(word) <= 8 and counts.total() >= 2)}
    return {
        "lexicon": words,
        "unknown": {tag: -9.0 for tag in ("NOUN", "PROPN", "VERB", "ADJ")},
        "transitions": {left: {tag: round(log((count + 0.5) / (row.total() + (len(tags) + 1) / 2)), 6)
                               for tag, count in row.items()} for left, row in transitions.items()},
    }


def fit_morphology(sentences):
    tags = {"NOUN", "PROPN", "VERB", "ADJ"}
    ends = {"first": defaultdict(Counter), "last": defaultdict(Counter)}
    for sentence in sentences:
        for word, tag, _ in sentence:
            if tag in tags and len(word) >= 2 and shape(word) == shape(word[0]) == shape(word[-1]) == "HAN":
                ends["first"][word[0]][tag] += 1
                ends["last"][word[-1]][tag] += 1
    return {side: {char: {tag: round(log((count + 0.5) / (row.total() + 2)), 6)
                         for tag, count in row.items() if count >= 2} for char, row in counts.items()
                   if max(row.values()) >= 2} for side, counts in ends.items()}


def fit_arcs(sentences, epochs):
    rng = Random(1529)
    weights = AveragedWeights()
    rows = list(sentences)
    for _ in range(epochs):
        rng.shuffle(rows)
        for tags, targets in rows:
            for child, gold in enumerate(targets, 1):
                options = arc_options(tags, child)
                if gold in options:
                    feats = {head: arc_features(tags, child, head) for head in options}
                    predicted = max(options, key=lambda head: sum(weights.values.get(key, {}).get("a", 0)
                                                                  for key in feats[head]))
                    if predicted != gold:
                        for key in feats[gold]:
                            weights.adjust(key, "a", 1)
                        for key in feats[predicted]:
                            weights.adjust(key, "a", -1)
                weights.step += 1
    return {key: values["a"] for key, values in weights.average().items()}


def evaluate(model, sentences):
    scores = {name: Counter(sentences=0, skipped=0) for name in ("greedy", "lattice", "gold_pos_local", "gold_pos_tree")}
    for sentence in sentences:
        text = "".join(word for word, _, _ in sentence)
        if not text or len(text) > 512 or any(char.isspace() for char in text):
            for row in scores.values():
                row["skipped"] += 1
            continue
        first = 0
        gold = []
        for word, tag, _ in sentence:
            gold.append((first, first + len(word), tag))
            first += len(word)
        gold_offsets = [(a, b) for a, b, _ in gold]
        heads = tuple(head for _, _, head in sentence)
        tags = ("ROOT", *(tag for _, tag, _ in sentence))
        rankings = rank_heads(tags, model["arcs"])
        local = tuple(max(row, key=row.get) for row in rankings)
        for name, predicted in (("gold_pos_local", local), ("gold_pos_tree", rooted_heads(rankings))):
            scores[name].update(sentences=1, gold_tokens=len(heads), head_exact=sum(
                a == b for a, b in zip(heads, predicted)), complete_tree=heads == predicted)
        syntax = parse_syntax(text, model)
        for name, path in (("lattice", [(row["start"], row["end"], row["upos"]) for row in syntax]),
                           ("greedy", segment(text, model, greedy=True))):
            predicted_offsets = [(a, b) for a, b, _ in path]
            overlap = set(gold_offsets) & set(predicted_offsets)
            row = scores[name]
            row.update(sentences=1, gold_tokens=len(sentence), predicted_tokens=len(path),
                       word_exact=len(overlap), token_and_tag_exact=len(set(gold) & set(path)),
                       complete_segmentation=gold_offsets == predicted_offsets,
                       complete_upos=gold == path)
            if name == "lattice":
                gold_head = {span: gold_offsets[h-1] if h else None for span, h in zip(gold_offsets, heads)}
                predicted_head = {span: predicted_offsets[item["head"]-1] if item["head"] else None
                                  for span, item in zip(predicted_offsets, syntax)}
                matches = sum(gold_head[span] == predicted_head[span] for span in overlap)
                row.update(head_exact=matches, complete_tree=gold_offsets == predicted_offsets and matches == len(heads))
    return scores


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source_dir", type=Path)
    parser.add_argument("--model", type=Path, required=True)
    parser.add_argument("--receipt", type=Path, required=True)
    args = parser.parse_args()
    started, cpu = perf_counter(), process_time()
    source = {name: (args.source_dir / name).read_bytes() for name in HASHES}
    if {name: sha256(raw).hexdigest() for name, raw in source.items()} != HASHES:
        raise ValueError("Data differs from the pinned licensed source")
    train_raw, dev_raw = (source[f"zh_gsd-ud-{split}.conllu"].decode() for split in ("train", "dev"))
    gold_train, train_ids = read_annotations(train_raw)
    gold_dev, dev_ids = read_annotations(dev_raw)
    if train_ids & dev_ids:
        raise ValueError("Train/dev overlap")
    train, dev = map(word_annotations, (train_raw, dev_raw))
    model = {"schema": "ud-zh-lattice-dependency-v1", "license": "CC BY-SA 4.0", "source": PREFIX,
             **fit_lattice(train), "arcs": fit_arcs(gold_train, epochs=3)}
    baseline = evaluate(model, dev)
    morphology = fit_morphology(train)
    experiments = {"closed_vocabulary": baseline}
    for name, offset in (("strict_open", -12.0), ("open", -10.0)):
        trial = {**model, "morphology": {**morphology, "offset": {"2": offset, "3": offset - 1.5}}}
        experiments[name] = evaluate(trial, dev)
    def joint_f1(name):
        metrics = experiments[name]["lattice"]
        return 2 * metrics["token_and_tag_exact"] / (metrics["gold_tokens"] + metrics["predicted_tokens"])
    selected = max(experiments, key=joint_f1)
    if selected != "closed_vocabulary":
        offset = -12.0 if selected == "strict_open" else -10.0
        model["morphology"] = {**morphology, "offset": {"2": offset, "3": offset - 1.5}}
    data = canonical(model)
    args.model.write_bytes(data)
    fixed = json.loads((Path(__file__).resolve().parents[1] / "models/v14_ud_zh_head_rank.json").read_bytes())
    receipt = {"revision": REVISION, "source_sha256": HASHES, "train_sentences": len(train), "dev_sentences": len(dev),
               "artifact_sha256": sha256(data).hexdigest(), "bytes": len(data),
               "fixed_v14_gold_pos": assess(fixed["weights"], gold_dev), "v15": experiments[selected],
               "selected": selected, "selection": "Best joint span-and-UPOS F1 on author-visible UD dev",
               "ablation": {name: {"lattice": result["lattice"], "tagged_f1": joint_f1(name)}
                            for name, result in experiments.items()},
               "wall_seconds": perf_counter() - started, "cpu_seconds": process_time() - cpu,
               "peak_rss_kb": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss}
    args.receipt.write_bytes(canonical(receipt))
    print(json.dumps(receipt["v15"], indent=2))


if __name__ == "__main__":
    main()
