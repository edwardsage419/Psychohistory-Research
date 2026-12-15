"""Read-only clause graph. Links are possible antecedents, never ledger edits."""
import re

SCOPES = {
    "reported": ("说", "听闻", "转述"), "guard": ("如果", "只要", "一旦"),
    "negative": ("不", "没", "禁止"), "preference": ("希望", "想", "更好"),
    "limit": ("必须", "最多", "至少", "只能", "上限", "以内"),
    "forecast": ("预计", "预测", "估计"), "observed": ("实际", "已经"),
    "hypothesis": ("假设", "要是"), "edit": ("改", "更正", "撤", "取消", "核实", "不作为", "仅用于"),
}

# Roles describe dimensions, not default currency or confirmation.
ROLES = {
    "rent": ("房租",), "parking": ("停车", "车位"), "bonus": ("奖金",),
    "walk": ("走", "步行"), "drive_time": ("开车", "驾驶"), "rail_time": ("火车",),
    "duration": ("写完", "耗时", "用时"), "available_time": ("还剩", "剩余"),
    "paid_fee": ("花了", "已付"), "incremental_fee": ("还要交", "另付"),
    "return_window": ("能退", "可退"), "study_time": ("学习", "复习"),
}
TIME = {"minute", "hour", "workday", "day", "week", "second"}


def shared_terms(a, b):
    return {a[i:i+2] for i in range(len(a)-1) if a[i:i+2] in b}


def proposals(texts, turns):
    nodes = []
    for t, (text, turn) in enumerate(zip(texts, turns, strict=True)):
        quantities = [q for q in turn.get("candidates", ()) if q["kind"] == "quantity"]
        inherited = []
        sentence = []
        prior = nodes[-96:]
        for match in re.finditer(r"[^，。！？；,;!?\n]+", text):
            literal = match[0]
            scopes = [k for k, terms in SCOPES.items() if any(x in literal for x in terms)]
            parts = [q for q in quantities if match.start() <= q["span"]["start"]
                     and q["span"]["end"] <= match.end()]
            fields = []
            for q in parts:
                unit = q.get("unit")
                roles = [role for role, terms in ROLES.items()
                         if any(term in literal for term in terms)
                         and ((unit in TIME) == (role not in {"rent","parking","bonus","paid_fee","incremental_fee"}))
                         and (unit in TIME or unit in (None, "CNY", "USD", "EUR"))]
                # A sum is not a separate observation of each summand.
                if len(roles) > 1 and any(op in literal for op in ("合计", "加", "共")):
                    roles = ["combined_cost"] if unit is None or unit not in TIME else []
                for role in roles or [None]:
                    fields.append(dict(field=role, value=q.get("value"), unit=unit,
                                       period=q.get("period"), anchor=q["span"],
                                       unit_anchor=q.get("unit_anchor"), source=literal,
                                       span=dict(start=match.start(), end=match.end())))
            node = dict(id=f"{t}.{match.start()}", turn=t, source=literal, span=match.span(),
                        digest=turn["raw_turn"]["raw_sha256"], fields=fields,
                        scopes=scopes, guards=inherited.copy(), prior_ids=[])
            context = [*sentence, node]
            if "edit" in scopes or any("edit" in c["scopes"] for c in sentence):
                for old in prior:
                    terms = shared_terms(literal, old["source"])
                    if "edit" in scopes and not terms and not fields and sentence:
                        terms = shared_terms(sentence[-1]["source"], old["source"])
                    dims = {f["unit"] for f in fields if f["unit"]}
                    other = {f["unit"] for f in old["fields"] if f["unit"]}
                    if terms and not (dims and other and dims.isdisjoint(other)):
                        node["prior_ids"].append(old["id"])
            sentence = context
            nodes.append(node)
            if "guard" in scopes:
                inherited.append(node["id"])
            if text[match.end():match.end()+1] in ("。","！","？","；"):
                inherited.clear()
                sentence.clear()
            if len(nodes) >= 256:
                return envelope(nodes, True)
    return envelope(nodes, False)


def envelope(nodes, truncated):
    return dict(version="cg10/proposal/1", authority="NONE", complete=False,
                qualification="unconfirmed", truncated=truncated, nodes=nodes)


def trial_bindings(query, turns):
    """Join normalized arguments to exact raw spans without changing historical digests."""
    from .semantic_compiler import AMOUNT
    from .portfolio_language import lex
    ir = query["semantic_ir"]
    result = []
    if [turn.describe() for turn in turns] != ir["sources"]:
        return []
    for event in ir["events"]:
        rule = event.get("rule")
        if rule in (None, "guard", "reported"):
            continue
        turn = turns[event["source"]]
        start, end = event["span"]
        clause = turn.text[start:end]
        arguments = [w for w in event["evidence"] if isinstance(w, tuple)]
        bindings = []
        for m in AMOUNT.finditer(clause):
            try:
                _, tokens = lex(m[0])
            except (ValueError, ArithmeticError):
                return []
            if len(tokens) != 1 or tokens[0] not in arguments:
                return []
            unit, value = tokens[0]
            arguments.remove(tokens[0])
            field = event.get("field")
            if rule == "#从#账户花$用@":
                field = "minutes" if unit == "min" else "price"
            elif "owner" in event:
                field = "opening"
            elif rule.startswith("假设"):
                field = "transfer"
            elif rule.endswith("有@"):
                field = "capacity"
            elif event["dependencies"]:
                field = field or ("minutes" if unit == "min" else "price")
            bindings.append(dict(field=field, value=value, unit=unit, source=m[0],
                                 span=[start+m.start(), start+m.end()]))
        if arguments:
            return []
        result.append(dict(id=event["id"], turn=event["source"], scope=event["scope"],
                           digest=turn.describe()["raw_sha256"], account=event.get("account"),
                           task=event.get("task"), period=event["period"], owner=event.get("owner"),
                           dependencies=event["dependencies"], quantities=bindings))
    return result


def revision_edges(graph):
    """Open-grammar evidence only. Preserve competitors and guard dependencies."""
    from .decision_quantities import unit_scale

    def dimensions(node):
        return {unit_scale(f["unit"])[0] for f in node["fields"] if f["unit"]}

    edges = []
    nodes = {n["id"]: n for n in graph["nodes"]}
    previous = None
    for n in nodes.values():
        context = previous if previous and previous["turn"] == n["turn"] else None
        previous = n
        if not n["prior_ids"]:
            continue
        target = n["source"]
        if context and ("edit" in context["scopes"] or "这项" in context["source"]):
            target = context["source"] + "，" + target
        # Attribute-bearing common terms have more support than bare counts.
        for key in n["prior_ids"]:
            old = nodes[key]
            shared = sorted(shared_terms(target, old["source"]))
            if not shared:
                continue
            before, after = dimensions(old), dimensions(n)
            if before and after and not before.intersection(after):
                continue
            roles = {f["field"] for f in old["fields"] if f["field"]}
            binding = roles.intersection(f["field"] for f in n["fields"])
            edges.append(dict(prior=key, successor=n["id"], common=shared,
                              roles=sorted(binding), dimensions=sorted(before & after),
                              scopes=n["scopes"], guards=n["guards"],
                              prior_scope=old["scopes"], qualification="candidate",
                              sources=[old["digest"], n["digest"]]))
    return edges
