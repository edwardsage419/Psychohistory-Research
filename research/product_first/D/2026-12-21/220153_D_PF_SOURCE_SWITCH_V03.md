# D_PF_SOURCE_SWITCH_V03 / D_PF_COVERAGE_GAP_V01
2026-12-21 UTC. PARTIAL / NOT_ADMITTED. Main 5c72340f11930af54949be4b593030b5d42c6e51; frozen CG11 9b2695b698ad9a7ce69807cc0fb28f29a41bf28c; prior D HEAD 1e1a77705e55aa19ff89158dbdcdcad13ba3d3af.
Original synthetic development inputs, authorized research archive. Public factual source https://www.bls.gov/tus/notices/2026/october2025shutdown.htm confirms missing diary dates Sep 30 to Nov 11 2025, weighting method unchanged. No new microdata or source text redistributed. Prior gap not counted as new. Additional source https://www.bls.gov/news.release/archives/flex2_09242026.htm and https://www.bls.gov/news.release/pdf/leave.pdf : monthly module weights imply 11-month 2025 average vs 12-month 2024 average. Distinct coverage and aggregation basis required.
Expected values fixed before execution. Python actual output 9/9: UNKNOWN,120,90,UNKNOWN,90,CONFLICT,90,90,90; 43 days; coverage 300..660, 27 enumerated completions. Coverage cap 120 is an explicit synthetic assumption, not inferred from ATUS. PF-R missing cash not zero; PF-P bounded time; PF-F historical replay and observed vs estimated. Interface knowledge_time, source_version, action, value, coverage, lower, upper, aggregation_basis. Same-time ordering, multiple sources and authorization not verified; SET currently reactivates source, needs explicit policy. No global dedup against D3 816. No native/holdout/device/life tests. Zero new cost, quota unknown. Next: identity group leakage; backup explicit withdrawal authorization and same-time ordering.
```python
from datetime import date
from itertools import product
base=[(1,1,'SET',120),(2,2,'SET',90),(3,2,'WITHDRAW',None),(4,2,'RESTORE',None)]
cases=[(base,0,('UNKNOWN',None)),(base,1,('OK',120)),(base,2,('OK',90)),(base,3,('UNKNOWN',None)),(base,4,('OK',90)),(base+[(5,2,'SET',80)],5,('CONFLICT',None)),(base+[(5,1,'SET',70)],5,('OK',90)),(base+[(5,2,'SET',90)],5,('OK',90)),(base+[(5,2,'SET',80)],2,('OK',90))]
def replay(events,t):
    values={}; active=False
    for time,v,action,x in sorted(events):
        if time>t: break
        if action=='SET':
            values.setdefault(v,set()).add(x)
            active=True
        elif action=='WITHDRAW': active=False
        elif action=='RESTORE': active=True
    if not active or not values: return ('UNKNOWN',None)
    s=values[max(values)]
    if len(s)>1: return ('CONFLICT',None)
    x=next(iter(s)); return ('OK',x) if x is not None else ('UNKNOWN',None)
for i,(events,t,expected) in enumerate(cases):
    got=replay(events,t); print(i+1,got); assert got==expected
assert (date(2025,11,11)-date(2025,9,30)).days+1==43
observed=[120,0,60,120]; missing=3; cap=120
lo=sum(observed); hi=lo+missing*cap
ref=[lo+sum(x) for x in product(range(0,cap+1,60),repeat=missing)]
assert (min(ref),max(ref))==(300,660)==(lo,hi)
print('coverage',lo,hi,'reference completions',len(ref))
```
