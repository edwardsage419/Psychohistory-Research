"""Independent arithmetic and timeline checks for frozen synthetic public cases."""
from collections import Counter
from fractions import Fraction
from itertools import product
import json
from pathlib import Path
from psychohistory.local_budget import cost, funds
from psychohistory.local_history import ENGINE, residual
from psychohistory.local_intake import intake
from psychohistory.local_schedule import Plan, solve

BASE = "周六9:00到12:00主卡500人民币，周日9:00到12:00主卡500人民币，摄影200人民币1小时限周六，装裱240人民币1小时限周六依赖摄影"
BOOK = "上月结余480元，本月新到账90元，预留70元，买3本画册每本180元，商品打9折，另收手续费8元"
CARD = "A卡500元，B卡200元，A卡已付240元，该笔退款60元未到账，周六印刷用A卡120元，周日装订用A卡150元，各1小时，印刷在先"
GOALS = "A卡100元，B卡110元，可用4小时，前置P用A卡40元1小时，可选X用A卡60元1小时依赖P，可选Y用B卡70元1小时依赖P，可选Z用B卡40元2小时"
SCOPE = "本月有500元，200元未到账，买画板301元"
RAW = json.loads(Path("reports/cg13/pf34_reference.json").read_text())
BUDGETS = [(t,n) for group in RAW["budget"].values() for t,n,*_ in group["rows"]]


def verify(slots, jobs, windows, actual=None):
    actual = actual or {}
    lookup = {r["name"]:r for r in slots}
    assert len(lookup)==len(slots)==len(jobs)
    index = {w["day"]:i for i,w in enumerate(windows)}
    left = {(w["day"],a):v-w.get("held",{}).get(a,0) for w in windows for a,v in w["funds"].items()}
    occupied = {(w["day"],m) for w in windows for a,b in w.get("busy",[]) for m in range(a,b)}
    for j in jobs:
        n = j["name"]
        r = lookup[n]
        d,a,b = r["day"],r["start"],r["end"]
        w = windows[index[d]]
        assert d in j["days"] and w["start"]<=a<b<=w["end"] and b-a==j["minutes"]
        for m in range(a,b):
            assert (d,m) not in occupied
            occupied.add((d,m))
        for p in j.get("after",[]):
            before = lookup[p]
            assert (index[before["day"]],before["end"]) <= (index[d],a)
        left[d,j["account"]] -= actual.get(n,j["cash"])
    assert min(left.values())>=0
    return left


def inputs():
    for text,n in BUDGETS:
        t = intake(text)
        assert t["dimensions"]["cash"]["remaining"]==n
        assert t["currency"] is None and t["status"]==("INSUFFICIENT" if n<0 else "TOTAL_ONLY")
    for n,p,c in product(range(1,7),(1,99,300),(299,300,500)):
        t = intake(f"今天有{c}元，买{n}本书每本{p}元")
        assert t["dimensions"]["cash"]["remaining"]==(c-sum([p]*n))*100
    for price in (250,300,301,500,501):
        t = intake(SCOPE.replace("301",str(price)))
        assert bool(t.get("question"))==(300<price<=500)
        assert sorted(t["conditions"].values())==[(300-price)*100,(500-price)*100]
    for phrase in ("买两把椅子每件300元","买两把椅子300元","买书架约100元","买书架100元另付运费20元"):
        assert intake("今天有500元，"+phrase)["status"]=="UNKNOWN"
    return dict(exact=20,products=54,ambiguous=5,rejected=4,false_sufficient=0)


def remainder():
    count = Counter()
    for paid,cap,held,busy,duration,price in product((200,260,310),(200,300,500),(0,100),
            ([],[[600,660]],[[540,600]]),(60,120,180),(200,240,300)):
        original = dict(intake(BASE),engine=ENGINE,as_of="demo")
        original["plan"]["windows"][1].update(funds={"主卡":cap*100},held={"主卡":held*100},busy=busy)
        p = Plan(**original["plan"])
        p.jobs[1].days,p.jobs[1].cash,p.jobs[1].minutes = ["周日"],price*100,duration
        view = dict(saved=original,actual={"摄影":dict(cash=paid*100)},held=False,payments={"摄影":3})
        r = residual(view,dict(plan=p.model_dump(),as_of="demo"))
        ok = price+held<=cap and any(all(t+duration<=a or t>=b for a,b in busy) for t in range(540,721-duration))
        assert r["status"]==("SCHEDULED" if ok else "INFEASIBLE")
        if ok:
            assert r["schedule"][0]==original["schedule"][0]
            left = verify(r["schedule"],**{k:r["plan"][k] for k in ("jobs","windows")},actual={"摄影":paid*100})
            assert [b["remaining"] for b in r["residual"]["left"]]==list(left.values())
        count[r["status"]]+=1
    return count


