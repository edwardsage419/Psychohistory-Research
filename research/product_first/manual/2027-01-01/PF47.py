"""PF47 synthetic development NOT_ADMITTED 2027-01-01. Run beside PF46 5c200f495.
Same three jobs. A free reliable report reveals which full scenario before today's
actions at the cost of elapsed minutes. Does not accelerate day two credit.
Only two specified worlds. No probability or user utility assumed.
"""
from itertools import combinations,product
from collections import Counter
from PF46 import schedules,policies,oracle

def margin(c,t,pair):
    # Latest information time preserving feasibility in all scenarios.
    times=[]
    for w in pair:
        paths=list(schedules(c,t,w))
        if not paths:return None
        times.append(max(t-sum(d for d,k in zip((30,45,45),path) if k==0) for path in paths))
    return min(times)

def classify(c,t,pair):
    p=policies(c,t,pair)
    m=margin(c,t,pair)
    if m is None:return 'repair'
    if not p:return 'early_info'
    if () in p:return 'defer_ok'
    return 'start'

def replay(history,limit):
    # Authorized, completed report delays only. No storage. Estimate before observation.
    past=[]; errors=Counter()
    for actual in history:
        if type(actual)!=int or actual<0:raise ValueError
        if len(past)>=3:
            for name,pred in [('fixed',15),('median',sorted(past[-3:])[1]),('max',max(past[-3:]))]:
                if pred<=limit<actual:errors[name,'late']+=1
                if actual<=limit<pred:errors[name,'miss']+=1
        past.append(actual)
    return errors

if __name__=='__main__':
    worlds=list(product((0,30,50),(30,45,75,90),(0,45,90)))
    stats=Counter(); deadlines=Counter()
    for c,t in product((30,40,60,70,90),(30,45,75)):
        for pair in combinations(worlds,2):
            k=classify(c,t,pair);stats[k]+=1
            m=margin(c,t,pair)
            if k=='early_info':deadlines[m]+=1
            for elapsed in {0,t,*([] if m is None else [m,m+1])}:
                independent=all(oracle(c,t-elapsed,(w,w),(0,)*4) for w in pair) if elapsed<=t else False
                assert independent==(m is not None and elapsed<=m)
    print(stats,deadlines)
    # Explicit witness with a 30 minute limit and no shared fallback.
    pair=((50,30,45),(50,90,0))
    assert classify(40,75,pair)=='early_info' and margin(40,75,pair)==30
    assert not policies(40,45,pair)
    print([list(schedules(40,45,w)) for w in pair])
    total=Counter()
    for seq in [[45]*12,[15]*6+[45]*6,[45]*6+[15]*6,[15,45]*6]:
        total.update(replay(seq,30))
    print(total)
    # If report can fail, keep a plan viable without it until timeout.
    safe=Counter()
    for c,t in product((30,40,60,70,90),(30,45,75)):
        for pair in combinations(worlds,2):
            for delay in (0,15,30):
                available=bool(policies(c,t-delay,pair))
                assert available==bool(oracle(c,t-delay,pair,(0,)*4))
                safe[delay]+=available
    print(safe)

# Same 9450 PF46 pairs, not independent samples. 7265 need repair, 900 may defer,
# 1262 require work today for robust completion, 23 need advance information
# (18 immediate, 5 within 30 minutes). If no early report, viable at 0/15/30
# minutes in 2162/1519/1275. No unconfirmed money may be used today.
# 4 scripted traces x 9 scored predictions at 30-minute deadline.
# Late approvals / missed opportunities: fixed 23/0, median 7/6, max 1/7.
# Historical delay only informs estimates. Never use as guaranteed availability.
# Assumes accurate scenario identification, no partial work, no storage or native UI.
