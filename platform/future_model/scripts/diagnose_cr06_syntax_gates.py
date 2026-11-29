"""Measure the cost of requiring predicted quantities to align to syntax words."""
from collections import Counter
from hashlib import sha256
import json

from psychohistory.decision_parser_registry import _ground
from psychohistory.decision_sequence_language import load_sequence, _quantity_span
from psychohistory.decision_syntax_characters import character_words, load_character_model
from psychohistory.decision_syntax_zh import segment
from train_v15_sequence import ROOT, annotated, composed_metrics, tagged_spans

CHAR_HASH = "61d50691a7d9aa11f1c66c1a7bdaa70b95d1ee0bd6e7c38a6e0494e13de0e33b"
LATTICE_HASH = "9fcc97e4c2eece5a697cbac537025d3697eec802c4dd6ceb08638aa2e5ebf43c"
SEMANTIC_HASH = "d9be4da83b893b1c6a2006bc6bb769c3549c013e2fe3f65fa0f3cdd657141fd5"
KEYS = ("frames", "anchor_recall", "required_frame_exact", "combined_scope_exact",
        "extra_anchors", "hard_false_proposal", "hard_miss")


def boundaries(text, words):
    cursor = 0
    edges = {0}
    for start, end, _ in words:
        assert start == cursor < end <= len(text)
        edges.add(end)
        cursor = end
    assert cursor == len(text)
    return edges


def measure(rows, hybrid, segmenters):
    raw = {}
    for _, _, text, _, _ in rows:
        candidates = hybrid(text)
        try:
            _ground(text, candidates)
        except ValueError:
            candidates = []
        raw[text] = candidates
    edges = {text: {name: boundaries(text, predict(text)) for name, predict in segmenters.items()} for text in raw}

    def score(predict):
        result = composed_metrics(rows, predict)
        return {key: result[key] for key in KEYS}

    def aligned(item, allowed):
        start, end = _quantity_span(item)
        return start in allowed and end in allowed

    characters = sum(map(len, raw))
    result = {"ungated": score(raw.__getitem__),
              "granularity": {name: {"characters": characters,
                                     "words": sum(len(row[name]) - 1 for row in edges.values())}
                              for name in segmenters}}
    for name in (*segmenters, "either_segmentation"):
        gold = Counter()
        allowed = {text: ([word_edges[name]] if name in word_edges else list(word_edges.values()))
                   for text, word_edges in edges.items()}
        for _, _, text, tags, _ in rows:
            for role, start, end in tagged_spans(tags):
                gold["all_total"] += 1
                gold[role + "_total"] += 1
                if any(start in edge and end in edge for edge in allowed[text]):
                    gold["all_aligned"] += 1
                    gold[role + "_aligned"] += 1

        def gated(text):
            return [item for item in raw[text] if any(aligned(item, edge) for edge in allowed[text])]

        result[name] = {"gold_alignment": dict(gold), "gated": score(gated)}
    return result


def main():
    char_model = load_character_model(ROOT / "models/v15_ud_characters.json.gz", CHAR_HASH)
    lattice_bytes = (ROOT / "models/v15_ud_zh.json").read_bytes()
    assert sha256(lattice_bytes).hexdigest() == LATTICE_HASH
    lattice_model = json.loads(lattice_bytes)
    model = load_sequence((ROOT / "models/v15_sequence_zh.json").read_bytes(), SEMANTIC_HASH)
    segmenters = {"character": lambda text: character_words(text, char_model),
                  "lattice": lambda text: segment(text, lattice_model)}
    output = {}
    for name in ("v15_sequence_dev.tsv", "cr01_sequence_dev.tsv"):
        path = ROOT / "data" / name
        output[name] = {"sha256": sha256(path.read_bytes()).hexdigest(),
                        **measure(annotated(path), model.hybrid_readings, segmenters)}
    print(json.dumps({"model_sha256": [CHAR_HASH, LATTICE_HASH, SEMANTIC_HASH], "dev": output},
                     ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
