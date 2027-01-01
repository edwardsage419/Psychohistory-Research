"""Closed-clause arithmetic. No currency inference, settlement or implicit rounding."""
from collections import Counter
from copy import deepcopy
from hashlib import sha256
import re


def require(valid):
    if not valid:
        raise ValueError("金额、范围或对象未确定")


def funds(opening, events, held):
    """Post-opening events in cents. Payment and refund IDs share one namespace."""
    require(opening.keys() == held.keys() and all(type(v) is int and 0 <= v <= 10**10
                                                  for v in (*opening.values(), *held.values())))
    seen = {}
    for key, account, delta, state, parent in events:
        require(isinstance(key,str) and key and account in opening and type(delta) is int
                and 0 < abs(delta) <= 10**10 and state in ("pending","settled")
                and (delta > 0 or parent is None and state == "settled"))
        row = account,delta,state,parent
        require(seen.setdefault(key,row) == row)
    claims = Counter()
    out = {a:v-held[a] for a,v in opening.items()}
    for a,delta,state,parent in seen.values():
        if parent is not None:
            require(parent in seen and seen[parent][0] == a)
            claims[parent] += delta
            require(claims[parent] <= -seen[parent][1])
        if state == "settled":
            out[a] += delta
    for a,v in opening.items():
        require(sum(-d for b,d,_,_ in seen.values() if b==a and d<0) <= v)
    return out


def cost(n, price, rate, fee):
    require(all(type(v) is int and 0 <= v <= 10**10 for v in (n,price,rate,fee))
            and n and rate <= 10)
    goods, fraction = divmod(n*price*rate,10)
    require(not fraction and goods+fee <= 10**10)
    return goods+fee


def traced(result,text,turn,old):
    digest = sha256(text.encode()).hexdigest()
    evidence = [dict(turn=turn, start=m.start(), end=m.end(), literal=m[0],
                     source=digest, owner="本人陈述") for m in re.finditer("[^，,。？?；;]+",text)]
    return dict(result,turn=turn,write=False,authority="NONE",currency=None,unit="元",
                sources=[*old.get("sources",[]),text],
                evidence=[*old.get("evidence",[]),*evidence])


M = r"([0-9]{1,8}(?:\.[0-9]{1,2})?)元"
NUM = dict(zip("一二两三四五六七八九十",(1,2,2,3,4,5,6,7,8,9,10)))


def cents(amount):
    a,_,b = amount.partition(".")
    return int(a)*100+int(b.ljust(2,"0"))


def parse(text):
    parts = [p.strip() for p in re.split("[，,]",text.rstrip("。?？"))]
    b = dict(scope="另列",pending=0,held=0,n=1,rate=10,fee=0,events=[],account="未指定",
             exact=parts[-1] in ("差多少","还剩多少"))
    if parts[-1] in ("够吗","够不够","差多少","还剩多少"):
        parts.pop()
    first = parts.pop(0)
    if m := re.fullmatch(r"(本月|本周|今天|这周|这个月)(?:有|可用|预算|总额)"+M,first):
        b.update(period=m[1],opening=cents(m[2]))
    else:
        m = re.fullmatch("上月结余"+M,first)
        require(m)
        b.update(period="本月",opening=cents(m[1]),carry="上月净结余")
    seen = set()
    for part in parts:
        if m := re.fullmatch("(其中|另有|另列|含)?"+M+"未到账",part):
            role = "pending"
            b.update(scope={"其中":"包含","含":"包含",None:"待定"}.get(m[1],"另列"),pending=cents(m[2]))
        elif m := re.fullmatch("本月新到账"+M,part):
            require(b["period"]=="本月")
            role = "income"
            if cents(m[1]):
                b["events"].append(["income","未指定",cents(m[1]),"settled",None])
        elif m := re.fullmatch("(?:预留|必留)"+M,part):
            role = "held"
            b[role] = cents(m[1])
        elif m := re.fullmatch("商品打(10|[1-9])折",part):
            role = "rate"
            b[role] = int(m[1])
        elif m := re.fullmatch("另收(?:手续费|运费)"+M,part):
            role = "fee"
            b[role] = cents(m[1])
        elif m := re.fullmatch("退款"+M+"未到账",part):
            role = "pending"
            b.update(pending=cents(m[1]),unlinked=True)
        elif m := re.fullmatch(r"买([1-9][0-9]{0,4}|[一二两三四五六七八九十])([把件本个张份台])([一-龥]{0,16})每\2"+M,part):
            role = "item"
            b.update(n=int(m[1]) if m[1].isdigit() else NUM[m[1]],measure=m[2],
                     name=m[3] or "商品",price=cents(m[4]))
        elif m := re.fullmatch("买([一-龥]{1,16}?)(?:共|合计)?"+M,part):
            role = "item"
            b.update(name=m[1],price=cents(m[2]))
        else:
            raise ValueError("未识别完整条件")
        require(role not in seen)
        seen.add(role)
    require("name" in b and not re.search(
        "每|双|多|若|打|套装|百|千|万|半|单价|[一二三四五六七八九十两]|或|不|各|和|约|共|未|折|加|减|含|另|他|她|朋友|至少|最多|预付|只付|首付|大概|可能|合计|美元",b["name"]))
    return b


def budget(text,old,answer):
    b = deepcopy(old.get("budget"))
    if not b:
        b = parse(text)
    elif answer:
        require(b["scope"]=="待定" and text in ("包含","另列","不包含"))
        b["scope"] = "包含" if text=="包含" else "另列"
    else:
        m = re.fullmatch(r"(.+?)(?:改为|改成|现在要)"+M+"[。]?",text)
        require(m)
        labels = {"预留":"held","手续费":"fee"}
        labels["每"+b["measure"] if "measure" in b else b["name"]] = "price"
        require(m[1] in labels)
        b[labels[m[1]]] = cents(m[2])
    charge = cost(b["n"],b["price"],b["rate"],b["fee"])
    cap = funds({"未指定":b["opening"]},b["events"],{"未指定":0})["未指定"]
    required = charge+b["held"]
    scopes = ["包含","另列"] if b["scope"]=="待定" else [b["scope"]]
    rows = {s:cap-required-(b["pending"] if s=="包含" else 0) for s in scopes}
    require("包含" not in rows or b["pending"]<=b["opening"])
    lo,hi = min(rows.values()),max(rows.values())
    result = dict(budget=b,period=b["period"],pending_counted=False,conditions=rows,
                  status="INSUFFICIENT" if hi<0 else "TOTAL_ONLY")
    if lo==hi:
        result["dimensions"] = dict(cash=dict(capacity=lo+required,mandatory=b["held"],task=charge,
            required=required,remaining=lo,shortfall=-lo,pending=b["pending"]))
    elif lo<0<=hi or b["exact"]:
        result.update(status="UNKNOWN",question="总额包含未到账款吗？请回答“包含”或“另列”。")
    return result
