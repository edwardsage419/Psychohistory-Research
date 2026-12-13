"""Projection of the typed chart. Completeness is relative to supported productions."""

from fractions import Fraction
import re

from .decision_quantities import unit_scale


def interval(q):
    from .semantic_compiler import TIME

    if (
        not q
        or q["qualifier"] in ("约", "大约")
        or q["qualifier"]
        and re.search("[至到~]", q["surface"].removeprefix(q["qualifier"]))
    ):
        return None, None
    scale = unit_scale(TIME[q["unit"]])[1] if q["dimension"] else q["scale"]
    lo, hi = (
        None if q[k] is None else Fraction(str(q[k])) * scale
        for k in ("lower", "upper")
    )
    if lo is not None and hi is not None and hi < lo:
        return None, None
    return lo, hi


def compare(cap, costs):
    lower, upper = interval(cap)
    bounds = list(map(interval, costs))
    if (
        lower is not None
        and all(b is not None for a, b in bounds)
        and sum(b for a, b in bounds) <= lower
    ):
        return "P"
    if upper is not None and all(a is not None for a, b in bounds):
        infimum = sum(a for a, b in bounds)
        strict = cap["qualifier"] == "少于" or any(
            q["qualifier"] == "超过" for q in costs
        )
        if infimum > upper or strict and infimum == upper:
            return "F"
    return "U"


