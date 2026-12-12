"""Synthetic family only. Enumerate complete second-stage policies independently."""
from fractions import Fraction as Q
from itertools import product
from psychohistory.goal_stop import policy


def experiment():
    for cost in (Q(2, 5), Q(3, 5), Q(4, 5)):
        rows = [(Q(9, 10), 0, Q(1, 20), Q(1, 20))]*2 + [(0, Q(9, 10), Q(1, 20), Q(1, 20))]*2
        for goal in ("AABB", "ABCD"):
            choices = sorted(set(goal)) + ["UNKNOWN"]
            # Each observation branch chooses an action or a last question.
            # Final questions never reveal more than a category.
            def loss(s, action):
                if action == "UNKNOWN":
                    return 2
                if action == "ask":
                    return cost + (Q(1, 5) if goal == "AABB" else 2)
                return 10 * (action != goal[s])
            for horizon in (1, 2):
                risk, action, _ = policy([Q(1, 4)]*4, goal, [("category", cost, rows)], 10, 2, horizon)
                options = choices + (["ask"] if horizon == 2 else [])
                risks = [[sum(rows[s][r] * loss(s, a) for s in range(4))/4 for a in options] for r in range(4)]
                forced = cost + min(sum(risks[j][i] for j, i in enumerate(plan))
                                    for plan in product(range(len(options)), repeat=4))
                assert risk == min(2, forced)
                yield [str(cost), goal, horizon, str(forced), str(risk), action]


if __name__ == "__main__":
    import json
    print(json.dumps(list(experiment())))
