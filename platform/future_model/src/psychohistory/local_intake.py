"""Compositional, read-only resource questions with scalar evidence."""
from copy import deepcopy
from dataclasses import asdict, dataclass
from hashlib import sha256
from itertools import combinations
import re
from .local_budget import budget, traced
from .local_portfolio import compare
from .semantic_compiler import BOUNDED, scalar
from .local_schedule import compile_windows, Plan, solve

PERIOD = re.compile(r"上个月|上月|上周|本月|这个月|本周|这周|今天|明天|下周|下月")
UNSAFE = re.compile(r"如果|若是|据说|也许|假如|尚未确定|不确定|不算|除去|扣掉|至少|最多|人均|每天|每人|分别|折扣|约需|所剩|只要|暂借|借款|押金|借给|付过|分期|港元|日元|外汇|工资|薪水|已花|多花|还要还|还得还|未付|尾款|美金|英镑|转出|延期|不再|不对|不足|只算|待收|[<>±%％]|[甲乙主副]卡|或许|大概|至少|不超过|可能|除非|别人|同事|朋友|室友|[他她你]|听说|不是|不想|别买|不要|不用|取消|撤销|撤回|改错|每[月周天]|[负\-~～]|到\d|至\d|转账|外币|美元|欧元|[卡账]户|银行卡|信用卡")
SPLIT = re.compile(r"[^，。！？；,;?！\n]+")
EDIT = re.compile(r"(?:价格|费用|时间|耗时)?(?:改成|改为|调整为|现在只卖|变成|换成|更正为)")
POOL = re.compile(r"预算|可用|能花|能用|有$|共有|只有|腾出|总共|空出|剩下|只剩|可支配|余额")
HARD = re.compile(r"必须|必要|已承诺|保留|得留|已有|老任务|留着|固定支出|原来|^留")
PENDING = re.compile(r"没到账|未到账|没来|尚未收到|未收到|还没到")
PAST = re.compile(r"实际|最后|记录了|记了")
FORECAST = re.compile(r"原定|计划|定了")
SKIP = re.compile(r"^(?:临时有事|重新算一下|.*(?:够吗|够不够|差多少|能买吗|能一起做吗|同时完成|安排得下吗)|.*完成量.*|允许保存.*|确认保存|可以|同意试算)$")
UNKNOWN = dict(priority=None, probability=None, outcome=None, cause=None, authority="NONE", write=False)


@dataclass(frozen=True)
class Fact:
    role: str
    name: str
    dimension: str
    value: int
    currency: str | None
    unit: str
    turn: int
    start: int
    end: int
    literal: str
    clause: str
    source: str
    owner: str = "本人陈述"


def label(left, right):
    left = re.sub(r"^(?:我|想要|打算|计划|想|再|另|还|买双|买|和|与|及|、|给|另外|新添)+","",left)
    left = re.sub(r"(?:需要|要花|花费|花|需|用|要|价格|费用|耗时|各|记了|定了)$","",left)
    if left:
        return left
    return re.split(r"够|差|能否|可以|[吗呢]|一起|都能",right.removeprefix("的"))[0]


