"""PF45 public synthetic research 2027-01-01 NOT_ADMITTED. Run python PF45.py beside PF44.
Two windows, one person, integer minutes and cents. All tasks required, indivisible.
A completed in window 0 before remaining tasks. Opening balance precedes A.
B and C are separate meal prep jobs. Prices ambiguous, durations explicitly supplied.
No borrowing. Future credit conditional only. No storage or production access.
"""
from itertools import product
from collections import Counter
from PF44 import extract

def costs(cap):
    balance,opts=extract(f'可用{cap}元，两份午餐，三份晚餐，每份20元，每份25元')
    return balance[1],[(dict((name,n*p) for name,n,u,p in rows)) for rows in opts]

def solve(cap,actual,free,credit,minutes):
    cash,worlds=costs(cap)
    if any(type(x)!=int or x<0 for x in (*actual,*free,credit,*minutes)):raise ValueError
    results=[]
    for w in worlds:
        states={(cash-actual[0],free[0]-actual[1],free[1],())}
        for name,d in zip(('午餐','晚餐'),minutes,strict=True):
            nxt=set()
            for c,a,b,path in states:
                if a>=d and c>=w[name]:nxt.add((c-w[name],a-d,b,path+(0,)))
                if b>=d:nxt.add((c,a,b-d,path+(1,)))
            states=nxt
        results.append({p for c,a,b,p in states if min(c,a)>=0 and c+credit>=sum(w.values())-sum(
            w[k] for k,t in zip(('午餐','晚餐'),p) if t==0)})
    return results

def oracle(cap,actual,free,credit,minutes):
    # Direct independent prefix inequalities. Enumerate B,C placements.
    x,y=actual; a,b=free; u,v=minutes
    out=[]
    for l,r in [(4000,7500),(5000,6000)]:
        ok=set()
        for i,j in product((0,1),repeat=2):
            if x+l+r>cap*100+credit or x+l*(1-i)+r*(1-j)>cap*100:continue
            if y+u*(1-i)+v*(1-j)<=a and u*i+v*j<=b:ok.add((i,j))
        out.append(ok)
    return out

def verdict(s):
    if set.intersection(*s):return 'common'
    return 'ask' if any(s) else 'blocked'

if __name__=='__main__':
    counts=Counter(); naive=0; accepted=0
    for args in product((50,60,70,80,110,120,125,130),[(1000,15),(1500,30),(2000,45)],
                        product((45,60,90),(30,45,75)),(0,500,5000,7000,9000),[(30,45),(45,30),(45,45)]):
        s=solve(*args)
        assert s==oracle(*args)
        counts[verdict(s)]+=1
        cap,(paid,used),(a,b),credit,(u,v)=args
        if cap*100+credit>=paid+11500 and a+b>=used+u+v :
            accepted+=1; naive+=int(not any(s))
    print(counts,naive,accepted)
    # Frozen forecast and observed cost/time. Replace instead of adding.
    forecast=(1000,15); observed=(1500,30)
    for actual in (forecast,observed):
        for credit in (0,500,1000):
            s=solve(125,actual,(45,45),credit,(30,45))
            print(actual,credit,verdict(s),s)
    assert forecast==(1000,15)
    # Extra confirmed cash and minutes needed for a common feasible schedule.
    # Compare Pareto frontier with exhaustive integer yuan/minute search.
    feasible=[]
    for extra,a,b in product(range(6),range(61),range(31)):
        if set.intersection(*oracle(125+extra,observed,(45+a,45+b),0,(30,45))):
            feasible.append((extra,a,b))
    frontier=[]
    for p in feasible:
        if not any(all(i<=j for i,j in zip(q,p)) for q in frontier):frontier.append(p)
    print(frontier)
    assert frontier==[(5,0,30),(5,15,0)]
    for extra,a,b in frontier:
        assert verdict(solve(125+extra,observed,(45+a,45+b),0,(30,45)))=='common'
    assert verdict(solve(125,observed,(60,45),0,(30,45)))=='ask'
    assert verdict(solve(125,observed,(45,45),1000,(30,45)))=='blocked'

# Single synthetic family. 3240 matches with independent placement enumeration.
# Common 965, ask 167, blocked 2108. Aggregate worst-cost check accepts 1188,
# 172 impossible under both bindings. No population rate or native claim.
# With 125 yuan, 45+45 minutes, A forecast 10/15 actual 15/30,
# adding 15 early minutes alone requires asking which meal costs 25.
# Add 5 confirmed yuan plus 15 early or 30 late minutes for robust feasibility.
# Credit at window 1 is scenario only. No automatic changes to commitments.
