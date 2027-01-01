"""Read-only cross-day and optional-goal comparisons on explicitly scoped accounts."""
from copy import deepcopy
from itertools import product, permutations
import re
from typing import Literal

from .local_budget import funds, require, cents, M
from .local_schedule import Plan, solve


class Comparison(Plan):
    currency: Literal["元"]


def options(plan, roles, limit=4096):
    """Inclusion-maximal sets only. Every feasible set contains all hard goals."""
    jobs = {j.name:j for j in plan.jobs}
    require(roles.keys()==jobs.keys() and len(plan.windows)==1)
    w = plan.windows[0]
    hard = {n for n in jobs if roles[n]=="必须"}
    optional = [n for n in jobs if roles[n]=="可选"]
    require(optional and set(roles.values()) <= {"必须","可选","前置"})
    free = w.end-w.start-len({i for a,b in w.busy for i in range(a,b)})
    feasible = []
    for bits in product((False,True), repeat=len(optional)):
        goals = hard | {n for n,b in zip(optional,bits) if b}
        tasks = set(goals)
        for _ in jobs:
            tasks.update(p for n in tuple(tasks) for p in jobs[n].after)
        if (tasks-goals).intersection(optional):
            continue
        selected = [j for n,j in jobs.items() if n in tasks]
        left = {a:v-w.held.get(a,0)-sum(j.cash for j in selected if j.account==a)
                for a,v in w.funds.items()}
        if min(left.values()) < 0:
            continue
        witness = []
        if selected:
            result = solve(plan.model_copy(update={"jobs":selected}),limit)
            if result["status"]=="UNKNOWN":
                return dict(status="UNKNOWN",conflicts=["求解截断，无法确认全部取舍"])
            if result["status"]!="SCHEDULED":
                continue
            witness = result["schedule"]
        feasible.append(dict(goals=sorted(goals),left=left,schedule=witness,
                             minutes=free-sum(j.minutes for j in selected)))
    rows = [r for r in feasible if not any(set(r["goals"])<set(s["goals"]) for s in feasible)]
    differences = []
    for i,j in permutations(range(len(rows)),2):
        x,y = rows[i],rows[j]
        a,b = set(x["goals"]),set(y["goals"])
        differences.append(dict(origin=i,target=j,gain=sorted(b-a),give_up=sorted(a-b),
            extra_cents={k:v-y["left"][k] for k,v in x["left"].items()},
            extra_minutes=x["minutes"]-y["minutes"]))
    return dict(status="OPTIONS" if any(r["goals"] for r in rows) else "INFEASIBLE",
                choices=rows,differences=differences,hard=sorted(hard))


NAME = r"([A-Za-z一-龥]{1,16}?)"
CARD = r"([A-Z])卡"
DAY = r"(周[一二三四五六日])"
DAYS = ["周"+n for n in "一二三四五六日"]


def goals(parts,opening):
    roles,jobs,held,busy = {},[],{},[]
    end = None
    for part in parts:
        if m := re.fullmatch(r"可用([1-9][0-9]?)小时",part):
            require(end is None)
            end = int(m[1])*60
        elif m := re.fullmatch(r"第([1-9][0-9]?)小时已占",part):
            busy.append([60*(int(m[1])-1),60*int(m[1])])
        elif m := re.fullmatch(CARD+"必留"+M,part):
            require(m[1] not in held)
            held[m[1]] = cents(m[2])
        else:
            m = re.fullmatch("(必须|可选|前置)"+NAME+"用"+CARD+M+
                             r"([1-9][0-9]{0,3})(小时|分钟)(?:依赖([一-龥A-Za-z]+))?",part)
            require(m and not re.search("不要|如果|或者|可能|未定|他人|朋友|同事",m[2]))
            roles[m[2]] = m[1]
            jobs.append(dict(name=m[2],account=m[3],cash=cents(m[4]),
                minutes=int(m[5])*(60 if m[6]=="小时" else 1),days=["相对时间"],after=[m[7]] if m[7] else []))
    plan = Comparison(currency="元",windows=[dict(day="相对时间",start=0,end=end,funds=opening,
                                                  busy=busy,held=held)],jobs=jobs)
    return dict(options(plan,roles),comparison=plan.model_dump(),roles=roles,
                assumption="从可用时段起点计时，金额按同一单位。仅比较，不排序。")


def parse(text):
    parts = [p.strip() for p in re.split("[，,]",text.rstrip("。？?"))]
    opening = {}
    while parts and (m := re.fullmatch(CARD+M,parts[0])):
        require(m[1] not in opening)
        opening[m[1]] = cents(m[2])
        parts.pop(0)
    require(opening and parts)
    if any(p.startswith("可选") for p in parts):
        return goals(parts,opening)
    m = re.fullmatch(CARD+"已付"+M,parts.pop(0))
    require(m and parts)
    account, paid = m[1],cents(m[2])
    m = re.fullmatch("该笔退款"+M+"(未到账|已到账|到账未定)",parts.pop(0))
    require(m and len(parts) in (4,5))
    state = {"未到账":"pending","已到账":"settled","到账未定":"unknown"}[m[2]]
    data = dict(opening=opening,events=[["payment",account,-paid,"settled",None],
                ["refund",account,cents(m[1]),state,"payment"]],jobs={})
    for part in parts[:2]:
        m = re.fullmatch(DAY+NAME+"用"+CARD+"(?:或"+CARD+")?"+M,part)
        require(m and m[2] not in data["jobs"] and m[3] in opening and
                not re.search("如果|可能|不要|不|或|同事|朋友|他",m[2]))
        data["jobs"][m[2]] = [m[1],m[3],cents(m[5])]
        if m[4]:
            require(m[4] in opening and m[4]!=m[3] and "allowed" not in data)
            data.update(allowed=[m[3],m[4]],subject=m[2])
    m = re.fullmatch(r"各([1-9])小时",parts[2])
    require(m and parts[3] in ["顺序不限",*(n+"在先" for n in data["jobs"])])
    data.update(minutes=int(m[1])*60,first=None if parts[3]=="顺序不限" else parts[3][:-2])
    if len(parts)==5:
        require(parts[4] in ("有任一可行吗","哪些可行"))
        data["goal"] = parts[4]
    require("allowed" not in data or "goal" in data)
    return dict(portfolio=data)


