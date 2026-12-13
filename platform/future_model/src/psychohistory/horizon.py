"""One explicitly scoped account, integer money and minutes. No spending authority."""

from dataclasses import dataclass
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


def solve(scope, initial, windows, jobs, *, carry, limit=50000, memo=True):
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
        or type(carry) != bool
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
        if not j.name or not j.first <= j.last < n or type(j.mandatory) != bool:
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
        if fragments.pop() not in ("够吗", "能一起做吗"):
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
            else:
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
        periods = list(map(lambda w: Window(**w), windows))
        plan = solve(
            ("我", account, currency),
            int(amount),
            periods,
            list(jobs.values()),
            carry=True,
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
