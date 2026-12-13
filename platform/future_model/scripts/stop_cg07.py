"""Independent flat enumeration of second stage actions for CG06 synthetic channels."""

from fractions import Fraction as F
from itertools import product
from psychohistory.goal_stop import correlated_repeat


def verify():
    rows = [(F(9, 10), 0, F(1, 20), F(1, 20))] * 2 + [(0, F(9, 10), F(1, 20), F(1, 20))] * 2
    for labels, cost in product(("AABB", "ABCD"), (F(2, 5), F(4, 5))):
        threshold = 1 - cost / F(9, 5)
        for rho in (F(0), F(1, 2), F(1), threshold - F(1, 1000), threshold, threshold + F(1, 1000)):
            risk, forced, choices = correlated_repeat([F(1, 4)] * 4, labels, rows, 10, 2, cost, rho)

            # Known category is optimal after either informative answer. In the
            # four-class task even the best posterior label costs at least five.
            def loss(s, a):
                return 2 if a >= 2 or labels == "ABCD" else 10 * int(s // 2 != a)

            def branch(s, a, repeat):
                if not repeat:
                    return loss(s, a)
                return cost + rho * loss(s, a) + (1 - rho) * sum(p * loss(s, b) for b, p in enumerate(rows[s]))

            plans = [
                cost + sum(rows[s][a] * branch(s, a, plan[a]) for s, a in product(range(4), repeat=2)) / 4
                for plan in product((False, True), repeat=4)
            ]
            assert min(plans) == forced and risk == min(2, forced)
            assert (choices[2] == "repeat") == (labels == "AABB" and rho < threshold)
            yield [labels, str(cost), str(rho), str(risk), str(forced), choices[2]]


if __name__ == "__main__":
    import json

    print(json.dumps(list(verify())))
