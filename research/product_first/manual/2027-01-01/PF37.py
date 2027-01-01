"""PF37 2027-01-01 original synthetic development only NOT_ADMITTED.
PYTHONPATH=check python PF37.py with PF36.py 769568e6, check/pf35.py
38a5ae86 and CG12 src 8e7fd992. One remaining day, CNY cents.
Inputs are trusted structured events after opening, not bank imports.
Payment IDs stable across plans. Holds exclude consumed and released funds.
Refund eligibility/ownership assumed verified except explicit checks below.
"""
from PF36 import remaining
from pf35 import budget
from psychohistory.local_schedule import Plan, solve
from itertools import product
from collections import Counter
import re

def funds(opening,events,held):
    # Each event: id, account, signed delta, state, original payment or None.
    if set(held)!=set(opening) or any(type(v)!=int or v<0 for v in [*opening.values(),*held.values()]):return
    seen={}
    for key,a,d,s,parent in events:
        row=a,d,s,parent
        if not key or a not in opening or type(d)!=int or not d or s not in ('pending','settled'):return
        if key in seen and seen[key]!=row:return
        if d<0 and (parent is not None or s!='settled'):return
        seen[key]=row
    refund=Counter()
    for a,d,s,parent in seen.values():
        if parent is not None:
            if parent not in seen or seen[parent][0]!=a or seen[parent][1]>=0:return
            refund[parent]+=d
            if refund[parent]>-seen[parent][1]:return
    out={}
    for a,v in opening.items():
        paid=sum(-d for b,d,s,p in seen.values() if b==a and d<0)
        if paid>v:return # outside this bounded model
        out[a]=remaining(v-paid,[(k,d,s) for k,(b,d,s,p) in seen.items() if b==a and d>0],held[a],1,0,10,0)
    return out

def trial(net,account,busy,minutes):
    if net is None or account not in net:return 'UNKNOWN'
    if min(net.values())<0:return 'INFEASIBLE'
    # Finished Saturday prerequisite is fixed. Two Sunday jobs in distinct plans.
    jobs=[dict(name=n,account=a,cash=c,minutes=m,days=['Sun'],after=p)
          for n,a,c,m,p in [('印刷','A',12000,60,[]),('装订',account,15000,minutes,['印刷'])]]
    plan=Plan(currency='CNY',windows=[dict(day='Sun',start=540,end=720,funds=net,busy=busy)],jobs=jobs)
    return solve(plan)['status']

def revise(text,focus,version,current):
    if version!=current:return None
    m=re.fullmatch(r'(?:(印刷|装订|它)改到(周日)|改到(周日)|(周日)做(印刷|装订))',text)
    if not m:return None
    name=m[1] or m[5]
    if name in (None,'它'):
        if len(focus)!=1 or focus[0] not in ('印刷','装订'):return None
        name=focus[0]
    return name,'Sun'

if __name__=='__main__':
    counts=Counter()
    for paid,status,b,account,block,length in product((20000,26000,31000),('pending','settled'),(10000,15000,30000),'AB',(False,True),(60,120)):
        rows=[('paid','A',-paid,'settled',None),('refund','A',6000,status,'paid')]
        net=funds(dict(A=50000,B=b),rows*2,dict(A=5000,B=0))
        assert net==dict(A=45000-paid+6000*(status=='settled'),B=b)
        busy=[[600,660]] if block else []
        got=trial(net,account,busy,length)
        # Separate direct cash inequalities and minute enumeration.
        cash=45000+6000*(status=='settled')>=paid+12000+15000*(account=='A') and b>=15000*(account=='B')
        time=any(not block or (i+60<=600 and j>=660) for i in range(540,661) for j in range(i+60,721-length))
        assert got==('SCHEDULED' if cash and time else 'INFEASIBLE')
        counts[got]+=1
        if sum(net.values())>=27000 and time and not cash:counts['pool_false_accept']+=1
    print(counts)
    for bad in [('paid','A',-1,'settled',None),('r','B',1,'settled','paid'),('r','A',1,'settled','missing'),('r','A',26000,'settled','paid'),('refund','A',6000,'pending','paid')]:
        assert funds(dict(A=50000,B=b),rows+[bad],dict(A=0,B=0)) is None
    for t in ('装订改到周日','周日做装订','它改到周日','改到周日'):
        assert revise(t,['装订'],2,2)==('装订','Sun')
        assert revise(t,['装订'],1,2) is None
    for t in ('它改到周日','改到周日'):
        assert revise(t,['装订','印刷'],2,2) is None
    # PF35 known failures replay. Independent of the account input.
    import json,sys
    with open(sys.argv[1],encoding='utf8') as f: cases=json.load(f)
    checks=[budget(t)['balances']==[v] for group in cases['budget'].values() for t,v,*_ in group['rows']]
    assert len(checks)==20 and all(checks)
    print('conflicts 5, revisions 10, PF34 replay 20')
    # Consume PF35 net with zero starting amount as a bounded cost adapter.
    # Only the explicitly named task may move; no authorization to write.
    for state,expected in [('pending','INFEASIBLE'),('settled','SCHEDULED')]:
        balance=funds(dict(A=50000,B=30000),[('p','A',-24000,'settled',None),('r','A',6000,state,'p')],dict(A=0,B=0))
        assert revise('它改到周日',['装订'],4,4)==('装订','Sun')
        assert budget('今天有0元，买两本书每本75元，够吗？')['balances']==[-15000]
        assert trial(balance,'A',[],60)==expected
    print('refund threshold pair passed')
# 144 verdicts: 45 scheduled, 99 infeasible. Pooling false accepts 57.
# No general text-to-account binding: fixed costs checked against a fixture.
# Changes require fresh evidence; production authentication and save NOT_RUN.