def annotate(result, sources, turns, confirm):
    from .semantic_compiler import BOUNDED as AMOUNT, CONTROL, QUESTION, WINDOW

    ir = result["semantic_ir"]
    frame = ir["frame"]
    names = list(frame["costs"])
    bindings, nodes, obligations = [], [], []
    unresolved = bool(ir["unexplored_from"])
    for e in ir["events"]:
        text = e["text"]
        args = e.get("bindings", [])

        # Ground an obligation in the fragment, including retained evidence
        # that cannot authorize a computation.
        def obligation(role, term, owners, state="bound", position=None):
            start = text.find(term) if position is None else position
            if start < 0:
                return
            start += e["span"][0]
            obligations.append(
                dict(
                    role=role,
                    event=e["id"],
                    surface=term,
                    span=[start, start + len(term)],
                    owners=owners,
                    state=state,
                )
            )

        obligation(
            "fact",
            text,
            [],
            "retained" if e.get("blocked") or e["kind"] == "unverified" else "bound",
        )
        if "args" in e:
            for role, name in zip(("subject", "object"), e["args"]):
                obligation(role, name, e["args"])
        for match in AMOUNT.finditer(text):
            owners = [q["subject"] for q in args if q["surface"] == match[0]]
            state = "bound" if len(owners) == 1 else "unparsed"
            obligation("unit", match["unit"], owners, state, match.start("unit"))
            if match["qual"]:
                obligation(
                    "operator", match["qual"], owners, state, match.start("qual")
                )
            if any(q["surface"] == match[0] and q["amount"] is None for q in args):
                obligation("unknown", match[0], owners, "retained", match.start())
        for q in args:
            if q["subject"] != "@pool":
                obligation("subject", q["subject"], [q["subject"]])
            obligation("ownership", q["surface"], [q["subject"]])

        for q in args:
            if sources.get((q["subject"], q["dimension"])) == e["id"]:
                bindings.append(dict(q, event=e["id"]))
        for choices in e.get("candidates", []):
            nodes.append(dict(event=e["id"], alternatives=choices))
            unresolved |= len(choices) != 1
        for role, regex in (
            ("quantity", AMOUNT),
            ("scope", CONTROL),
            ("time", WINDOW),
            ("goal", QUESTION),
            ("relation", re.compile("被|依赖|依靠|服务")),
            ("negation", re.compile("不去|不要|没有|并非")),
            ("condition", re.compile("如果|假如|除非")),
        ):
            for m in regex.finditer(text):
                refs = [q["subject"] for q in args if q["surface"] == m[0]]
                covered = {
                    "quantity": len(refs) == 1,
                    "time": "period" in e,
                    "goal": True,
                    "relation": "args" in e,
                    "condition": "condition" in e,
                }.get(role, False)
                obligations.append(
                    dict(
                        role=role,
                        event=e["id"],
                        surface=m[0],
                        span=[e["span"][0] + i for i in m.span()],
                        owners=refs,
                        state="bound" if covered else "retained",
                    )
                )
                if role == "quantity" and not refs:
                    unresolved = True
    active = {(q["subject"], q["dimension"]): q for q in bindings}
    complete = (
        bool(names)
        and not unresolved
        and not set(ir["issues"]) & {"identity", "limit", "cycle"}
    )
    eligible = (
        complete
        and bool(frame["period"])
        and not set(ir["issues"])
        - {"currency", "refused", "quantity", "missing", "mixed"}
    )
    eligible &= not any(e.get("condition") for e in ir["events"])

    def check(d):
        if (
            not eligible
            or d == 0
            and (frame["currency"] == "UNKNOWN" or "mixed" in ir["issues"])
        ):
            return "U"
        return compare(active.get(("@pool", d)), [active.get((n, d)) for n in names])

    resources = check(0) + check(1)
    # Independent source audit: an unbound quantity must never be hidden by
    # successful chart execution. Conditional branches have their own gate.
    if unresolved and result["status"] == "INVARIANT":
        result.update(
            status="UNKNOWN",
            outcomes={"@joint": "UNKNOWN"},
            explanations=["仍有未绑定的数量或候选，暂不判断共同可行性。"],
            question=dict(text="请分别核对任务与数量的归属。"),
        )
        for key in (
            "totals",
            "limits",
            "deficit",
            "checks",
            "proofs",
            "methods",
            "derivations",
        ):
            result.pop(key, None)
    ir["cg08"] = dict(
        version="cg08/1",
        complete=complete,
        identities=names,
        bindings=bindings,
        nodes=nodes,
        lattice=[lattice(e, names) for e in ir["events"]],
        enumeration_scope="typed resource bindings",
        unresolved_roles=sorted(
            {o["role"] for o in obligations if o["state"] != "bound"}
        ),
        obligations=obligations,
        resources=resources,
        authority="NONE",
    )
    proof = ir["cg08"]
    if "identity" in ir["issues"] and not ir["unexplored_from"] and len(turns) > 1:
        forest = edit_forest(turns, confirm)
        if forest:
            proof["referent_forest"] = forest
            if forest["complete"]:
                inv = forest["invariants"]
                result["local"] = {
                    key: {True: "PASS", False: "FAIL", "UNKNOWN": "UNKNOWN"}[inv[key]]
                    for key in ("money", "time")
                }
                result.setdefault("explanations", []).append(
                    f"已核对{forest['paths']}条指代路径，具体任务仍需确认。"
                )
            else:
                result.pop("local", None)
                result["explanations"] = ["指代搜索达到上限，未确认共同结论。"]
    if result["status"] == "UNKNOWN" and resources != "UU":
        for dim, status in zip(("money", "time"), resources):
            if status != "U":
                result.setdefault("local", {}).setdefault(
                    dim, {"P": "PASS", "F": "FAIL"}[status]
                )
        labels = {"P": "足够", "F": "不足", "U": "待核实"}
        result.setdefault("explanations", []).append(
            f"按现有边界，资金{labels[resources[0]]}，时间{labels[resources[1]]}。"
        )
    return result


