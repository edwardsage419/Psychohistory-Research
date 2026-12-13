"""Public structure and synthetic loss diagnostics. No user probabilities."""

import hashlib
import json
import sys
import unicodedata as ud
from collections import Counter
from fractions import Fraction as F
from itertools import product
from pathlib import Path

from psychohistory.goal_stop import policy


def shared_channel():
    for correct, cost, labels in product((7, 9), (1, 6), ("AABB", "ABCD")):
        a, b = correct * 2, 18 - correct * 2
        weights = ((a, b, 1, 1),) * 2 + ((b, a, 1, 1),) * 2
        choices = sorted(set(labels)) + ["UNKNOWN"]

        def loss(plan):
            return 8 * cost + sum(
                row[j] * (1 if choice == "UNKNOWN" else 10 * (choice != label))
                for label, row in zip(labels, weights)
                for j, choice in enumerate(plan)
            )

        forced = F(min(map(loss, product(choices, repeat=4))), 80)
        channel = tuple(tuple(F(x, 20) for x in row) for row in weights)
        exact = tuple(tuple(int(i == j) for j in range(4)) for i in range(4))
        risk, action, _ = policy(
            [F(1, 4)] * 4,
            labels,
            [("category", F(cost, 10), channel), ("identity", F(6, 5), exact)],
            10,
            1,
            1,
        )
        assert risk == min(1, forced)
        yield dict(
            correct=correct,
            cost=cost,
            labels=labels,
            forced=str(forced),
            risk=str(risk),
            action=action,
            plans=len(choices) ** 4,
        )


def family(tokens):
    result = []
    for surface, pos in tokens:
        if pos == "NUM":
            result.append(("NUM",))
        else:
            for c in ud.normalize("NFKC", surface).casefold():
                if not ud.category(c).startswith(("P", "Z")):
                    result.append(("char", c))
    return tuple(result)


def corpus(folder, split):
    path = folder / f"zh_gsd-ud-{split}.conllu"
    raw = path.read_bytes()
    assert (
        hashlib.sha256(raw).hexdigest()
        == {
            "test": "ff01a3d01d62b623756396085e78bdaeefb7c2b7935a890dde5b18e92712d54f",
            "dev": "09374c8361400861a536ae94a1d7710e1cdd72285c32b9764d94d2d956b4ae02",
        }[split]
    )
    rows = []
    for block in raw.decode().strip().split("\n\n"):
        terms = [
            t.split("\t") for t in block.splitlines() if t.split("\t")[0].isdigit()
        ]
        rows.append(
            (
                "".join(t[1] for t in terms),
                family((t[1], t[3]) for t in terms),
                tuple((t[3], t[6], t[7]) for t in terms),
            )
        )
    counts = Counter(r[1] for r in rows)
    return dict(
        rows=len(rows),
        exact=len(set(r[0] for r in rows)),
        families=len(counts),
        numbers=sum(r[1].count(("NUM",)) for r in rows),
        collisions=sorted(c for c in counts.values() if c > 1),
    ), list(map(set, zip(*rows)))


if __name__ == "__main__":
    folder = Path(sys.argv[1])
    assert (
        hashlib.sha256((folder / "LICENSE.txt").read_bytes()).hexdigest()
        == "899b1804a12ebc090b96339614eede1b64b686721b650a71430b55b5235f7f79"
    )
    test, a = corpus(folder, "test")
    dev, b = corpus(folder, "dev")
    print(
        json.dumps(
            dict(
                test=test,
                dev=dev,
                overlap=[len(x & y) for x, y in zip(a, b)],
                channel=list(shared_channel()),
            ),
            indent=2,
        )
    )
