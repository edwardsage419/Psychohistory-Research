"""One explicitly scoped account, integer money and minutes. No spending authority."""

from dataclasses import dataclass, replace
from itertools import chain
import re

from .plan_rules import derive, calculate, Catalog, Method


@dataclass(frozen=True)
class Window:
    minutes: int
    due: int = 0
    early: int = 0
    late: int = 0
    expected: int = 0
    reserve: int = 0
    floor: int = 0


@dataclass(frozen=True)
class Job:
    name: str
    first: int
    last: int
    minutes: int
    price: int
    needs: tuple = ()
    mandatory: bool = True
    value: int | None = None
    pay_by: int | None = None
    split_unit: int | None = None


def allocations(job):
    """Positive chunks count as work, payment at first work or earlier deadline."""
    if job.split_unit is None:
        for t in range(job.first, job.last + 1):
            yield ((t, job.minutes),)
        return

    def distribute(i, left, prefix):
        if i == job.last:
            yield prefix + (((i, left),) if left else ())
        else:
            for amount in range(0, left + 1, job.split_unit):
                yield from distribute(
                    i + 1, left - amount, prefix + (((i, amount),) if amount else ())
                )

    yield from distribute(job.first, job.minutes, ())


def check(*numbers):
    if any(type(x) is not int or not 0 <= x <= 10**12 for x in numbers):
        raise ValueError("nonnegative integer required")


def ledger(initial, windows, spend, used, carry=True):
    balance = initial
    rows = []
    for i, w in enumerate(windows):
        opening = balance if i == 0 or carry else 0
        low = opening + w.early - w.due - spend[i]
        balance = low + w.late
        rows.append(
            dict(
                period=i,
                opening=opening,
                early=w.early,
                due=w.due,
                spend=spend[i],
                reserve=w.reserve,
                minimum=w.floor,
                late=w.late,
                closing=balance,
                excluded=w.expected,
                gap=max(0, w.reserve + w.floor - low),
                minutes=used[i],
                available=w.minutes,
                overtime=max(0, used[i] - w.minutes),
            )
        )
    return dict(
        rows=rows,
        gap=max(r["gap"] for r in rows),
        closing=balance,
        feasible=not any(r["gap"] or r["overtime"] for r in rows),
        authority="NONE",
    )


def solve(
    scope, initial, windows, jobs, *, carry, limit=50000, memo=True, retain=False
):
    """DAG DP. Earlier jobs' periods are retained only for live edges.
    Equal resource states may be merged only for explicit additive utility.
    """
    check(initial, limit)
    if limit > 100000:
        raise ValueError("search budget")
    if (
        len(scope) != 3
        or not all(isinstance(x, str) and x.strip() for x in scope)
        or scope[2] not in ("CNY", "USD", "EUR")
    ):
        raise ValueError("owner, account, currency")
    n = len(windows)
    by_name = {j.name: j for j in jobs}
    if (
        not 1 <= n <= 6
        or len(jobs) > 12
        or len(by_name) != len(jobs)
        or type(carry) is not bool
    ):
        raise ValueError("scope")
    for w in windows:
        check(*vars(w).values())
    facts = []
    for j in jobs:
        check(j.first, j.last, j.minutes, j.price)
        if j.split_unit is not None:
            check(j.split_unit)
            if not j.minutes or not j.split_unit or j.minutes % j.split_unit:
                raise ValueError("split unit")
        if j.value is not None:
            check(j.value)
        if j.pay_by is not None:
            check(j.pay_by)
            if j.pay_by >= n:
                raise ValueError("payment window")
        if not j.name or not j.first <= j.last < n or type(j.mandatory) is not bool:
            raise ValueError("job")
        facts.extend((("depends", j.name, p), True, j.name) for p in j.needs)
    proof = derive(dict.fromkeys(by_name, "task"), facts, "needs").proof
    if any(("needs", a, a) in proof for a in by_name):
        raise ValueError("cycle")
    order = sorted(jobs, key=lambda j: sum(a == j.name for _, a, b in proof))
    scored = all(j.value is not None for j in jobs)
    frontier = [{"at": {}, "chunks": {}, "spend": [0] * n, "used": [0] * n, "score": 0}]
    count = merged = 0
    complete = True
    for k, j in enumerate(order):
        live = sorted({p for t in order[k + 1 :] for p in t.needs})
        following = {}
        for state in frontier:
            for chunks in chain(allocations(j), [] if j.mandatory else [None]):
                if count >= limit:
                    complete = False
                    break
                count += 1
                at = state["at"].copy()
                spend, used = state["spend"][:], state["used"][:]
                score = state["score"]
                parts = state["chunks"].copy()
                if chunks:
                    t = chunks[0][0]
                    if any(p not in at or at[p] >= t for p in j.needs):
                        continue
                    at[j.name] = chunks[-1][0]
                    parts[j.name] = chunks
                    spend[min(t, j.pay_by) if j.pay_by is not None else t] += j.price
                    for period, amount in chunks:
                        used[period] += amount
                    score += j.value or 0
                    if not ledger(initial, windows, spend, used, carry)["feasible"]:
                        continue
                key = (
                    (tuple(spend), tuple(used), tuple(at.get(p) for p in live))
                    if memo and scored
                    else count
                )
                if key in following:
                    merged += 1
                    if following[key]["score"] >= score:
                        continue
                following[key] = dict(
                    at=at, chunks=parts, spend=spend, used=used, score=score
                )
            if not complete:
                break
        frontier = list(following.values())
        if not complete:
            if k + 1 != len(order):
                frontier = []
            break
    candidates = [
        s
        for s in frontier
        if ledger(initial, windows, s["spend"], s["used"], carry)["feasible"]
    ]
    best = max(candidates, key=lambda s: s["score"], default=None)
    witness = None
    if best:
        witness = ledger(initial, windows, best["spend"], best["used"], carry)
        witness.update(
            at=best["at"],
            chunks=best["chunks"],
            value=best["score"] if scored else None,
        )
    return dict(
        scope=scope,
        carry=carry,
        complete=complete,
        explored=count,
        merged=merged,
        optimal=bool(best and scored and complete),
        witness=witness,
        allocations=[x["chunks"] for x in candidates] if retain else None,
        alternatives=[] if scored and memo else [x["at"] for x in candidates],
        upper=sum(j.value for j in jobs) if scored else None,
        authority="NONE",
    )