def edit_forest(turns, confirm, limit=128):
    """Enumerate referents for a suffix of pure numeric pronoun edits.

    A state is exactly the vector of costs. Equivalent states share future
    transitions. Labels on incoming arcs preserve all assignment histories.
    """
    from .semantic_compiler import AMOUNT, _compile, scalar
    from .plan_rules import Catalog, calculate, derive

    tail = []
    for t in reversed(turns[1:]):
        m = re.fullmatch(r"更正它(费用|耗时)(?:为|是)?(.+)", t.text)
        if not m:
            break
        amount = AMOUNT.fullmatch(m[2])
        if not amount:
            return
        tail.append((t.revision, m[1], amount))
    if not tail:
        return
    prefix = turns[: -len(tail)]
    if any("更正" in t.text or "假设" in t.text for t in prefix):
        return
    base = _compile(prefix, confirm, "forest")
    ir = base["semantic_ir"]
    if base["status"] != "INVARIANT" or not ir["cg08"]["complete"]:
        return
    frame = ir["frame"]
    names = list(frame["costs"])
    if len(names) < 2 or frame["currency"] == "UNKNOWN":
        return
    closure = derive(
        dict.fromkeys(names, "task"),
        [(("depends", a, b), True, "frame") for a, b in frame["edges"]],
    )
    states = {tuple(tuple(frame["costs"][n]) for n in names): 0}
    layers = []
    count = 0
    for rev, attr, m in reversed(tail):
        q = scalar(m, frame.get("money_scale", 1))
        d = q["dimension"]
        if (
            q["amount"] is None
            or attr != ("费用", "耗时")[d]
            or not d
            and q["currency"] != frame["currency"]
        ):
            return
        following = {}
        arcs = []
        for state, index in states.items():
            for i, name in enumerate(names):
                if count >= limit:
                    return dict(
                        complete=False,
                        layers=layers,
                        unexplored=[rev, index, i],
                        invariants={},
                        explored=count,
                    )
                count += 1
                pair = list(state[i])
                pair[d] = q["amount"]
                child = state[:i] + (tuple(pair),) + state[i + 1 :]
                target = following.setdefault(child, len(following))
                arcs.append([index, name, target])
        states = following
        layers.append(dict(revision=rev, arcs=arcs, attribute=attr, amount=q["amount"]))
    rows = []
    for state in states:
        values, _ = calculate(
            dict(
                costs=dict(zip(names, state)), limits=frame["limits"], closure=closure
            ),
            ["deficit", "bundles"],
            Catalog().active(0),
        )
        possible = {x for b in values["bundles"] for x in b["tasks"]}
        gap = values["deficit"]
        rows.append(
            {
                "all": not any(gap),
                "exists": bool(possible),
                "gap": gap,
                "money": not gap[0],
                "time": not gap[1],
                **{"feasible:" + x: x in possible for x in names},
            }
        )
    return dict(
        complete=True,
        layers=layers,
        worlds=rows,
        explored=count,
        paths=len(names) ** len(tail),
        invariants={
            "identity": "UNKNOWN",
            **{
                k: rows[0][k]
                if all(row[k] == rows[0][k] for row in rows)
                else "UNKNOWN"
                for k in rows[0]
            },
        },
    )


def lattice(event, names):
    """Packed lexical DAG with exact path count. Character fallback edges
    are implicit. A path count is not a count of semantic interpretations.
    """
    from .semantic_compiler import BOUNDED, PRED, WINDOW

    text = event["text"]
    edges = set()
    for start in range(len(text)):
        for label, words in (("predicate", PRED), ("entity", names)):
            for word in words:
                if text.startswith(word, start):
                    edges.add((start, start + len(word), label))
        for label, pattern in (("quantity", BOUNDED), ("window", WINDOW)):
            m = pattern.match(text, start)
            if m:
                edges.add((start, m.end(), label))
                if label == "quantity":
                    edges.add((*m.span("unit"), "unit"))
                    if m["qual"]:
                        edges.add((*m.span("qual"), "operator"))
        if text[start] == "约":
            edges.add((start, start + 1, "possible_operator"))
    paths = [1] + [0] * len(text)
    by_end = {}
    for start, end, _ in edges:
        by_end.setdefault(end, []).append(start)
    for end in range(1, len(paths)):
        paths[end] = paths[end - 1] + sum(paths[i] for i in by_end.get(end, ()))
    exclusions = []
    for a, b, role in sorted(edges):
        if role == "possible_operator" and not any(
            c == a and label == "operator" for c, d, label in edges
        ):
            exclusions.append([a, b, "no adjacent numeric argument"])
    return dict(
        event=event["id"],
        edges=sorted(edges),
        paths=str(paths[-1]),
        excluded=exclusions,
    )
