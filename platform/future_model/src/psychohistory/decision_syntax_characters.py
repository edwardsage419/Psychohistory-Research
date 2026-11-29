"""Pure-Python inference for the locally fitted Chinese character syntax candidate."""
from collections import Counter
from gzip import GzipFile
from hashlib import sha256
import hmac
from io import BytesIO
import json
from pathlib import Path

from .decision_sequence_language import features
from .decision_syntax_zh import MAX_CHARS, rank_heads, rooted_heads

SCHEMA = "ud-zh-character-dependency-v1"
MAX_MODEL_BYTES = 12_000_000


def load_character_model(path, expected_sha256):
    with Path(path).open("rb") as file:
        compressed = file.read(MAX_MODEL_BYTES + 1)
    if len(compressed) > MAX_MODEL_BYTES or not hmac.compare_digest(sha256(compressed).hexdigest(), expected_sha256):
        raise ValueError("Unexpected character syntax model bytes")
    with GzipFile(fileobj=BytesIO(compressed)) as file:
        raw = file.read(MAX_MODEL_BYTES + 1)
    if len(raw) > MAX_MODEL_BYTES:
        raise ValueError("Character syntax model is too large")
    model = json.loads(raw)
    if not isinstance(model, dict) or model.get("schema") != SCHEMA:
        raise ValueError("Unsupported character syntax model")
    return model


def character_words(text, model):
    if not text or len(text) > MAX_CHARS or any(char.isspace() for char in text):
        raise ValueError("Expected a bounded, compact sentence")
    tags, transitions, weights = (model[key] for key in ("tags", "transitions", "weights"))
    states = range(len(tags))
    memory = []
    scores = transitions[-1]
    for index, keys in enumerate(features(text)):
        if index == 0:
            step = {tag: scores[tag] for tag in range(1, len(tags))}
            parents = {}
        else:
            step, parents = {}, {}
            for state in states:
                parent = max(scores, key=lambda tag: scores[tag] + transitions[tag][state])
                parents[state] = parent
                step[state] = scores[parent] + transitions[parent][state]
        for feature, count in Counter(keys).items():
            for tag, weight in weights.get(feature, weights[""]).items():
                tag = int(tag)
                if tag in step:
                    step[tag] += count * weight
        memory.append(parents)
        scores = step
    state = max(scores, key=scores.get)
    starts = []
    for index in range(len(text) - 1, -1, -1):
        if state:
            starts.append((index, tags[state]))
        if index:
            state = memory[index][state]
    starts.reverse()
    ends = [start for start, _ in starts[1:]] + [len(text)]
    return [(first, end, tag) for (first, tag), end in zip(starts, ends)]


def parse(text, model):
    words = character_words(text, model)
    rank = rank_heads(("ROOT", *(tag for _, _, tag in words)), model["arcs"])
    return [{"source": text[first:end], "start": first, "end": end, "upos": tag, "head": head}
            for (first, end, tag), head in zip(words, rooted_heads(rank))]


def main():
    import argparse
    import sys

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("model", type=Path)
    parser.add_argument("sha256")
    args = parser.parse_args()
    try:
        model = load_character_model(args.model, args.sha256)
        text = sys.stdin.buffer.read(MAX_CHARS * 4 + 2).decode().removesuffix("\n")
        tokens = parse(text, model)
    except (OSError, EOFError, ValueError) as error:
        parser.error(str(error))
    print(json.dumps({"authority": "NONE", "head_indexing": "one_based_zero_root", "tokens": tokens},
                     ensure_ascii=False))


if __name__ == "__main__":
    main()
