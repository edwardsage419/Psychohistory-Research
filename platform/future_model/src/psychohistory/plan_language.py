"""Lexical span chart for scalar predicates. Only complete readings may execute."""
import re
from collections import defaultdict
from dataclasses import dataclass

LEXICON = {"预算": ("预算", "共同预算"), "时间": ("时间", "可用时间"),
           "费用": ("费用", "花费", "花", "成本"), "耗时": ("耗时", "用时", "占用")}
DISPLAY = {"通勤": ("分钟",), "难度": ("级",), "收入": ("元",)}
UNITS = {"预算": {"元": 1}, "时间": {"分钟": 1, "小时": 60},
         "费用": {"元": 1}, "耗时": {"分钟": 1, "小时": 60}}


@dataclass(frozen=True)
class Reading:
    mode: str
    subject: str
    field: str
    number: str | None
    unit: str | None


def readings(text, lexicon=LEXICON):
    """Index terminal spans by end. Join predicate -> quantity -> unit by boundary."""
    if len(text) > 64:
        return []
    spans = defaultdict(list)
    for end in range(1, len(text)+1):
        for field, words in lexicon.items():
            for word in words:
                if text[:end].endswith(word):
                    spans[end].append((end-len(word), field))
    mode = next((m for m in ("实际", "更正", "假设", "撤回") if text.startswith(m)), "")
    candidates = []
    for end, options in spans.items():
        suffix = text[end:]
        quantity = re.fullmatch(r"(?:为|是)?([0-9]{1,9})(小时|分钟|元)", suffix)
        if mode == "撤回":
            if suffix:
                continue
        elif not quantity:
            continue
        for start, field in options:
            subject = text[len(mode):start].removesuffix("的")
            if field in ("预算", "时间") and subject:
                continue
            if quantity and quantity[2] not in UNITS[field]:
                continue
            candidates.append(Reading(mode, subject, field, quantity[1] if quantity else None,
                                      quantity[2] if quantity else None))
    return list(dict.fromkeys(candidates))


def condition(text):
    """Bounded Boolean grammar. Negation applies to one symbolic proposition."""
    if len(text) > 48:
        raise ValueError("条件过长")
    for op, kind in (("或", "any"), ("且", "all")):
        if op in text:
            return [kind, *(condition(part) for part in text.split(op))]
    if text.startswith("非"):
        return ["not", condition(text[1:])]
    if not re.fullmatch("[一-鿿A-Za-z]{1,12}", text) or re.search("如果|则|除非|否则|不是", text):
        raise ValueError("条件范围不明确")
    return ["atom", text]


def holds(tree, facts):
    op, *args = tree
    if op == "atom":
        return facts[args[0]]
    if op == "not":
        return not holds(args[0], facts)
    return (any if op == "any" else all)(holds(t, facts) for t in args)