def carry():
    count = Counter()
    for paid,income,refund,held,n,p,rate,fee in product((20000,26000,31000),(0,10000),(False,True),
            (0,8000),(1,2,3),(9000,15000,27000),(8,9,10),(0,500)):
        events = [("p","A",-paid,"settled",None),("r","A",20000,"settled" if refund else "pending","p")]
        if income:
            events.append(("i","A",income,"settled",None))
        got = funds({"A":50000},events*2,{"A":held})["A"]-cost(n,p,rate,fee)
        assert got==50000+income+20000*refund-paid-held-sum(Fraction(p*rate,10) for _ in range(n))-fee
        count["short" if got<0 else "enough"]+=1
    return count


def allocation():
    count = Counter()
    for paid,refund,b,a,block,length in product((20000,26000,31000),(False,True),(10000,15000,30000),
                                                "AB",(False,True),(60,120)):
        events = [("p","A",-paid,"settled",None),("r","A",6000,"settled" if refund else "pending","p")]
        net = funds(dict(A=50000,B=b),events*2,dict(A=5000,B=0))
        assert net==dict(A=45000-paid+6000*refund,B=b)
        jobs = [dict(name="印刷",days=["Sun"],account="A",cash=12000,minutes=60),
                dict(name="装订",days=["Sun"],account=a,cash=15000,minutes=length,after=["印刷"])]
        w = dict(day="Sun",start=540,end=720,funds=net,busy=[[600,660]] if block else [])
        result = solve(Plan(currency="CNY",windows=[w],jobs=jobs))
        cash = 45000+6000*refund>=paid+12000+15000*(a=="A") and b>=15000*(a=="B")
        time = any(not block or i+60<=600 and j>=660 for i in range(540,661) for j in range(i+60,721-length))
        assert result["status"]==("SCHEDULED" if cash and time else "INFEASIBLE")
        if time and cash:
            verify(result["schedule"],jobs,[w])
        count[result["status"]]+=1
        if sum(net.values())>=27000 and time and not cash:
            count["pool_false_accept"]+=1
    return count


def check_card(row,x,y,d,e,ordered,refund,b=200,c=150):
    left = dict(A=260+60*refund,B=b)
    left[x]-=120
    left[y]-=c
    assert row["left"]=={k:v*100 for k,v in left.items()}
    expected = "SHORT" if min(left.values())<0 else "INFEASIBLE" if ordered and d=="日" and e=="六" else "SCHEDULED"
    assert row["status"]==expected
    if expected=="SCHEDULED":
        jobs = [dict(name="印刷",days=["周"+d],account=x,cash=12000,minutes=60),
                dict(name="装订",days=["周"+e],account=y,cash=c*100,minutes=60,after=["印刷"] if ordered else [])]
        windows = [dict(day="周"+day,start=540,end=660,funds={
            a:sum(j["cash"] for j in jobs if j["account"]==a and j["days"]==["周"+day]) for a in "AB"}) for day in "六日"]
        verify(row["schedule"],jobs,windows)
    else:
        assert not row["schedule"]


def cross_day():
    count = Counter()
    for r,x,y,d,e,k in product(("未到账","已到账"),"AB","AB","六日","六日",("印刷在先","顺序不限")):
        text = f"A卡500元，B卡200元，A卡已付240元，该笔退款60元{r}，周{d}印刷用{x}卡120元，周{e}装订用{y}卡150元，各1小时，{k}"
        row, = intake(text)["scenarios"]
        check_card(row,x,y,d,e,k=="印刷在先",r=="已到账")
        count[row["status"]]+=1
    return count


