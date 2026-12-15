"""Typed clause reductions over immutable trial evidence. Never a reality ledger."""
from dataclasses import asdict, replace
from fractions import Fraction
import re

from .semantic_compiler import AMOUNT, MONEY, _number, CONTROL
from .horizon import MONTHS, Window, Job
from .portfolio import Account, solve
from .plan_rules import Method, Catalog

CARD = Method("portfolio/1", ("accounts", "calendar", "assignments", "moves"),
              "joint_feasibility", "all(open+early-due-spend>=floor+reserve, used<=capacity)",
              "同一所有人，明确币种，逐期结转，转账仅假设", "跨币种转移、未绑定身份或搜索超限",
              "CG09/local/1", ("per-account currency", "min"))
VOCAB = (*MONTHS, "我的", "账户", "有", "从", "花", "用", "假设", "转", "到",
         "必须支付", "预计到账", "先到账", "付款后到账", "预留", "改为", "取消",
         "够吗", "能一起做吗", "小时", "不是", "不", "需要", "依赖", "改成", "指的是")
TOKEN = re.compile("|".join(sorted(VOCAB, key=len, reverse=True)))


def accepts(text):
    if "余额结转" in text or text.count("账户") < 2:
        return False
    if text.startswith("我的") and text.count("账户有") >= 2:
        return True
    # Recognise a set of typed declarations independent of clause position.
    try:
        shapes = [lex(c)[0] for c in re.findall("[^，。！？；]+", text) if "账户" in c]
    except (ValueError, ArithmeticError):
        return False
    declarations = [s for s in shapes if s in OPENINGS]
    return len(declarations) >= 2 and declarations[0].startswith("我的")


OPENINGS = {"我的#账户有$", "#账户有$", "我的#账户$", "#账户$"}


def lex(text):
    words, shape, pos = [], [], 0
    while pos < len(text):
        if m := AMOUNT.match(text, pos):
            if m["qual"] or m["end"] or m["prefix"] or len(m["num"]) > 15:
                raise ValueError
            value = Fraction(_number(m["num"]) or "invalid")
            unit = m["unit"]
            if unit in MONEY and MONEY[unit]:
                word = (MONEY[unit], value)
                tag = "$"
            elif unit in ("小时", "分钟", "个小时"):
                word = ("min", value * (1 if unit == "分钟" else 60))
                tag = "@"
            else:
                raise ValueError
            if word[1].denominator != 1:
                raise ValueError
            word = word[0], int(word[1])
        elif m := TOKEN.match(text, pos):
            word = tag = m[0]
        else:
            end = pos + 1
            while end < len(text) and not TOKEN.match(text, end) and not AMOUNT.match(text, end):
                end += 1
            # Inside an account name a transitive verb needs an argument.
            # A bare verb immediately before the head noun can be nominal.
            if text.startswith(("用账户", "花账户"), end):
                end += 1
            word = text[pos:end]
            if (not re.fullmatch("[一-鿿A-Za-z]{1,12}", word) or CONTROL.search(word)
                    or re.search("的|说|若|没|未|撤回|并非|除|应该|可能|约|至少|最多|希望|别|禁止", word)):
                raise ValueError
            shape.append("#")
            words.append(word)
            pos = end
            continue
        pos = m.end()
        shape.append(tag)
        words.append(word)
    # Reduce argument phrases by type. Each slot must have exactly one
    # producer. Keep the original token ordering for all other grammars.
    if shape[:1] == ["#"] and len(shape) == 8:
        slots = {}
        cursor = 1
        while cursor < len(shape):
            width = 3 if shape[cursor] == "从" else 2
            phrase = tuple(shape[cursor:cursor+width])
            role = {("从", "#", "账户"): "account", ("用", "@"): "time",
                    ("花", "$"): "cost"}.get(phrase)
            if role is None or role in slots:
                break
            slots[role] = words[cursor:cursor+width]
            cursor += width
        if cursor == len(shape) and len(slots) == 3:
            return "#从#账户花$用@", [words[0], *slots["account"], *slots["cost"], *slots["time"]]
    return "".join(shape), words


