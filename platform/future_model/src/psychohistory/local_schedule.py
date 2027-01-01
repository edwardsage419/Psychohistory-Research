"""Finite declared envelopes. Cash is per window and account, never transferred."""
from itertools import product
from math import gcd
import re

from pydantic import BaseModel, ConfigDict, Field, model_validator
from .decision_joint_schedule import (ScheduleMode, ScheduleProblem, ScheduleTask,
                                      ScheduleSearchLimit, solve_joint_schedule)


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)


class Window(Strict):
    day: str = Field(pattern=r"^[\w-]{1,16}$")
    start: int = Field(ge=0, lt=1440)
    end: int = Field(gt=0, le=1440)
    funds: dict[str, int] = Field(min_length=1, max_length=4)
    held: dict[str, int] = Field(default_factory=dict)
    busy: list[list[int]] = Field(default_factory=list, max_length=12)

    @model_validator(mode="after")
    def bounds(self):
        if self.end <= self.start or not self.held.keys() <= self.funds.keys():
            raise ValueError("检查时段和账户")
        for account, value in (self.funds | self.held).items():
            if not re.fullmatch(r"[\w-]{1,16}", account) or not 0 <= value <= 10**10:
                raise ValueError("金额或账户无效")
        if any(not 0 <= v <= 10**10 for v in self.funds.values()):
            raise ValueError("金额无效")
        for a, b in self.busy:
            if not self.start <= a < b <= self.end:
                raise ValueError("占用超出时段")
        return self


class Job(Strict):
    name: str = Field(pattern=r"^[\w-]{1,24}$")
    account: str = Field(pattern=r"^[\w-]{1,16}$")
    cash: int = Field(ge=0, le=10**10)
    minutes: int = Field(gt=0, le=1440)
    days: list[str] = Field(min_length=1, max_length=7)
    after: list[str] = Field(default_factory=list, max_length=5)


class Plan(Strict):
    currency: str = Field(pattern="^(CNY|USD|EUR)$")
    windows: list[Window] = Field(min_length=1, max_length=7)
    jobs: list[Job] = Field(min_length=1, max_length=6)

    @model_validator(mode="after")
    def scope(self):
        days = {w.day:w for w in self.windows}
        names = {j.name for j in self.jobs}
        if len(days) != len(self.windows) or len(names) != len(self.jobs):
            raise ValueError("重复日期或任务")
        done = set()
        for j in self.jobs:
            if (not set(j.days) <= days.keys() or len(set(j.days)) != len(j.days)
                    or any(j.account not in days[d].funds for d in j.days)
                    or not set(j.after) <= names or len(set(j.after)) != len(j.after)):
                raise ValueError("核对任务、日期、前置关系和付款账户")
        for _ in names:
            done.update(j.name for j in self.jobs if set(j.after) <= done)
        if done != names:
            raise ValueError("依赖成环")
        return self