def changes():
    styles = ["装订改用B卡","装订就用B卡","装订刷B卡","装订换成B卡","用B卡付装订","它改用B卡","改用B卡",
              "装订改到周六","装订放到周六","装订挪到周六","周六再做装订","改到周六","装订现在要140元","装订改为140元","装订改成140元"]
    from tempfile import TemporaryDirectory
    from psychohistory.local_desk import Desk
    with TemporaryDirectory() as tmp:
        desk = Desk(Path(tmp))
        for i,text in enumerate(styles):
            state = desk.run(dict(op="open"))
            for op,t in (("ask",CARD),("turn","只改装订"),("turn",text)):
                req = dict(op=op,text=t,session=state["session"],revision=state["revision"])
                state = desk.run(req)
            p = state["trial"]["portfolio"]
            assert p["jobs"]["装订"]==(["周日","B",15000] if i<7 else ["周六","A",15000] if i<12 else ["周日","A",14000])
            assert p["jobs"]["印刷"]==["周六","A",12000] and p["events"]==intake(CARD)["portfolio"]["events"]
            try:
                desk.run(req)
            except ValueError:
                continue
            raise AssertionError("stale")
    for t in ["改用B卡","它改到周六","不要用B卡付装订","装订刷B卡或A卡","如果便宜装订刷B卡","装订改成140美元","装订刷B卡再改到周六"]:
        assert intake(t,1,intake(CARD))["status"]=="UNKNOWN"
    counts = Counter()
    for b,c in product((100,150,200),(100,140,150,200,201)):
        for goal in ("有任一可行吗","哪些可行"):
            text = CARD.replace("B卡200",f"B卡{b}").replace("未到账","到账未定").replace("用A卡150",f"用A卡或B卡{c}")
            t = intake(text+"，"+goal)
            assert bool(t.get("question"))==((max(140,b) if goal=="有任一可行吗" else 140)<c<=200)
            counts[goal]+=int(bool(t.get("question")))
            assert len(t["scenarios"])==4
            for row in t["scenarios"]:
                check_card(row,"A",row["account"],"六","日",True,row["state"]=="settled",b,c)
    return dict(styles=15,stale=15,rejected=7,balances=60,questions=counts)


def timelines(a,b,h,blocked):
    possible = set()
    for seq in product("_PXYZ",repeat=h):
        if blocked and seq[1]!="_":
            continue
        p,x,y,z = (seq.count(k) for k in "PXYZ")
        if max(p,x,y)>1 or z not in (0,2) or z and "ZZ" not in "".join(seq):
            continue
        if p!=bool(x or y) or any(k in seq and seq.index(k)<seq.index("P") for k in "XY"):
            continue
        if 40*p+60*x<=a and 70*y+20*z<=b:
            possible.add(frozenset(seq)&set("XYZ"))
    return {g for g in possible if not any(g<h for h in possible)}


def alternatives():
    count = Counter()
    for a,b,h,block in product((30,40,99,100),(39,40,70,110),(3,4,5),(False,True)):
        text = f"A卡{a}元，B卡{b}元，可用{h}小时，"+GOALS.split("，",3)[-1]+("，第2小时已占" if block else "")
        t = intake(text)
        out = {frozenset(r["goals"]):r for r in t["choices"]}
        assert len(out)==len(t["choices"]) and set(out)==timelines(a,b,h,block)
        count[str(len(out) if any(out) else 0)]+=1
        for g,r in out.items():
            names = g|({"P"} if g&set("XY") else set())
            jobs = [dict(name=n,account=k,cash=c*100,days=["相对时间"],minutes=60*m,after=["P"] if n in "XY" else [])
                    for n,k,c,m in [("P","A",40,1),("X","A",60,1),("Y","B",70,1),("Z","B",40,2)] if n in names]
            w = dict(day="相对时间",start=0,end=60*h,busy=[[60,120]] if block else [],funds=dict(A=a*100,B=b*100))
            left = verify(r["schedule"],jobs,[w])
            assert r["left"]=={k:v for (_,k),v in left.items()}
            assert r["minutes"]==60*(h-block)-sum(j["minutes"] for j in jobs)
            count["slots"]+=len(jobs)
            count["nonempty"]+=bool(jobs)
    return count


if __name__=="__main__":
    assert __debug__
    print(json.dumps({fn.__name__:fn() for fn in (
        inputs,remainder,carry,allocation,cross_day,changes,alternatives)},ensure_ascii=False,indent=2))
