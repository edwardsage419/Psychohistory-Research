"""Finite local portfolio trials. One shared calendar, separate cash ledgers."""
from dataclasses import dataclass, replace
from .horizon import Window, Job, allocations, check, ledger


@dataclass(frozen=True)
class Account:
    owner: str
    currency: str
    opening: int
    periods: tuple[Window, ...]


def solve(accounts, minutes, assignments, moves=(), *, limit=20000, utility=False):
    """Assignments in topological order. Transfers settle before work, no overdraft."""
    n = len(minutes)
    if not 1 <= n <= 6 or not 1 <= len(accounts) <= 12 or len(assignments) > 20:
        raise ValueError("scope")
    check(*minutes, limit)
    if type(utility) is not bool or limit > 100000:
        raise ValueError("budget")
    books = {}
    for key, a in accounts.items():
        if not key or not a.owner or not a.currency or len(a.periods) != n:
            raise ValueError("account")
        check(a.opening)
        for w in a.periods:
            check(*vars(w).values())
        books[key] = list(a.periods)
    for source, dest, t, price in moves:
        check(t, price)
        if source == dest or source not in books or dest not in books or t >= n:
            raise ValueError("transfer")
        a, b = accounts[source], accounts[dest]
        if (a.owner, a.currency) != (b.owner, b.currency):
            raise ValueError("no exchange or delegation")
        w, v = books[source][t], books[dest][t]
        books[source][t] = replace(w, due=w.due + price)
        books[dest][t] = replace(v, early=v.early + price)
    seen = set()
    upper = 0
    for key, j in assignments:
        check(j.first, j.last, j.minutes, j.price)
        if (key not in books or not j.name or j.name in seen or not set(j.needs) <= seen
                or not j.first <= j.last < n or type(j.mandatory) is not bool):
            raise ValueError("order or task")
        if j.pay_by is not None:
            check(j.pay_by)
            if j.pay_by >= n:
                raise ValueError("deadline")
        if j.split_unit is not None:
            check(j.split_unit)
            if not j.minutes or not j.split_unit or j.minutes % j.split_unit:
                raise ValueError("split")
        if utility:
            check(j.value)
            upper += j.value
        seen.add(j.name)

    zero = (0,) * n

    def evaluate(costs):
        return {k: ledger(accounts[k].opening, windows, costs[k], zero)
                for k, windows in books.items()}

    def search():
        nonlocal steps, merged, pruned, complete
        stack = [(0, dict.fromkeys(books, zero), zero, {}, 0)]
        best = {}
        while stack:
            item = stack.pop()
            if not isinstance(item, tuple):
                nxt = next(item, None)
                if nxt is None:
                    continue
                if steps >= limit:
                    complete = False
                    break
                steps += 1
                stack.append(item)
                if nxt:
                    stack.append(nxt)
                continue
            i, costs, used, plan, score = item
            live = {d for _, j in assignments[i:] for d in j.needs}
            signature = (i, tuple(costs.items()), used,
                         tuple(sorted((k, v[-1][0]) for k, v in plan.items() if k in live)))
            if best.get(signature, -1) >= score:
                merged += 1
                continue
            best[signature] = score
            rows = evaluate(costs)
            if any(not b["feasible"] for b in rows.values()):
                pruned += 1
                continue
            if i == len(assignments):
                yield dict(score=score if utility else None, schedule=plan, used=used, books=rows)
            else:
                stack.append(children(*item))

    def children(i, costs, used, plan, score):
        key, j = assignments[i]
        if not j.mandatory:
            yield i+1, costs, used, plan, score
        if any(d not in plan for d in j.needs):
            return
        start = max([j.first] + [plan[d][-1][0]+1 for d in j.needs])
        if start > j.last:
            return
        for chunks in allocations(replace(j, first=start)):
            work = list(used)
            for t, length in chunks:
                work[t] += length
            if any(x > cap for x, cap in zip(work, minutes)):
                yield False
                continue
            cash = list(costs[key])
            pay = chunks[0][0]
            cash[min(pay, j.pay_by) if j.pay_by is not None else pay] += j.price
            yield (i+1, {**costs, key: tuple(cash)}, tuple(work),
                   {**plan, j.name: chunks}, score + (j.value if utility else 0))

    steps = merged = pruned = 0
    complete = True
    witness = max(search(), key=lambda x: x["score"] or 0, default=None)
    return dict(complete=complete, witness=witness, steps=steps, merged=merged,
                pruned=pruned, authority="NONE", upper_bound=(
                    witness["score"] if complete and witness else upper if utility and not complete else None),
                outcome="PASS" if witness else "FAIL" if complete else "UNKNOWN")


