"""PF46 2027-01-01 synthetic development only NOT_ADMITTED. Python 3.
Study A preparation before B assessment (distinct days), C independent errand.
Integer yuan/min. One person. Net windows after commitments, one block/day.
Opening cash before completed work. Two possible day 2 observations known
before day 2 decisions. Never spend hypothetical receipts on day 1.
"""
from itertools import product
from collections import Counter
jobs=((40,30),(20,45),(30,45))
def schedules(balance,free,world,extra=(0,0,0,0)):
    income,d2,d3=world
    limits=[free+extra[1],d2+extra[2],d3+extra[3]]
    for a,b,c in product(range(3),repeat=3):
        if a>=b:continue
        dates=a,b,c
        cash=balance+extra[0]
        for day in range(3):
            if day==1:cash+=income
            left=limits[day]
            for i,t in enumerate(dates):
                if day==t:
                    cost,duration=jobs[i]
                    cash-=cost;left-=duration
            if cash<0 or left<0:break
        else:yield dates

def policies(balance,free,worlds,extra=(0,0,0,0)):
    maps=[]
    for w in worlds:
        choices={}
        for dates in schedules(balance,free,w,extra):
            first=tuple(i for i,d in enumerate(dates) if d==0)
            choices.setdefault(first,dates)
        maps.append(choices)
    return {k:tuple(m[k] for m in maps) for k in maps[0].keys() & maps[1].keys()}

def oracle(balance,free,worlds,e):
    # Explicit day zero subsets and residual capacity inequalities
    cash=balance+e[0]; t=free+e[1]
    out={(),(0,),(2,),(0,2)}
    for fund,u,v in worlds:
        u+=e[2];v+=e[3]
        if cash+fund<90:return set()
        valid=set()
        if (u>=75 and v>=45) or (u>=30 and v>=90):valid.add(())
        if cash>=40 and t>=30 and (max(u,v)>=90 or min(u,v)>=45):valid.add((0,))
        if cash>=30 and t>=45 and u>=30 and v>=45:valid.add((2,))
        if cash>=70 and t>=75 and max(u,v)>=45:valid.add((0,2))
        out &= valid
    return out

def frontier(balance,free,worlds):
    ans=[]
    for e in product(range(0,51,10),range(0,46,15),range(0,46,15),range(0,46,15)):
        plan=policies(balance,free,worlds,e)
        assert set(plan)==oracle(balance,free,worlds,e)
        if plan and not any(all(x<=y for x,y in zip(p,e)) for p in ans):
            ans.append(e)
    return ans

if __name__=='__main__':
    worlds=((50,30,45),(50,90,0))
    # Opening 90 and 90 minutes. Forecast 20/15, observed 50/45.
    assert (0,2) in policies(70,75,worlds)
    assert not policies(40,45,worlds)
    print([list(schedules(40,45,w)) for w in worlds])
    print(frontier(40,45,worlds))
    stats=Counter()
    cases=list(product((0,30,50),(30,45,75,90),(0,45,90)))
    from itertools import combinations
    for cash,t in product((30,40,60,70,90),(30,45,75)):
        for pair in combinations(cases,2):
            p=policies(cash,t,pair)
            assert set(p)==oracle(cash,t,pair,(0,)*4)
            s,r=[set(schedules(cash,t,w)) for w in pair]
            stats['fixed' if s&r else 'adaptive' if p else 'foresight_only' if s and r else 'impossible']+=1
    print(stats)
    assert sum(stats.values())==9450
    delayed=((0,30,45),(0,90,0))
    print(frontier(40,45,delayed))
    for e in frontier(40,45,worlds):
        print(e,policies(40,45,worlds,e))
        assert not policies(40,45,delayed,e)
    # Additional cash independent of receipt. Removing receipt is worst case
    # because only the balance changes and there is no upper cash constraint.
    for e in frontier(40,45,delayed):
        for i,j in product((0,50),repeat=2):
            assert policies(40,45,((i,30,45),(j,90,0)),e)

# PF45 83f91ea37 extension. No native, persistent, language or holdout evidence.
# 9450 pairs vs direct inequalities: fixed 1825, adaptive only 337,
# incompatible first moves 23, at least one infeasible 7265.
# Repairs ordered by additional confirmed opening yuan, day 1/2/3 minutes.
# Within tested grid, with day 2 receipt 50: add 45 min day 3 OR
# 15 day 2 OR 30 yuan and 30 min day 1. Without receipt all three
# require 50 additional yuan total. Extra time must actually be available.
# If observation comes after day 2 action, require common day 2 actions too.