def conversation(turns, *, cap=128, catalog=None, now=0, frontier=None):
    if frontier is not None:
        frontier.begin(turns)
    events, accounts, calendar, moves = [], {}, [], []
    ir = dict(version="cg09/1", qualification="unconfirmed", authority="NONE",
              sources=[t.describe() for t in turns], events=events, semantic_complete=False,
              lexical_complete=False, truncated=False, candidate_count=0)
    read = dict(query="各账户和共同时间够吗？", options=[], limits=[], candidates=[], candidate_count=0)
    out = dict(version="1.4.0", authority="NONE", scope="HYPOTHETICAL", admission="NOT_ADMITTED",
               status="UNKNOWN", semantic_ir=ir, readback=read, outcomes={"@joint": "UNKNOWN"})
    worlds = [({}, None)]
    period = 0
    guards = []
    branches = []
    asked = False
    steps = 0

    def money(key, amount):
        if accounts[key].currency != amount[0]:
            raise ValueError
        return amount[1]

    try:
        for i, turn in enumerate(turns):
            if not turn.text.strip("，。！？；"):
                raise ValueError
            for m in re.finditer("[^，。！？；]+", turn.text):
                part = m[0]
                event = dict(id=len(events), source=i, span=m.span(), scope="hypothesis",
                             generation=turn.authority_generation, period=period, dependencies=[])
                events.append(event)
                if len(events) > 80 or len(part) > 128:
                    ir["truncated"] = True
                    raise ValueError
                if part.startswith("如果") and len(part) > 2:
                    guards.append(event["id"])
                    event.update(rule="guard", evidence=part[2:])
                    continue
                if report := re.fullmatch(r"([一-鿿]{1,10})说(.+)", part):
                    event.update(rule="reported", speaker=report[1], scope="unverified",
                                 evidence=report[2])
                    raise ValueError
                shape, w = (lex(part) if frontier is None else
                            frontier.read(turn, ("cg09", part), lambda _, text: lex(text)))
                event.update(rule=shape, evidence=w)
                if guards and shape != "取消#":
                    raise ValueError
                if part in ("条件成立", "条件不成立"):
                    if not branches or len(branches) != len(worlds):
                        raise ValueError
                    worlds = [world for world, active in zip(worlds, branches)
                              if active == (part == "条件成立")]
                    branches.clear()
                elif branches:
                    raise ValueError
                elif shape in ("够吗", "能一起做吗"):
                    asked = True
                elif shape in OPENINGS:
                    key = w[w.index("账户")-1]
                    if key in accounts or (not accounts and not shape.startswith("我的")):
                        raise ValueError
                    accounts[key] = Account("self", *w[-1], (Window(0),)*6)
                    event.update(owner="self", account=key)
                elif w and w[0] in MONTHS and shape == w[0]+"有@":
                    period = MONTHS.index(w[0])
                    if period != len(calendar):
                        raise ValueError
                    calendar.append(w[-1][1])
                    event.update(period=period)
                elif shape == "#从#账户花$用@":
                    name, key = w[0], w[2]
                    if name == "它" or any(name in jobs for jobs, _ in worlds):
                        raise ValueError
                    job = Job(name, period, period, w[-1][1], money(key, w[5]))
                    worlds = [({**jobs, name: (key, job, event["id"])}, None) for jobs, _ in worlds]
                    event.update(task=name, account=key)
                elif shape == "假设从#账户转$到#账户":
                    moves.append((w[2], w[7], period, money(w[2], w[5])))
                elif shape in ("#账户必须支付$", "#账户先到账$", "#账户付款后到账$", "#账户预计到账$", "#账户预留$"):
                    key = w[0]
                    a = accounts[key]
                    periods = list(a.periods)
                    field = {"必须支付":"due", "先到账":"early", "付款后到账":"late",
                             "预计到账":"expected", "预留":"reserve"}[w[2]]
                    periods[period] = replace(periods[period], **{
                        field: getattr(periods[period], field)+money(key, w[-1])})
                    accounts[key] = replace(a, periods=tuple(periods))
                    event.update(account=key, field=field, excluded=field == "expected")
                elif shape == "#指的是#" and w[0] == "它":
                    worlds = [(jobs, ref) for jobs, ref in worlds if ref == w[-1]]
                    if not worlds:
                        raise ValueError
                    event["dependencies"] = [jobs[ref][2] for jobs, ref in worlds]
                elif shape in ("#账户改为$", "#账户改成$"):
                    key = w[0]
                    accounts[key] = replace(accounts[key], opening=money(key, w[-1]))
                    event.update(account=key, field="opening", dependencies=[
                        e["id"] for e in events[:-1] if e.get("account") == key and
                        ("owner" in e or e.get("field") == "opening")][-1:])
                elif shape in ("#改为$", "#改为@", "#改成$", "#改成@", "取消#", "#依赖#",
                               "不是不需要#"):
                    target = w[-1] if shape in ("取消#", "不是不需要#") else w[0]
                    states = {}
                    for jobs, focus in worlds:
                        refs = ([focus] if focus else list(jobs)) if target == "它" else [target]
                        for name in refs:
                            steps += 1
                            if steps > 2048:
                                ir["truncated"] = True
                                raise ValueError
                            key, job, parent = jobs[name]
                            event["dependencies"].append(parent)
                            updated = jobs.copy()
                            if shape == "取消#":
                                del updated[name]
                            else:
                                if shape == "#依赖#":
                                    job = replace(job, needs=job.needs+(w[-1],))
                                elif shape.endswith("$"):
                                    job = replace(job, price=money(key, w[-1]))
                                elif shape.endswith("@"):
                                    job = replace(job, minutes=w[-1][1])
                                updated[name] = key, job, event["id"]
                            focus_next = name if name in updated else None
                            states[tuple(updated.items()), focus_next] = updated, focus_next
                            if len(states) > cap:
                                ir["truncated"] = True
                                raise ValueError
                    if guards:
                        event["guards"] = guards
                        guards = []
                        branches = [False]*len(worlds) + [True]*len(states)
                        worlds = worlds + list(states.values())
                        if len(worlds) > cap:
                            ir["truncated"] = True
                            raise ValueError
                    else:
                        worlds = list(states.values())
                    if not worlds:
                        raise ValueError
                else:
                    raise ValueError
            if guards:
                raise ValueError
        ir.update(lexical_complete=True, candidate_count=len(worlds), transitions=steps)
        if not asked or not calendar or len(accounts) < 2 or not any("task" in e for e in events):
            raise ValueError
        if CARD not in (catalog or Catalog(cards=(CARD,))).active(now):
            raise ValueError
        accounts = {k:replace(a, periods=a.periods[:len(calendar)]) for k,a in accounts.items()}
        results = [solve(accounts, calendar, [(k,j) for k,j,_ in jobs.values()], moves)
                   for jobs,_ in worlds]
        ir["assignments"] = [[dict(account=k, job=asdict(j), source=src)
                              for k,j,src in jobs.values()] for jobs,_ in worlds]
        ir.update(results=results, accounts={k:asdict(a) for k,a in accounts.items()},
                  calendar=calendar, moves=moves, truncated=any(not r["complete"] for r in results))
        common = set.intersection(*(set(jobs) for jobs,_ in worlds))
        read.update(options=[k for k in worlds[0][0] if k in common], candidate_count=len(worlds))
        ir["common_tasks"] = read["options"]
        ir["time_range"] = [min(totals := [sum(j.minutes for _,j,_ in jobs.values())
                                           for jobs,_ in worlds]), max(totals)]
        answers = {r["outcome"] for r in results}
        if len(answers) == 1 and "UNKNOWN" not in answers and not ir["truncated"]:
            answer = answers.pop()
            return dict(out, status="INVARIANT", outcomes={"@joint":answer},
                        derivations=[dict(method=CARD.key)], method_contracts=[asdict(CARD)],
                        explanations=["按各账户分别结转，共用时间，预计到账不计。"
                                      + ("全部约束可满足。" if answer == "PASS" else "资金、时间或前置条件不足。")])
        question = ("请缩小试算范围。" if ir["truncated"] else
                    "这些条件是否全部成立？请回答条件成立或条件不成立。" if branches else
                    "“它”指哪项任务？请回答“它指的是”加任务名。")
    except (ValueError, KeyError):
        question = "请核对账户归属、币种、月份和任务，明确转述或条件是否用于试算。"
    return dict(out, question=dict(text=question))