def trial(
    initial, due, receipt, before, confirmed, price, reserve, minutes, capacity=60
):
    check(initial, due, receipt, price, reserve, minutes, capacity)
    if before not in (0, 1) or confirmed not in (0, 1):
        raise ValueError("event qualification")
    available = receipt if confirmed else 0
    windows = [
        Window(0, due, reserve=reserve),
        Window(
            capacity,
            early=available if before else 0,
            late=0 if before else available,
            expected=receipt - available,
            reserve=reserve,
        ),
    ]
    return ledger(initial, windows, [0, price], [0, minutes])


BALANCE = Method(
    "prefix-balance/1",
    ("initial", "windows", "jobs"),
    "ledger",
    "closing = opening + early - due - spend + late",
    "同一账户按月结转，先付款后到账的款项不计入付款余额",
    "仅按期末总额会漏掉付款缺口",
    source="CG08/horizon/1",
    units=("account currency", "min"),
)


def opportunity(scope, initial, windows, jobs, *, carry, limit=50000):
    if not jobs or any(j.value is None for j in jobs):
        raise ValueError("explicit additive utility required")
    result = solve(scope, initial, windows, jobs, carry=carry, limit=limit, memo=False)
    if not result["complete"] or not result["witness"]:
        return dict(complete=result["complete"], opportunity=None, authority="NONE")
    sets = {tuple(sorted(w)) for w in result["alternatives"]}
    values, trace = calculate(
        dict(
            scores={j.name: j.value for j in jobs},
            bundles=[dict(tasks=list(s)) for s in sorted(sets)],
        ),
        ["opportunity"],
        Catalog().active(0),
    )
    optimum = values["opportunity"]
    cancelled = {}
    for job in jobs:
        allowed = [
            sum(values["scores"][x] for x in group)
            for group in sets
            if job.name not in group
        ]
        cancelled[job.name] = optimum["best"] - max(allowed) if allowed else None
    return dict(
        complete=True,
        opportunity=optimum,
        cancellation=cancelled,
        trace=trace,
        authority="NONE",
    )


INTRO = re.compile(
    r"^我的([一-鿿A-Za-z]{1,12})账户有([0-9]{1,10})(人民币|美元|欧元)，余额结转"
)
WINDOW = re.compile(
    r"(本月|下月|第三个月|第四个月|第五个月|第六个月)有([0-9]{1,6})分钟"
)
FLOW = re.compile(
    r"(先到账|付款后到账|预计到账|必须支付|预留)([0-9]{1,10})(人民币|美元|欧元)"
)
TASK = re.compile(
    r"([一-鿿A-Za-z]{1,16}?)要([0-9]{1,10})(人民币|美元|欧元)和([0-9]{1,6})分钟"
)


