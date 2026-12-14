"""Finite, positive, range-restricted joins. Explicit negatives never fire."""
from dataclasses import dataclass
from itertools import combinations

TYPES = {"depends": ("task", "task"), "needs": ("task", "task"),
         "serves": ("task", "goal"), "supports": ("task", "goal")}
RULES = (
    (("needs", "?x", "?y"), ("depends", "?x", "?y")),
    (("needs", "?x", "?z"), ("needs", "?x", "?y"), ("depends", "?y", "?z")),
    (("supports", "?x", "?g"), ("serves", "?x", "?g")),
    (("supports", "?y", "?g"), ("needs", "?x", "?y"), ("serves", "?x", "?g")),
)


@dataclass
class Closure:
    proof: dict
    negatives: dict

    def status(self, atom):
        return ("UNKNOWN", "PROVED", "REFUTED", "CONFLICT")[
            (atom in self.proof) + 2 * (atom in self.negatives)]


def derive(types, assertions, target=None):
    """Rebuild on edits. Goal slicing by predicate preserves all relevant rules."""
    wanted = {target} if target else set(TYPES)
    if not wanted <= TYPES.keys():
        raise ValueError("relation")
    for _ in TYPES:
        for head, *body in RULES:
            if head[0] in wanted:
                wanted.update(term[0] for term in body)
    result = Closure({}, {})
    if len(types) > 24 or len(assertions) > 128:
        raise ValueError("graph limit")
    for atom, positive, source in assertions:
        name, *args = atom
        if tuple(types.get(a) for a in args) != TYPES.get(name) or not source:
            raise ValueError("typed source required")
        if name in wanted:
            table = result.proof if positive else result.negatives
            table.setdefault(atom, []).append(source)
    budget = 200000
    while True:
        before = len(result.proof)
        for index, (head, *body) in enumerate(RULES):
            if head[0] not in wanted:
                continue
            rows = [({}, [])]
            for name, *variables in body:
                joined = []
                for env, path in rows:
                    for atom in result.proof:
                        budget -= 1
                        if budget < 0:
                            raise ValueError("join limit")
                        if atom[0] != name or result.status(atom) != "PROVED":
                            continue
                        binding = env.copy()
                        if all(binding.setdefault(k, v) == v for k, v in zip(variables, atom[1:])):
                            joined.append((binding, path + [atom]))
                rows = joined
            for env, path in rows:
                atom = (head[0], *(env[k] for k in head[1:]))
                result.proof.setdefault(atom, [f"rule/{index}", *path])
        if len(result.proof) == before:
            return result


def portfolios(costs, limits, closure):
    """All maximal feasible sets under inclusion, no implicit utility."""
    if not 1 <= len(costs) <= 10:
        raise ValueError("portfolio limit")
    edges = [(x, y) for p, x, y in closure.proof if p == "needs"]
    if any(x == y or closure.status(("needs", x, y)) != "PROVED" for x, y in edges):
        raise ValueError("unresolved prerequisite")
    best = []
    for size in range(len(costs), -1, -1):
        for group in combinations(sorted(costs), size):
            if any(set(group) <= set(row["tasks"]) for row in best):
                continue
            if any(x in group and y not in group for x, y in edges):
                continue
            spent = [sum(costs[x][i] for x in group) for i in range(2)]
            if all(a <= b for a, b in zip(spent, limits)):
                best.append(dict(tasks=list(group), spent=spent,
                                 displaced=sorted(set(costs).difference(group))))
    return best


@dataclass(frozen=True)
class Method:
    key: str
    inputs: tuple
    output: str
    formula: str
    condition: str
    failure: str
    source: str = "CG06/finite-set arithmetic/1"
    units: tuple = ("CNY", "min")


