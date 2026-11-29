"""Offline Chinese word, tag and dependency candidates for research."""
from unicodedata import category

RADIUS = 12
MAX_CHARS = 512
UNKNOWN = {"PUNCT": "PUNCT", "NUMBER": "NUM", "LATIN": "X"}


def shape(word):
    if all(char.isdecimal() for char in word):
        return "NUMBER"
    if all(category(char)[0] in "PS" for char in word):
        return "PUNCT"
    if word.isascii() and word.isalpha():
        return "LATIN"
    return "HAN"


def options(text, start, vocabulary, unknown, morphology):
    char_type = shape(text[start])
    for end in range(start + 1, min(len(text), start + 8) + 1):
        word = text[start:end]
        entry = vocabulary.get(word)
        if entry:
            yield end, entry
    end = start + 1
    if char_type in ("NUMBER", "LATIN"):
        while end < len(text) and shape(text[end]) == char_type:
            end += 1
    word = text[start:end]
    if word not in vocabulary or len(word) > 8:
        yield end, {UNKNOWN[char_type]: -6.0} if char_type in UNKNOWN else unknown
    if morphology and char_type == "HAN":
        for length in (2, 3):
            last = start + length
            if last > len(text):
                break
            word = text[start:last]
            if shape(word[-1]) != "HAN":
                break
            if word in vocabulary:
                continue
            left = morphology["first"].get(word[0], {})
            right = morphology["last"].get(word[-1], {})
            scores = {tag: score + right[tag] + morphology["offset"][str(length)]
                      for tag, score in left.items() if tag in right}
            if scores:
                yield last, scores


def segment(text, model, *, greedy=False):
    """Viterbi decode a word lattice with lexical scores and tag transitions."""
    if not text or len(text) > MAX_CHARS or any(char.isspace() for char in text):
        raise ValueError("Expected a bounded, compact sentence")
    vocabulary, unknown = model["lexicon"], model["unknown"]
    if greedy:
        path, first = [], 0
        while first < len(text):
            end, scores = max(options(text, first, vocabulary, unknown, None), key=lambda item: item[0])
            path.append((first, end, max(scores, key=scores.get)))
            first = end
        return path
    positions = [dict() for _ in range(len(text) + 1)]
    positions[0]["^"] = (0.0, 0, "")
    for first in range(len(text)):
        previous = positions[first]
        if not previous:
            continue
        for end, scores in options(text, first, vocabulary, unknown, model.get("morphology")):
            target = positions[end]
            for tag, lexical in scores.items():
                score, predecessor = max((value[0] + model["transitions"].get(prev, {}).get(tag, -6.0), prev)
                                         for prev, value in previous.items())
                score += lexical
                if tag not in target or score > target[tag][0]:
                    target[tag] = score, first, predecessor
    path = []
    end = len(text)
    tag = max(positions[end], key=lambda tag: positions[end][tag][0]
              + model["transitions"].get(tag, {}).get("$", -6.0))
    while end:
        _, first, prev = positions[end][tag]
        path.append((first, end, tag))
        end, tag = first, prev
    return path[::-1]


def arc_options(tags, child):
    return [0, *(p for p in range(max(1, child - RADIUS), min(len(tags), child + RADIUS + 1)) if p != child)]


def arc_features(tags, child, head):
    if not head:
        return (f"root:{tags[child]}", f"root_near:{tags[child]}:{min(child, 6)}",
                f"root_prev:{tags[child - 1]}")
    direction = "<" if head < child else ">"
    distance = min(abs(head - child), 6)
    child_tag, head_tag = tags[child], tags[head]
    return (f"d:{direction}:{distance}", f"pair:{child_tag}:{head_tag}:{direction}",
            f"child:{child_tag}:{direction}:{distance}", f"parent:{head_tag}:{direction}:{distance}",
            f"near:{child_tag}:{tags[child + (1 if head > child else -1)]}:{direction}:{distance}")


def rank_heads(tags, weights):
    return [{head: sum(weights.get(key, 0.0) for key in arc_features(tags, child, head))
             for head in arc_options(tags, child)} for child in range(1, len(tags))]


def rooted_heads(scores):
    """Greedy cycle repair over ranked arcs with one root. Scores need not be probabilities."""
    ranked = [sorted(row, key=lambda parent: (-row[parent], parent)) for row in scores]
    if len(scores) == 1:
        return (0,)
    root = max(range(1, len(scores) + 1), key=lambda child:
               scores[child - 1][0] - next((scores[child - 1][p] for p in ranked[child - 1] if p), 0))
    heads = [0, *(next(p for p in row if p) for row in ranked)]
    heads[root] = 0
    reached = {root}
    while len(reached) < len(scores):
        while added := {child for child in range(1, len(heads)) if heads[child] in reached} - reached:
            reached.update(added)
        if len(reached) == len(scores):
            break
        # At least one neighbouring pair crosses the reached frontier and all
        # adjacent arcs are available. Connect a todo node via the best loss.
        choices = [(scores[child - 1][heads[child]] - score, child, parent)
                   for child in range(1, len(heads)) if child not in reached
                   for parent, score in scores[child - 1].items() if parent in reached]
        _, child, parent = min(choices)
        heads[child] = parent
        reached.add(child)
    return tuple(heads[1:])


def parse_syntax(text, model):
    path = segment(text, model)
    scores = rank_heads(("ROOT", *(tag for _, _, tag in path)), model["arcs"])
    return [{"start": first, "end": end, "source": text[first:end], "upos": tag, "head": head}
            for (first, end, tag), head in zip(path, rooted_heads(scores))]