def intake(text, turn=0, prior=None, answer=False):
    old = prior or {}
    if old.get("issues"):
        return dict(UNKNOWN,status="UNKNOWN",issues=old["issues"],question="上轮有未核实条件，请新开问题重新描述。")
    portfolio = "portfolio" in old or "comparison" in old or not old and re.match(r"[A-Z]卡",text)
    specific = ("budget" in old or re.search("上月结余|商品打|手续费|每[把件本个张份台]|其中.*未到账|退款.*已到账",text)
                or not old and re.match(r"(本月|本周|今天|这周|这个月)(有|可用|预算|总额)[0-9.]+元[，,]买",text)
                or not old and "未到账" in text and "买" in text and "退款" not in text)
    if portfolio or specific:
        try:
            if old and not any(k in old for k in ("portfolio","comparison","budget")):
                raise ValueError("请重新说明比较范围")
            return traced({**UNKNOWN,**(compare if portfolio else budget)(text,old,answer)},text,turn,old)
        except ValueError:
            return traced(dict(UNKNOWN,status="UNKNOWN",issues=["未能核实完整口径"],
                               conflicts=["请新开问题，逐项列明账户、金额、对象、到账和计价范围。"]),text,turn,old)
    if not old and re.search(r"买(?:[0-9一二两三四五六七八九十]+[把件本个张份台])|[0-9]折|[A-Z]卡.*元|另收|未到账.*其中",text):
        return dict(UNKNOWN,status="UNKNOWN",issues=["口径不明"],conflicts=["请用完整计价和账户条件重新试算。"])
    if ":" in text or old.get("plan"):
        try:
            if re.search("如果|他人|同事|未到账|也许|朋友|可能|无需|未定|不确定|取消|撤销|不去",text):
                raise ValueError("条件未确认")
            plan = compile_windows(text,Plan(**old["plan"]) if old.get("plan") else None)
            return {**UNKNOWN,**solve(plan),"sources":[*old.get("sources",[]),text],
                    "change":old.get("status"),"turn":turn,
                    "previous_schedule":old.get("schedule"),"previous_gaps":old.get("gaps"),
                    "evidence":[*old.get("evidence",[]),*[
                        dict(turn=turn,start=m.start(),end=m.end(),literal=m[0],source=sha256(text.encode()).hexdigest())
                        for m in SPLIT.finditer(text)]]}
        except (ValueError,IndexError):
            return dict(UNKNOWN,status="UNKNOWN",question="请核对日期、时段、账户、依赖及任务名。")
    facts = deepcopy(old.get("facts",[]))
    changes, issues, candidates = [], [], []
    period = old.get("period")
    refused = bool(re.search("不想说|不回答|拒答|不方便|先不说|不提供",text))
    if UNSAFE.search(text) and not refused:
        issues.append("条件、主体、币种或撤回范围尚不明确")
    periods = {p.replace("这周","本周").replace("这个月","本月").replace("上个月","上月")
               for p in PERIOD.findall(text)}
    if periods and not text.startswith("允许保存"):
        if len(periods)>1 or period and period not in periods:
            issues.append("期间不一致")
        else:
            period = next(iter(periods))
    source = sha256(text.encode()).hexdigest()
    if re.search(r"\d,\d|\d[.。]\s+\d",text):
        issues.append("请去掉数字分隔符")
    for piece in SPLIT.finditer(text):
        clause = piece[0]
        matches = list(BOUNDED.finditer(clause))
        if not matches:
            # A bare number may inherit only the exact unit of one named item.
            bare = re.fullmatch(r"(.+?)(?:价格|时间)?(?:改为|改成|调整为)([0-9]+)",clause)
            if bare:
                options = [f for f in facts if f["name"]==bare[1] and f["role"]=="task"]
                if len(options)==1 and options[0]["turn"]<turn and options[0]["literal"].endswith(options[0]["unit"]):
                    prev = options[0]
                    token = BOUNDED.fullmatch(bare[2]+prev["unit"])
                    amount = scalar(token,100) if token else {}
                    if amount.get("amount") is not None and amount["currency"]==prev["currency"]:
                        new = dict(prev,turn=turn,start=piece.start()+bare.start(2),end=piece.end(),
                                   literal=bare[2],value=amount["amount"],source=source,clause=clause,
                                   inherited_unit_from=prev["source"])
                        facts[facts.index(prev)] = new
                        candidates.append(new)
                        changes.append(dict(before=prev,after=new))
                        continue
            if not refused and not SKIP.fullmatch(clause.strip()) and clause.strip():
                issues.append("尚未理解“"+clause+"”")
            continue
        for index, m in enumerate(matches):
            val = scalar(m,100)
            dim = "minutes" if val["dimension"] else "cash"
            before = clause[matches[index-1].end() if index else 0:m.start()]
            after = clause[m.end():matches[index+1].start() if index+1<len(matches) else None]
            before = PERIOD.sub("",before).strip()
            if index and "的" in before and "和" in before:
                before = before.rsplit("和",1)[1]
            if index+1<len(matches):
                after = re.split("和|及|与|、",after)[0]
            context = before+after
            if re.search(r"\d",context) or val["amount"] is None or val["currency"] not in (None,"CNY"):
                issues.append("数值、区间或币种不明确")
                continue
            previous = None
            names = []
            if answer and len(matches)==1 and not context and old.get("missing")==dim:
                role, names = "capacity",["可用"]
            elif EDIT.search(before):
                target = EDIT.split(before)[0].strip("我把将")
                options = [f for f in facts if f["dimension"]==dim and f["name"]==target]
                if len(options)!=1 or options[0]["role"] in ("mandatory","pending"):
                    issues.append("没有唯一可修订的前件")
                    continue
                previous = options[0]
                role,names = previous["role"],[target]
            elif PENDING.search(context):
                role,names = "pending",["待到账"]
            elif "退款" in context or "收入" in context or "到账" in context:
                issues.append("请按已到账后的实际可用额重报")
                continue
            elif index and not before and candidates and candidates[-1]["dimension"]!=dim:
                role,names = candidates[-1]["role"],[candidates[-1]["name"]]
            elif HARD.search(context):
                role,names = "mandatory",["已有承诺"]
            elif POOL.search(context):
                role,names = "capacity",["可用"]
            elif PAST.search(before):
                role,names = "actual",["本人实绩"]
            elif FORECAST.search(before) and (PAST.search(text) or period in ("上周","上月")):
                role,names = "forecast",["原计划"]
            else:
                role = "task"
                name = label(before,after)
                names = re.split("和|与|、",name) if before.endswith("各") else [name]
                if any(not re.fullmatch(r"[\u4e00-\u9fffA-Za-z]{1,18}",n) or
                       re.search(r"和|或者|或|不|它|那个|应付|已付|还款|欠|剩余|转入|上限|余额",n) for n in names):
                    issues.append("请明确每件事的名称和用量")
                    continue
            for name in names:
                item = asdict(Fact(role,name,dim,val["amount"],val["currency"],val["unit"],
                                   turn,piece.start()+m.start(),piece.start()+m.end(),m[0],clause,source))
                candidates.append(item)
                existing = [f for f in facts if (f["role"],f["name"],f["dimension"])==(role,name,dim)]
                if existing:
                    previous = existing[0]
                    if previous["value"]==item["value"] and previous["turn"]<turn and role=="mandatory":
                        continue
                    if previous["turn"]==turn or not (EDIT.search(before) or role=="capacity"):
                        issues.append("同一事项可能重复")
                        continue
                    facts.remove(previous)
                    changes.append(dict(before=previous,after=item))
                facts.append(item)
    if len(facts)>32:
        return dict(UNKNOWN,status="UNKNOWN",issues=["事项过多"],question="请按同一时段合并说明。")
    dims = {}
    for dim in ("cash","minutes"):
        rows = [r for r in facts if r["dimension"]==dim]
        if not rows:
            continue
        if dim=="cash" and len({r["currency"] for r in rows if r["role"]!="pending"})>1:
            issues.append("币种口径不一致")
            continue
        sums = {role:sum(r["value"] for r in rows if r["role"]==role)
                for role in ("mandatory","task","pending")}
        cap = next((r["value"] for r in rows if r["role"]=="capacity"),None)
        total = sums["mandatory"]+sums["task"]
        dims[dim] = dict(**sums,capacity=cap,required=total,
                         shortfall=None if cap is None else max(0,total-cap),
                         remaining=None if cap is None else cap-total)
    data = dict(UNKNOWN, facts=facts,candidates=candidates,changes=changes,period=period,turn=turn,
                issues=issues,dimensions=dims,pending_counted=False,calendar=None,
                previous_dimensions=old.get("dimensions"),
                currency=next((r["currency"] for r in facts if r["dimension"]=="cash"),None))
    review = {r["role"]:r["value"] for r in facts if r["role"] in ("forecast","actual")}
    if review and len(review)==len(facts)==2 and set(dims)=={"minutes"} and not issues:
        return dict(data,status="REVIEW",delta=review["actual"]-review["forecast"],**review)
    missing = next((d for d,r in dims.items() if r["capacity"] is None),None)
    if missing:
        data["missing"] = missing
    if not candidates and not refused and not text.startswith("允许保存"):
        issues.append("没有可核实的新数值")
    if issues or review or refused or not any(f["role"]=="task" for f in facts):
        question = None if refused else (issues[0]+"，能换个说法吗？" if issues else "想安排哪件事，需要多少钱或多久？")
        return dict(data,status="UNKNOWN",question=question)
    gap = any(r["shortfall"] for r in dims.values())
    if missing:
        return dict(data,status="INSUFFICIENT" if gap else "UNKNOWN",
                    question="这段时间可用的总预算是多少元？" if missing=="cash" else "这段时间总共能用多久？")
    tasks = {r["name"] for r in facts if r["role"]=="task"}
    if len(tasks)>10:
        return dict(data,status="UNKNOWN",issues=["事项过多"])
    if len(dims)==2 and any({r["dimension"] for r in facts if r["name"]==task and r["role"]=="task"}!=set(dims) for task in tasks):
        return dict(data,status="INSUFFICIENT" if gap else "UNKNOWN",
                    question="每项安排还需多少时间或费用？没有消耗请写明零。",missing="task")
    options = []
    if gap:
        for n in range(len(tasks)-1,0,-1):
            for group in combinations(sorted(tasks),n):
                if not any(set(group)<=set(o) for o in options) and all(
                    d["mandatory"]+sum(f["value"] for f in facts if f["dimension"]==dim
                                        and f["name"] in group and f["role"]=="task")<=d["capacity"]
                    for dim,d in dims.items()):
                    options.append(group)
    return dict(data,status="INSUFFICIENT" if gap else "TOTAL_ONLY",alternatives=options)