def revise(data,text,answer):
    jobs = data["jobs"]
    if answer:
        require(data["events"][1][3]=="unknown" and text in ("未到账","已到账"))
        data["events"][1][3] = "settled" if text=="已到账" else "pending"
    elif text=="顺序不限" or text.endswith("在先") and text[:-2] in jobs:
        data["first"] = None if text=="顺序不限" else text[:-2]
    elif text.startswith("只改") and text[2:] in jobs:
        data["focus"] = text[2:]
        return
    else:
        if m := re.fullmatch(DAY+"(?:再)?做"+NAME,text):
            text = m[2]+"改到"+m[1]
        if m := re.fullmatch("用"+CARD+"付"+NAME,text):
            text = m[2]+"改用"+m[1]+"卡"
        m = re.fullmatch(r"([一-龥A-Za-z]*?)(?:(?:改用|就用|刷|换成)"+CARD+
                         "|(?:改到|挪到|放到)"+DAY+"|(?:现在要|改为|改成)"+M+")",text)
        require(m)
        n = m[1] if m[1] not in ("","它") else data.get("focus")
        require(n in jobs)
        if m[2]:
            require(m[2] in data["opening"])
            jobs[n][1] = m[2]
            if data.get("subject")==n:
                del data["allowed"],data["subject"]
        elif m[3]:
            jobs[n][0] = m[3]
        else:
            jobs[n][2] = cents(m[4])
    data.pop("focus",None)


def scenario(data,account,state):
    events = deepcopy(data["events"])
    events[1][3] = state
    left = funds(data["opening"],events,dict.fromkeys(data["opening"],0))
    windows,jobs,by_day = [],[],[]
    for d in DAYS:
        needs = dict.fromkeys(left,0)
        for n,(day,a,price) in data["jobs"].items():
            if day!=d:
                continue
            if n==data.get("subject"):
                a = account
            needs[a] += price
            left[a] -= price
            first = data["first"]
            jobs.append(dict(name=n,days=[d],account=a,cash=price,minutes=data["minutes"],
                             after=[first] if first and n!=first else []))
        if any(j["days"]==[d] for j in jobs):
            windows.append(dict(day=d,start=540,end=660,funds=needs))
            by_day.append(dict(day=d,left=left.copy()))
    result = solve(Comparison(currency="元",windows=windows,jobs=jobs))
    status = "SHORT" if min(left.values())<0 else result["status"]
    return dict(account=account,state=state,status=status,left=left,by_day=by_day,
                schedule=result["schedule"] if status=="SCHEDULED" else [])


def compare(text,old,answer):
    if "comparison" in old:
        raw = deepcopy(old["comparison"])
        match = re.fullmatch(NAME+"(?:改用"+CARD+"|改为(?:"+M+"|([1-9][0-9]?)(小时|分钟)))",text)
        require(match)
        job = next((j for j in raw["jobs"] if j["name"]==match[1]),None)
        require(job)
        if match[2]:
            job["account"] = match[2]
        elif match[3]:
            job["cash"] = cents(match[3])
        else:
            job["minutes"] = int(match[4])*(60 if match[5]=="小时" else 1)
        rows = options(Comparison(**raw),old["roles"])
        return dict(rows,comparison=raw,roles=old["roles"],assumption=old["assumption"])
    if "portfolio" in old:
        data = deepcopy(old["portfolio"])
        revise(data,text,answer)
    else:
        result = parse(text)
        if "portfolio" not in result:
            return result
        data = result["portfolio"]
    status = data["events"][1][3]
    states = ["pending","settled"] if status=="unknown" else [status]
    rows = [scenario(data,a,s) for a,s in product(data.get("allowed",[None]),states)]
    sets = [{r["account"] for r in rows if r["state"]==s and r["status"]=="SCHEDULED"} for s in states]
    any_ok = data.get("goal")=="有任一可行吗"
    ask = bool(sets[0])!=bool(sets[-1]) if any_ok else sets[0]!=sets[-1]
    result = dict(portfolio=data,scenarios=rows,status="CONDITIONAL",hypothetical=status=="unknown",
                  assumption="假设各日 09:00–11:00 连续空闲，账户跨日共用，金额同单位。仅作条件比较。")
    if any(r["status"]=="UNKNOWN" for r in rows):
        result.update(status="UNKNOWN",conflicts=["排程超出求解范围"])
    elif ask:
        result.update(question="该笔退款已到账还是未到账？",status="UNKNOWN")
    return result