MONTHS = ("本月", "下月", "第三个月", "第四个月", "第五个月", "第六个月")
ATTRIBUTE = re.compile(r"(.+?)(最晚完成于|最晚付款于|依赖|可加价值|可选|每段)(.*)")


def schedule_answer(out, plan, scope, initial, periods, jobs, optimizing):
    ir = out["semantic_ir"]
    ir.update(
        plan=plan,
        jobs=[vars(j) for j in jobs],
        periods=[vars(w) for w in periods],
        initial=initial,
    )
    witness = plan["witness"]
    out["readback"].update(
        options=[j.name for j in jobs],
        candidate_count=1,
        query="如何安排可加价值最高？" if optimizing else "能安排完所有任务吗？",
    )
    if not plan["complete"]:
        return dict(
            out,
            question=dict(text="搜索达到上限，请缩短周期或减少任务。"),
            explanations=["已保留搜索边界，没有最优性证明。"],
        )
    if not witness:
        return dict(
            out,
            status="INVARIANT",
            outcomes={"@joint": "FAIL"},
            explanations=["已枚举允许的安排，没有同时满足时间、资金及依赖的计划。"],
        )
    lines = []
    for name, chunks in witness["chunks"].items():
        lines.append(
            name
            + "安排在"
            + "、".join(f"{MONTHS[t]} {minutes}分钟" for t, minutes in chunks)
        )
    if optimizing:
        losses = opportunity(scope, initial, periods, jobs, carry=True, limit=5000)
        ir["comparison"] = losses
        lines.append(f"按给出的可加价值，最优为{witness['value']}分。")
        if losses["opportunity"]:
            for name, v in losses["opportunity"]["losses"].items():
                lines.append(f"必选{name}时" + ("不可行" if v is None else f"少{v}分"))
    lines.extend(
        f"{MONTHS[r['period']]}期末余额{r['closing']} {scope[2]}，占用{r['minutes']}/{r['available']}分钟。"
        for r in witness["rows"]
    )
    return dict(
        out,
        status="INVARIANT",
        outcomes={"@joint": "PASS"},
        explanations=lines,
        derivations=[dict(method=BALANCE.key, rows=witness["rows"])],
        method_contracts=[vars(BALANCE)],
    )


