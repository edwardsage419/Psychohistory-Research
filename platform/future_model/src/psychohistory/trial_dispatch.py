"""Local, non-authoritative second calculation for fixed, mandatory portfolios."""

from .event_graph import Record, Subscriber
from .horizon import BALANCE, robust
from .plan_rules import Catalog, METHODS, calculate
from .portfolio_language import CARD


def dispatch(query, *, catalog=None, now=0, subscriber=None, sequence=0, generation=0):
    """Input is the internal replay output, never a client-submitted result."""
    ir = query.get("semantic_ir", {})
    out = dict(version="cg10/dispatch/1", authority="NONE", status="UNKNOWN", methods=[], trials=[])
    catalog = catalog or Catalog(cards=(CARD, BALANCE, *METHODS))
    active = catalog.active(now)
    if (query.get("authority") != "NONE" or ir.get("qualification") != "unconfirmed"
            or ir.get("version") != "cg09/1" or ir.get("truncated") or not ir.get("results")
            or not ir.get("lexical_complete") or not all(m in active for m in (CARD, BALANCE))):
        return out
    out["methods"] = [CARD.key, BALANCE.key]
    out["catalog_revision"] = catalog.revision
    accounts, calendar = ir["accounts"], ir["calendar"]
    source = query["binding_sha256"]
    method = f"pack:{catalog.revision}:{CARD.key}:{BALANCE.key}"

    def record(uid, kind, resources=()):
        return Record(uid, uid, kind, source, generation, 1, sequence, sequence, sequence, sequence,
                      dependencies=(method,) if kind == "plan" else (), quantities=tuple(resources))

    # Every prefix bounds cumulative expenditure. Late receipts enter the next prefix.
    caps = {f"time:{t}:min": limit for t, limit in enumerate(calendar)}
    fixed = {}
    keys = {}
    for name, account in accounts.items():
        balance = account["opening"]
        for t, w in enumerate(account["periods"]):
            for src, dest, when, amount in ir["moves"]:
                if t == when:
                    balance += amount * ((name == dest) - (name == src))
            balance += w["early"] - w["due"]
            key = keys[name, t] = f"{name}:{t}:{account['currency']}"
            free = balance - w["floor"] - w["reserve"]
            caps[key], fixed[key] = max(0, free), max(0, -free)
            balance += w["late"]
    base = [record(method, "method"), record("limits", "capacity", caps.items()),
            record("fixed", "plan", fixed.items())]
    for i, (assignments, solution) in enumerate(zip(ir["assignments"], ir["results"], strict=True)):
        rows, periods, costs = base.copy(), {}, {}
        precedence = True
        for item in assignments:
            j = item["job"]
            t = j["first"]
            if t != j["last"] or not j["mandatory"] or j["split_unit"] or j["pay_by"] is not None:
                return out
            precedence &= all(dep in periods and periods[dep] < t for dep in j["needs"])
            periods[j["name"]] = t
            costs[j["name"]] = (j["price"], j["minutes"])
            needs = [(keys[item["account"], k], j["price"]) for k in range(t, len(calendar))]
            rows.append(record("task:"+j["name"], "plan", [*needs, (f"time:{t}:min", j["minutes"])]))
        engine = subscriber if subscriber and len(ir["results"]) == 1 else Subscriber()
        view = engine.refresh(rows, generation, sequence)
        gaps = {k: v for row in view["plans"].values() for k, v in row.items() if v is None or v > 0}
        check = "FAIL" if gaps or not precedence else "PASS"
        trial = dict(world=i, schedule=solution["outcome"], prefix=check, gaps=gaps,
                     precedence=precedence, dependencies=[method, source], authority="NONE")
        # Only compare the same scope. Never pool separate accounts.
        names = {a["account"] for a in assignments}
        if len(calendar) == len(names) == 1 and costs:
            name = next(iter(names))
            if accounts[name]["currency"] == "CNY" and not fixed[keys[name, 0]]:
                try:
                    _, path = calculate(dict(costs=costs, limits=[caps[keys[name, 0]], calendar[0]]),
                                        ["deficit"], active)
                    trial["local_resource_path"] = path
                except ValueError:
                    trial["local_resource_path"] = "UNAVAILABLE"
        out["trials"].append(trial)
    from .goal_stop import necessary
    # Diagnostic within enumerated worlds only. Never authorizes unconditional claims.
    targets = {a["job"]["name"] for group in ir["assignments"] for a in group}
    partitions = {name: [next((a["source"] for a in group if a["job"]["name"] == name), None)
                         for group in ir["assignments"]] for name in sorted(targets)}
    out["within_worlds"] = necessary([r["schedule"] for r in out["trials"]], partitions,
                                      complete=all(r["complete"] for r in ir["results"]))
    answers = {r[k] for r in out["trials"] for k in ("schedule", "prefix")}
    out["status"] = next(iter(answers)) if len(answers) == 1 else "UNKNOWN"
    out["disagreement"] = any(r["schedule"] != r["prefix"] for r in out["trials"])
    return out


def alternatives(scope, initial, windows, jobs, scenarios, *, catalog, now):
    """Explicit scored alternatives only. No synthetic scores, no implicit pooling."""
    active = catalog.active(now)
    if BALANCE not in active or not any(m.output == "opportunity" for m in active):
        return {"status": "UNKNOWN", "authority": "NONE"}
    from .horizon import opportunity
    result = opportunity(scope, initial, windows, jobs, carry=True, limit=5000)
    if scenarios:
        result["robust"] = robust(scope, scenarios, jobs, carry=True)
    return result


def compare_plans(scenarios, assignments, *, catalog, now, additive=False):
    """Pareto across explicit scenarios. Sensitivity is per-scenario change in optimal sets."""
    from .portfolio import compare
    cards = catalog.active(now)
    if CARD not in cards or additive and not any(m.output == "opportunity" for m in cards):
        return dict(authority="NONE", status="UNKNOWN")
    result = compare(scenarios, assignments, utility=additive)
    if result["complete"]:
        fronts = [compare([scenario], assignments, utility=additive)["pareto"] for scenario in scenarios]
        sets = [sorted(r["tasks"] for r in front or []) for front in fronts]
        result.update(scenario_fronts=sets, sensitive=any(s != sets[0] for s in sets))
    return result
