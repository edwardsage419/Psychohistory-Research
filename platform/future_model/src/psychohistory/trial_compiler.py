"""Closed fragment for unconfirmed, single-owner, single-window calculations."""
from dataclasses import dataclass, replace
import re

from .decision_language import _number
from .event_graph import Record, replay

UNITS = {"人民币": ("CNY", 1), "分钟": ("min", 1), "小时": ("min", 60)}
ROLES = {"预算": ("capacity", "CNY"), "可用": ("capacity", "min"),
         "已付": ("paid", "CNY"), "退款": ("refund", "CNY")}
# Restricted nouns avoid consuming modifiers (e.g. 未付, 免, 他人的) as names.
NOUNS = ("书", "车", "餐", "培训", "材料", "报名", "交通", "房", "停车", "住宿")
TASKS = ("阅读", "步行", "复习", "写作", "培训", "通勤", "面试", "休息")
NUMBER = re.compile(r"(?:[0-9]{1,9}|[一二三四五六七八九两]|[一二三四五六七八九]?十[一二三四五六七八九]?)")


@dataclass(frozen=True)
class Term:
    name: str
    role: str
    low: int
    high: int
    unit: str
    turn: int
    clause: int
    span: tuple[int, int]
    scale: int
    parent: str | None = None

    @property
    def uid(self):
        return f"{self.turn}.{self.clause}"

    def field(self):
        return [self.name, self.role, self.low, self.high, self.unit, self.turn, self.clause]


def quantity(raw, inherited=None):
    suffix = next((u for u in UNITS if raw.endswith(u)), None)
    if suffix:
        unit, scale = UNITS[suffix]
        raw = raw[:-len(suffix)]
    elif inherited:
        unit, scale = inherited.unit, inherited.scale
    else:
        return
    parts = raw.split("到")
    if len(parts) > 2:
        return
    values = []
    for part in parts:
        if part == "零":
            part = "0"
        if not NUMBER.fullmatch(part):
            return
        n = _number(part)
        if not n or not n.isdecimal() or int(n) > 10**9:
            return
        values.append(int(n) * scale)
    if values[0] <= values[-1]:
        return values[0], values[-1], unit, scale


def declaration(raw, index, span):
    for name, (role, expected) in ROLES.items():
        if raw.startswith(name):
            value = raw[len(name):]
            break
    else:
        name, sep, value = raw.partition("用")
        if sep and name in TASKS:
            role, expected = "duration", "min"
        else:
            noun, sep, value = raw.partition("费")
            if not sep or noun not in NOUNS:
                return
            name, role, expected = noun + sep, "cost", "CNY"
    if role == "capacity":
        value = value.removeprefix("最多")
    q = quantity(value)
    if q and q[2] == expected:
        return Term(name, role, *q[:3], 0, index, span, q[3])


def solve(history, active, question, generation):
    roles = [t.role for t in active]
    if question == "净支出多少":
        if sorted(roles) != ["paid", "refund"]:
            return
        paid, refund = sorted(active, key=lambda t: t.role)
        if paid.low != paid.high or refund.low != refund.high or refund.high > paid.low:
            return
        return paid.low - refund.low, {"method":"paid-refund","inputs":[paid.uid, refund.uid]}
    if roles.count("capacity") != 1 or len(active) < 2:
        return
    cap = next(t for t in active if t.role == "capacity")
    demand = "cost" if cap.unit == "CNY" else "duration"
    if any(t.role not in ("capacity", demand) or t.unit != cap.unit for t in active):
        return
    # Evaluate both extreme assignments, keeping the replacement history.
    bounds = []
    for worst in (False, True):
        rows = []
        for t in history:
            supply = t.role == "capacity"
            value = t.high if worst != supply else t.low
            rows.append(Record(t.uid, t.name, "capacity" if supply else "plan", t.uid,
                               generation, t.turn, t.turn, t.turn, t.turn, t.turn,
                               replaces=t.parent, quantities=((t.unit, value),)))
        gaps = replay(rows, generation, "trial")
        if set(gaps) != {t.uid for t in active if t.role == demand}:
            return
        gap = next(iter(gaps.values()))[cap.unit]
        if gap is None:
            return
        bounds.append(gap)
    answer = "PASS" if bounds[1] <= 0 else "FAIL" if bounds[0] > 0 else "UNKNOWN"
    return answer, {"method":"sum-capacity","gap":bounds,"unit":cap.unit}


def compile_trial(texts, generation, revision, digest):
    complete = dict(lexical=None, grammar=None, obligations=None, candidates=None,
                    parameters=False, fact=False, action=False)
    out = dict(version="cg11/1", authority="NONE", qualification="unconfirmed",
               owner="self", period="single_window", scope="trial", complete=complete,
               dependency=[generation, revision, digest], answer="UNKNOWN",
               fields=[], spans=[], alternatives=[], links=[], reason="outside_fragment")
    if not texts or len(texts) > 8 or len(texts[0]) > 512:
        return out
    clauses = texts[0].rstrip("？").split("，")
    question = clauses.pop()
    if question not in ("够吗", "净支出多少") or not 2 <= len(clauses) <= 16:
        return out
    active = {}
    pos = 0
    for j, clause in enumerate(clauses):
        t = declaration(clause, j, (pos, pos + len(clause)))
        if not t and clause.endswith("费全免") and clause[:-3] in NOUNS:
            cap = active.get("预算")
            if cap:
                t = Term(clause[:-2], "cost", 0, 0, cap.unit, 0, j, (pos, pos+len(clause)), 1)
        if not t or t.name in active:
            return out
        active[t.name] = t
        pos += len(clause) + 1
    history = list(active.values())
    for i, text in enumerate(texts[1:], 1):
        name, sep, raw = text.partition("改为")
        if not sep or len(text) > 64:
            return out
        choices = []
        for t in active.values():
            # Pronoun cannot silently choose between a resource and its uses.
            if name not in (t.name, "它"):
                continue
            q = quantity(raw, t if name == t.name else None)
            if q and q[2] == t.unit:
                choices.append(replace(t, low=q[0], high=q[1], scale=q[3], parent=t.uid,
                                       turn=i, clause=0, span=(0, len(text))))
        if len(choices) != 1:
            if choices and i == len(texts)-1:
                out.update(reason="ambiguous", possible_edges=[[t.parent,t.uid] for t in choices])
                out["alternatives"] = [[(c if c.name == t.name else t).field()
                                        for t in active.values()] for c in choices]
            return out
        t = choices[0]
        active[t.name] = t
        history.append(t)
    terms = list(active.values())
    result = solve(history, terms, question, generation)
    if result is None:
        return out
    fields = [t.field() for t in terms]
    complete.update(lexical=True, grammar=True, obligations=True, candidates=True, parameters=True)
    out.update(fields=fields, spans=[t.span for t in terms], alternatives=[fields],
               links=[[t.parent,t.uid] for t in history if t.parent],
               evidence=[dict(id=t.uid, span=t.span, field=t.field(), scale=t.scale) for t in history],
               answer=result[0], proof=result[1], reason="interval" if result[0]=="UNKNOWN" else None)
    return out