def compare(scenarios, assignments, *, utility=False, limit=1024):
    """Fixed dates, shared job identities. Each scenario specifies additive objectives.

    A scenario is (accounts, minutes, moves, explicit nonnegative vectors).
    No probabilities. Regret applies only to explicitly authorized scalar utility.
    """
    from itertools import product

    check(limit)
    if not 1 <= len(scenarios) <= 8 or len(assignments) > 12 or type(utility) is not bool:
        raise ValueError("scope")
    jobs = {j.name: j for _, j in assignments}
    if len(jobs) != len(assignments) or not jobs:
        raise ValueError("identity")
    optional = [k for k,j in jobs.items() if not j.mandatory]
    dims = len(scenarios[0][3][next(iter(jobs))])
    if not 1 <= dims <= 6 or utility and dims != 1:
        raise ValueError("objectives")
    for accounts, minutes, moves, vectors in scenarios:
        if len(minutes) != len(scenarios[0][1]) or set(vectors) != set(jobs):
            raise ValueError("unaligned scenario")
        for vec in vectors.values():
            if len(vec) != dims:
                raise ValueError("objectives")
            check(*vec)
        for key, j in assignments:
            if (j.first != j.last or j.split_unit is not None or key not in accounts
                    or (accounts[key].owner, accounts[key].currency) !=
                    (scenarios[0][0][key].owner, scenarios[0][0][key].currency)):
                raise ValueError("fixed common assignments required")
        solve(accounts, minutes, assignments, moves, limit=0)
    best = [None]*len(scenarios)
    candidates = []
    examined = 0
    for flags in product((False, True), repeat=len(optional)):
        if examined == limit:
            break
        examined += 1
        chosen = set(jobs) - {k for k, take in zip(optional, flags) if not take}
        if any(not set(jobs[k].needs) <= chosen for k in chosen):
            continue
        fixed = [(k, replace(j, mandatory=True)) for k,j in assignments if j.name in chosen]
        totals = []
        for idx, (accounts, minutes, moves, vectors) in enumerate(scenarios):
            if not solve(accounts,minutes,fixed,moves)["witness"]:
                continue
            vector = tuple(sum(vectors[k][d] for k in chosen) for d in range(dims))
            totals.append(vector)
            if utility:
                best[idx] = max(best[idx] or 0,vector[0])
        if len(totals) == len(scenarios):
            candidates.append(dict(tasks=sorted(chosen), objectives=totals))
    complete = examined == 2**len(optional)
    result = dict(complete=complete, examined=examined, authority="NONE",
                  witness=candidates[0] if candidates else None, pareto=None, regret=None)
    if not complete or not candidates:
        return result

    def dominates(a, b):
        return a != b and all(x >= y for va,vb in zip(a,b) for x,y in zip(va,vb))

    result["pareto"] = [r for r in candidates if not any(
        dominates(s["objectives"],r["objectives"]) for s in candidates)]
    if utility:
        for row in candidates:
            row["regret"] = max(v-s[0] for v,s in zip(best,row["objectives"]))
        result["regret"] = min(r["regret"] for r in candidates)
        result["opportunity"] = {k: [
            v - max(scores) if (scores := [r["objectives"][i][0] for r in candidates
                                           if k in r["tasks"]]) else None
            for i,v in enumerate(best)] for k in jobs}
    return result