def conversation(turns):
    """Closed clauses. No carry assumptions, no ignored suffixes."""
    from .joint_plan import valid

    text = turns[0].text
    intro = INTRO.match(text)
    account, amount, unit = intro.groups()
    currency = {"人民币": "CNY", "美元": "USD", "欧元": "EUR"}[unit]
    ir = dict(
        version="cg08/1",
        qualification="unconfirmed",
        authority="NONE",
        sources=[t.describe() for t in turns],
        account=account,
        currency=currency,
    )
    out = dict(
        version="1.4.0",
        authority="NONE",
        status="UNKNOWN",
        scope="HYPOTHETICAL",
        admission="NOT_ADMITTED",
        semantic_ir=ir,
        outcomes={"@joint": "UNKNOWN"},
        readback=dict(
            query="跨月资金和时间够吗？",
            options=[],
            limits=[],
            candidates=[],
            candidate_count=0,
        ),
    )
    windows, jobs = [], {}
    try:
        fragments = text[intro.end() :].strip("，？。").split("，")
        query = fragments.pop()
        optimizing = query == "怎样安排价值最高"
        attributes = []
        if not optimizing and query not in ("够吗", "能一起做吗"):
            raise ValueError
        for part in fragments:
            if m := WINDOW.fullmatch(part):
                if (
                    len(windows) >= 6
                    or m[1]
                    != ("本月", "下月", "第三个月", "第四个月", "第五个月", "第六个月")[
                        len(windows)
                    ]
                ):
                    raise ValueError
                windows.append(dict(minutes=int(m[2])))
            elif windows and (m := FLOW.fullmatch(part)) and m[3] == unit:
                key = {
                    "先到账": "early",
                    "付款后到账": "late",
                    "预计到账": "expected",
                    "必须支付": "due",
                    "预留": "reserve",
                }[m[1]]
                if key in windows[-1]:
                    raise ValueError
                windows[-1][key] = int(m[2])
            elif (
                windows
                and (m := TASK.fullmatch(part))
                and m[3] == unit
                and m[1] not in jobs
            ):
                i = len(windows) - 1
                jobs[m[1]] = Job(valid(m[1]), i, i, int(m[4]), int(m[2]))
            elif m := ATTRIBUTE.fullmatch(part):
                attributes.append(m.groups())
            else:
                raise ValueError
        seen = set()
        for name, attr, raw in attributes:
            if name not in jobs or (name, attr) in seen:
                raise ValueError
            seen.add((name, attr))
            job = jobs[name]
            if attr == "依赖" and raw in jobs:
                job = replace(job, needs=(raw,))
            elif attr == "可选" and not raw and optimizing:
                job = replace(job, mandatory=False)
            elif attr == "最晚完成于":
                job = replace(job, last=MONTHS.index(raw))
            elif attr == "最晚付款于":
                job = replace(job, pay_by=MONTHS.index(raw))
            elif (
                attr == "可加价值" and optimizing and re.fullmatch("[0-9]{1,7}分", raw)
            ):
                job = replace(job, value=int(raw[:-1]))
            elif attr == "每段" and re.fullmatch("[0-9]{1,6}分钟", raw):
                job = replace(job, split_unit=int(raw[:-2]))
            else:
                raise ValueError
            jobs[name] = job
        if optimizing and any(j.value is None for j in jobs.values()):
            raise ValueError
        if len(windows) < 2 or not jobs:
            raise ValueError
        for turn in turns[1:]:
            if turn.text == "下月到账推迟到付款后" and "early" in windows[1]:
                windows[1]["late"] = windows[1].get("late", 0) + windows[1].pop("early")
            elif turn.text.startswith("取消") and turn.text[2:] in jobs:
                del jobs[turn.text[2:]]
            else:
                raise ValueError
        periods = [Window(**w) for w in windows]
        plan = solve(
            ("我", account, currency),
            int(amount),
            periods,
            list(jobs.values()),
            carry=True,
        )
        if attributes or optimizing:
            if not jobs:
                raise ValueError
            return schedule_answer(
                out,
                plan,
                ("我", account, currency),
                int(amount),
                periods,
                list(jobs.values()),
                optimizing,
            )
        spend = [
            sum(j.price for j in jobs.values() if j.first == i)
            for i in range(len(periods))
        ]
        used = [
            sum(j.minutes for j in jobs.values() if j.first == i)
            for i in range(len(periods))
        ]
        book = ledger(int(amount), periods, spend, used)
    except (ValueError, IndexError):
        return dict(
            out,
            question=dict(
                text="请核对月份顺序、同一账户币种、到账顺序和各任务的分钟数。"
            ),
        )
    ir.update(plan=plan, ledger=book, jobs=[vars(j) for j in jobs.values()])
    out["readback"].update(options=list(jobs), candidate_count=1)
    return dict(
        out,
        status="INVARIANT",
        outcomes={"@joint": "PASS" if book["feasible"] else "FAIL"},
        derivations=[dict(method=BALANCE.key, rows=book["rows"])],
        method_contracts=[vars(BALANCE)],
        explanations=[
            f"第{r['period'] + 1}月末余额{r['closing']}{unit}，付款时缺口{r['gap']}{unit}，"
            f"未计预计到账{r['excluded']}{unit}，用时{r['minutes']}/{r['available']}分钟。"
            for r in book["rows"]
        ],
    )


def robust(scope, scenarios, jobs, *, carry, limit=5000):
    """Here-and-now schedules. Each scenario supplies exact additive job scores.
    Compare against a clairvoyant optimum, with identical tasks and horizons.
    """
    if not 1 <= len(scenarios) <= 8 or len({len(w) for _, w, _ in scenarios}) != 1:
        raise ValueError("aligned scenarios required")
    if len({j.name for j in jobs}) != len(jobs):
        raise ValueError("duplicate job")
    maps = []
    for initial, windows, values in scenarios:
        if set(values) != {j.name for j in jobs}:
            raise ValueError("scenario scores")
        scored = [replace(j, value=values[j.name]) for j in jobs]
        result = solve(
            scope,
            initial,
            windows,
            scored,
            carry=carry,
            limit=limit,
            memo=False,
            retain=True,
        )
        if not result["complete"]:
            return dict(complete=False, authority="NONE", plans=None)
        feasible = {
            tuple(sorted(s.items())): sum(values[name] for name in s)
            for s in result["allocations"]
        }
        if not feasible:
            return dict(
                complete=True, authority="NONE", plans=[], infeasible_scenario=len(maps)
            )
        maps.append(feasible)
    optimum = [max(v.values()) for v in maps]
    common = set.intersection(*(set(v) for v in maps))
    regrets = {
        key: max(opt - v[key] for opt, v in zip(optimum, maps)) for key in common
    }
    bound = min(regrets.values(), default=None)
    return dict(
        complete=True,
        authority="NONE",
        optimum=optimum,
        worst_regret=bound,
        plans=[dict(k) for k in sorted(common) if regrets[k] == bound],
    )