def solve(plan, limit=4096, *, fixed=None):
    """Enumerate windows then prove contiguous placement with CG11's exact DP."""
    fixed = fixed or {}
    days = {w.day:i for i,w in enumerate(plan.windows)}
    tasks = plan.jobs
    net = [{a:v-w.held.get(a,0) for a,v in w.funds.items()} for w in plan.windows]
    occupied = [{m for a,b in w.busy for m in range(a,b)} for w in plan.windows]
    gaps = dict(cash=max(0,sum(j.cash for j in tasks)-sum(sum(x.values()) for x in net)),
                minutes=max(0,sum(j.minutes for j in tasks)-
                            sum(w.end-w.start-len(b) for w,b in zip(plan.windows,occupied))))
    reasons = set()
    def result(status, witness=None):
        return dict(status=status, gaps=gaps, schedule=witness or [], conflicts=sorted(reasons),
                    currency=plan.currency, plan=plan.model_dump(), write=False)
    if any(v<0 for row in net for v in row.values()):
        reasons.add("已有承诺超过该账户额度")
        return result("INFEASIBLE")
    if any(gaps.values()):
        reasons.add("总量不足，先保留已有承诺，再考虑减少新增任务")
        return result("INFEASIBLE")
    cache = {}
    for count, choice in enumerate(product(*([fixed[j.name]["day"]] if j.name in fixed else j.days for j in tasks))):
        if count >= limit:
            return result("UNKNOWN")
        assigned = {j.name:days[d] for j,d in zip(tasks,choice)}
        if any(assigned[p]>assigned[j.name] for j in tasks for p in j.after):
            reasons.add("前置任务晚于后续任务")
            continue
        witness = []
        for i,w in enumerate(plan.windows):
            group = [j for j in tasks if assigned[j.name]==i]
            if not group:
                continue
            shortage = False
            for account,available in net[i].items():
                diff = sum(j.cash for j in group if j.account==account)-available
                if diff>0:
                    reasons.add(f"{w.day} {account} 在该分配下缺 {diff/100:g} {plan.currency}")
                    shortage = True
            diff = sum(j.minutes for j in group)-(w.end-w.start-len(occupied[i]))
            if diff>0:
                reasons.add(f"{w.day} 在该分配下缺 {diff} 分钟")
                shortage = True
            if shortage:
                break
            names = tuple(j.name for j in group)
            unit = gcd(w.end-w.start, *(j.minutes for j in group),
                       *(fixed[n]["start"]-w.start for n in names if n in fixed),
                       *(m-w.start for pair in w.busy for m in pair))
            size = (w.end-w.start)//unit
            if size > 12:
                reasons.add("时间粒度超过求解范围")
                return result("UNKNOWN")
            if (i,names) not in cache:
                def mode(j, k):
                    slot = fixed.get(j.name)
                    start = (slot["start"]-w.start)//unit if slot else 0
                    end = (slot["end"]-w.start)//unit if slot else size
                    return ScheduleMode(w.day,start,end,j.minutes//unit,j.cash,1<<k)
                items = tuple(ScheduleTask(j.name, (mode(j,k),),
                                           tuple(p for p in j.after if p in names))
                              for k,j in enumerate(group))
                problem = ScheduleProblem(size,sum(net[i].values()),(1<<len(group))-1,items,
                                          tuple(sorted({(m-w.start)//unit for m in occupied[i]})))
                try:
                    cache[i,names] = solve_joint_schedule(problem)
                except ScheduleSearchLimit:
                    return result("UNKNOWN")
            found = cache[i,names]
            if found is None:
                reasons.add(f"{w.day} 无连续时段或依赖冲突")
                break
            witness.extend(dict(name=p.task_id,day=w.day,start=w.start+p.start*unit,
                                end=w.start+p.end*unit) for p in found.placements)
        else:
            reasons.clear()
            return result("SCHEDULED", sorted(witness,key=lambda r:(days[r['day']],r['start'])))
    return result("INFEASIBLE")


DAY = r"周[一二三四五六日天]|今天|明天|后天"
SLOT = re.compile(rf"({DAY})\s*(\d{{1,2}}):(\d\d)[至到-](\d{{1,2}}):(\d\d)\s*(\w+?卡)(\d+)人民币")
TASK = re.compile(rf"([\u4e00-\u9fffA-Za-z]+?)(\d+)人民币(\d+)(小时|分钟)(?:用(\w+?卡))?(?:限({DAY}))?(?:依赖(\w+))?")


def compile_windows(text, previous=None):
    """Explicit weekday windows in one week or offsets from today, never a live calendar."""
    if previous:
        data = previous.model_dump()
        if text.startswith(("新增","再加")):
            task = TASK.fullmatch(text[2:].strip(" 。"))
            if not task:
                raise ValueError("请补充任务费用、时间和日期")
            n,c,t,u,a,d,p = task.groups()
            accounts = {key for w in previous.windows for key in w.funds}
            if not a and len(accounts)!=1:
                raise ValueError("需明确付款账户")
            data["jobs"].append(dict(name=n,account=a or next(iter(accounts)),cash=int(c)*100,
                minutes=int(t)*(60 if u=="小时" else 1),days=[d] if d else [w.day for w in previous.windows],
                after=[p] if p else []))
            return Plan(**data)
        change = re.fullmatch(rf"(\w+?)(?:改到|改为|改成|放宽到)({DAY}|\d+人民币|\d+小时)[。！]?",text)
        if not change:
            raise ValueError("请明确任务名和要修改的日期、费用或时长")
        name, value = change.groups()
        j = next((j for j in data["jobs"] if j["name"]==name),None)
        if j is None:
            raise ValueError("未找到任务")
        if value.endswith("人民币"):
            j["cash"] = int(value[:-3])*100
        elif value.endswith("小时"):
            j["minutes"] = int(value[:-2])*60
        else:
            j["days"] = [value.replace("周天","周日")]
        return Plan(**data)
    windows, jobs, commitments = [], [], []
    for piece in re.split(r"[，,。；;\n]+",text.strip("。 ，")):
        part = piece.strip().replace("周天","周日")
        if m := SLOT.fullmatch(part):
            day,h,a,k,b,account,cash = m.groups()
            if max(int(a),int(b))>=60:
                raise ValueError("分钟越界")
            windows.append(Window(day=day,start=int(h)*60+int(a),end=int(k)*60+int(b),
                                  funds={account:int(cash)*100}))
        elif m := re.fullmatch(rf"({DAY})已占(\d{{1,2}}):(\d\d)[至到-](\d{{1,2}}):(\d\d)",part):
            day,h,a,k,b = m.groups()
            if max(int(a),int(b))>=60:
                raise ValueError("分钟越界")
            commitments.append((day,[60*int(h)+int(a),60*int(k)+int(b)]))
        elif m := re.fullmatch(rf"({DAY})(\w+?卡)必留(\d+)人民币",part):
            day,account,cash=m.groups()
            commitments.append((day,{account:int(cash)*100}))
        elif m := TASK.fullmatch(part):
            jobs.append(m.groups())
        else:
            raise ValueError("请逐项写清时段、可用账户及任务费用和用时")
    order = ["周"+c for c in "一二三四五六日"] if windows and windows[0].day.startswith("周") else ["今天","明天","后天"]
    windows.sort(key=lambda w:order.index(w.day))
    days = [w.day for w in windows]
    for day,entry in commitments:
        if day not in days:
            raise ValueError("核对已有承诺日期")
        w = windows[days.index(day)]
        if isinstance(entry,list):
            w.busy.append(entry)
        elif set(entry)&w.held.keys():
            raise ValueError("重复承诺")
        else:
            w.held.update(entry)
    return Plan(currency="CNY",windows=[w.model_dump() for w in windows],jobs=[
        Job(name=n,account=a or next(iter(windows[0].funds)),cash=int(c)*100,
            minutes=int(t)*(60 if u=="小时" else 1),days=[d] if d else days,after=[p] if p else [])
        for n,c,t,u,a,d,p in jobs])
