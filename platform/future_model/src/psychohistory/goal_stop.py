"""Finite known likelihoods only. No defaults for people or learned preferences."""
from collections import defaultdict
from fractions import Fraction as Q
from functools import lru_cache


def policy(prior, labels, questions, wrong, unknown, depth):
    """Questions are (name, cost, likelihood rows by state). Stop wins ties."""
    if (not 1 <= len(prior) == len(labels) <= 8 or not 0 <= depth <= 3
            or len(questions) > 4 or sum(prior) != 1):
        raise ValueError("scope")
    numbers = [*prior, wrong, unknown]
    names = {"UNKNOWN", "decide"}
    for name, cost, rows in questions:
        if (name in names or len(rows) != len(prior) or not 1 <= len(rows[0]) <= 6 or
                any(sum(row) != 1 or len(row) != len(rows[0]) for row in rows)):
            raise ValueError("likelihood")
        names.add(name)
        numbers.extend([cost, *(x for row in rows for x in row)])
    if any(type(x) not in (int, Q) or x < 0 for x in numbers):
        raise ValueError("nonnegative exact inputs only")

    @lru_cache(None)
    def solve(p, horizon):
        mass = defaultdict(Q)
        for label, weight in zip(labels, p):
            mass[label] += weight
        winner = max(mass, key=mass.get)
        risk = wrong * (1-mass[winner])
        best = (unknown, "UNKNOWN", {}) if unknown <= risk else (risk, "decide", {"label": winner})
        if horizon:
            for name, cost, rows in questions:
                children = {}
                for answer, likelihood in enumerate(zip(*rows)):
                    joint = tuple(a*b for a, b in zip(p, likelihood))
                    if prob := sum(joint):
                        child = solve(tuple(Q(x, prob) for x in joint), horizon-1)
                        cost += prob * child[0]
                        children[answer] = child
                if cost < best[0]:
                    best = cost, name, children
        return best

    return solve(tuple(prior), depth)


def correlated_repeat(prior, labels, rows, wrong, unknown, cost, rho):
    """Two readings of one source. Second channel copies with probability rho.

    Synthetic exact inputs only. No default likelihoods for a real conversation.
    """
    if type(rho) not in (int,Q) or not 0 <= rho <= 1:
        raise ValueError("correlation")
    baseline = policy(prior,labels,[("read",cost,rows)],wrong,unknown,0)
    risk = cost
    children = {}
    for a,column in enumerate(zip(*rows)):
        joint = [x*y for x,y in zip(prior,column)]
        prob = sum(joint)
        if not prob:
            continue
        conditional = [[rho*(a==b)+(1-rho)*p for b,p in enumerate(row)] for row in rows]
        child = policy([Q(x,prob) for x in joint],labels,[("repeat",cost,conditional)],wrong,unknown,1)
        children[a] = child[1]
        risk += prob*child[0]
    return min(risk,baseline[0]), risk, children
