"""Projection of the typed chart. Completeness is relative to supported productions."""
from fractions import Fraction
import re

from .decision_quantities import unit_scale


def interval(q):
    from .semantic_compiler import TIME
    if not q or q["qualifier"] in ("约", "大约"):
        return None, None
    scale = unit_scale(TIME[q["unit"]])[1] if q["dimension"] else q["scale"]
    lo, hi = (None if q[k] is None else Fraction(str(q[k])) * scale for k in ("lower", "upper"))
    if lo is not None and hi is not None and hi < lo:
        return None, None
    return lo, hi


def compare(cap, costs):
    lower, upper = interval(cap)
    bounds = list(map(interval, costs))
    if lower is not None and all(b is not None for a,b in bounds) and sum(b for a,b in bounds) <= lower:
        return "P"
    if upper is not None and all(a is not None for a,b in bounds) and sum(a for a,b in bounds) > upper:
        return "F"
    return "U"


def annotate(result, sources):
    from .semantic_compiler import AMOUNT, CONTROL, QUESTION, WINDOW
    ir = result["semantic_ir"]
    frame = ir["frame"]
    names = list(frame["costs"])
    bindings, nodes, obligations = [], [], []
    unresolved = bool(ir["unexplored_from"])
    for e in ir["events"]:
        text = e["text"]
        args = e.get("bindings", [])
        for q in args:
            if sources.get((q["subject"], q["dimension"])) == e["id"]:
                bindings.append(dict(q, event=e["id"]))
        for choices in e.get("candidates", []):
            nodes.append(dict(event=e["id"], alternatives=choices))
            unresolved |= len(choices) != 1
        for role, regex in (("quantity", AMOUNT), ("scope", CONTROL), ("time", WINDOW),
                            ("goal", QUESTION), ("relation", re.compile("被|依赖|依靠|服务")),
                            ("negation", re.compile("不去|不要|没有|并非")),
                            ("condition", re.compile("如果|假如|除非"))):
            for m in regex.finditer(text):
                refs = [q["subject"] for q in args if q["surface"] == m[0]]
                covered = {"quantity": len(refs)==1, "time": "period" in e,
                           "goal": True, "relation": "args" in e,
                           "condition": "condition" in e}.get(role, False)
                obligations.append(dict(role=role, event=e["id"], surface=m[0],
                    span=[e["span"][0]+i for i in m.span()], owners=refs,
                    state="bound" if covered else "retained"))
                if role == "quantity" and not refs:
                    unresolved = True
    active = {(q["subject"],q["dimension"]):q for q in bindings}
    complete = bool(names) and not unresolved and not set(ir["issues"]) & {"identity","limit","cycle"}
    eligible = complete and bool(frame["period"]) and not set(ir["issues"]) - {
        "currency","refused","quantity","missing","mixed"}
    eligible &= not any(e.get("condition") for e in ir["events"])
    def check(d):
        if not eligible or d == 0 and (frame["currency"]=="UNKNOWN" or "mixed" in ir["issues"]):
            return "U"
        return compare(active.get(("@pool",d)), [active.get((n,d)) for n in names])
    resources = check(0)+check(1)
    ir["cg08"] = dict(version="cg08/1", complete=complete, identities=names, bindings=bindings,
                      nodes=nodes, obligations=obligations, resources=resources, authority="NONE")
    if result["status"]=="UNKNOWN" and resources!="UU":
        labels = {"P":"足够","F":"不足","U":"待核实"}
        result.setdefault("explanations",[]).append(
            f"按现有边界，资金{labels[resources[0]]}，时间{labels[resources[1]]}。")
    return result