METHODS = (
    Method("joint-sum/1", ("costs",), "totals", "sum_i x[i,d]",
           "同周期整数资源，可加且无重叠", "重复任务或币种不明"),
    Method("gap/1", ("limits", "totals"), "deficit", "max(0,total[d]-limit[d])",
           "两个独立闭上界", "资源可兑换或开放上界"),
    Method("maximal-sets/1", ("costs", "limits", "closure"), "bundles",
           "maximal_by_inclusion(S: needs(S)<=S and sum(S)<=limits)",
           "最多10项，依赖无环", "不能据此判断分日可行或偏好最优"),
    Method("opportunity/1", ("bundles", "scores"), "opportunity",
           "max_S sum(v) - max_{S contains x} sum(v)",
           "同一用户明确给出可加非负分值，仅限当前时间窗", "缺值、相互作用或强制选择不可行",
           units=("points",)),
    Method("absolute-error/1", ("feedback",), "errors", "abs(observed-original)",
           "同一任务、单位及初值", "无已知观察或反事实"),
)


def calculate(inputs, goals, available=METHODS):
    """Back-chain to unique producers. No dynamic imports or code in cards."""
    from dataclasses import asdict
    values = dict(inputs)
    plan = []
    visiting = set()

    def resolve(key):
        if key in values:
            return values[key]
        choices = [m for m in available if m.output == key and m in METHODS]
        if len(choices) != 1 or key in visiting:
            raise ValueError("method unavailable")
        card, = choices
        visiting.add(key)
        args = [resolve(dep) for dep in card.inputs]
        if key == "totals":
            out = [sum(pair[i] for pair in args[0].values()) for i in range(2)]
        elif key == "deficit":
            out = [max(0, t-l) for l, t in zip(*args)]
        elif key == "bundles":
            out = portfolios(*args)
        elif key == "opportunity":
            bundles, scores = args
            if any(type(v) is not int or v < 0 for v in scores.values()):
                raise ValueError("invalid scores")
            ranked = [(sum(scores[t] for t in b["tasks"]), b["tasks"]) for b in bundles]
            optimum = max(value for value, _ in ranked)
            losses = {}
            for task in scores:
                forced = [v for v, tasks in ranked if task in tasks]
                losses[task] = optimum-max(forced) if forced else None
            out = dict(best=optimum, witnesses=[s for v, s in ranked if v == optimum], losses=losses)
        else:
            out = [abs(f["observed"] - f["original"]) for f in args[0]]
        visiting.remove(key)
        values[key] = out
        plan.append(dict(method=asdict(card), result=out))
        return out

    for goal in goals:
        resolve(goal)
    return values, plan


def package_bytes(cards=METHODS):
    """Canonical offline content. A digest authenticates nothing without a trusted local pin."""
    import json
    from dataclasses import asdict
    return json.dumps({"schema": "cg06-methods/1", "cards": [asdict(m) for m in cards]},
                      sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()


@dataclass(frozen=True)
class Catalog:
    revision: int = 0
    cards: tuple = METHODS
    denied: frozenset = frozenset()

    def update(self, raw, pin, revision, *, now, expires, revoke=()):
        """Local simulation only. A rollback is a fresh revision retaining old revocations."""
        from hashlib import sha256
        from json import loads
        if (type(raw) is not bytes or len(raw) > 16384 or sha256(raw).hexdigest() != pin
                or type(revision) is not int or revision != self.revision + 1
                or type(now) is not int or type(expires) is not int or not 0 <= now < expires):
            raise ValueError("stale or unpinned package")
        from .horizon import BALANCE
        from .portfolio_language import CARD
        catalog = {m.key: m for m in (*METHODS, BALANCE, CARD)}
        try:
            cards = tuple(catalog[item["key"]] for item in loads(raw)["cards"])
        except (KeyError, TypeError, UnicodeError) as exc:
            raise ValueError("unknown method") from exc
        if (len(set(cards)) != len(cards) or package_bytes(cards) != raw or
                not set(revoke).issubset(catalog)):
            raise ValueError("incompatible package")
        return Catalog(revision, cards, self.denied.union(revoke), expires)

    expires: int | None = None

    def active(self, now):
        if type(now) is not int or now < 0 or self.expires is not None and now >= self.expires:
            return ()
        return tuple(m for m in self.cards if m.key not in self.denied)
