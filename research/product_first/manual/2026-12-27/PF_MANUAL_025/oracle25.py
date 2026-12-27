"""Separate exhaustive assignment oracle for resource periods and dependency ordering."""
from itertools import product
from copy import deepcopy
from pathlib import Path
import json
from goal25 import SCOPE,solve
from case25 import per,task,F,I,U
def fixture(caps,times,costs,durs,edges,windows):
    names=['a','b','c'];periods=['p1','p2','p3'];dates=['2027-01-01','2027-01-08','2027-01-15','2027-01-22']
    s=dict(scope=SCOPE,as_of='2027-01-01',timezone_offset_minutes=480,currency='CNY',
       periods=[per(periods[i],dates[i],dates[i+1],caps[i],times[i],1,1,'CURRENT_REPORTED' if i==0 else 'FUTURE_ASSUMPTION') for i in range(3)],
       goals=[dict(id='g',label='综合目标',metric='完成量',unit='项',target=3,deadline='p3')],
       tasks=[task(k,'事项'+k,costs[i],durs[i],periods[windows[i][0]],periods[windows[i][1]],[names[j] for j,z in edges if z==i]) for i,k in enumerate(names)],
       paths=[dict(id='all',goal='g',tasks=names,expected_value=None)])
    return s
def ref(s):
    periods=s['periods'];tasks=s['tasks'];pmap={x['id']:i for i,x in enumerate(periods)};tmap={x['id']:i for i,x in enumerate(tasks)}
    unknown=False;good=[];trials=0
    for b in periods:
        for d in ('cash_minor','minutes'):
            if b['capacity'][d] is None or b['mandatory'][d] is None:unknown=True
    for t in tasks:
        if t['cash_minor'] is None or t['minutes'] is None:unknown=True
    for vec in product(range(3),repeat=3):
        trials+=1;ok=True
        for i,t in enumerate(tasks):
            if not pmap[t['earliest']]<=vec[i]<=pmap[t['latest']]:ok=False
            if any(vec[tmap[k]]>vec[i] for k in t['predecessors']):ok=False
        for i,b in enumerate(periods):
            for d in ('cash_minor','minutes'):
                # Explicit relaxation: nonnegative unknown required contributions have lower bound zero.
                load=sum((t[d] if t[d] is not None else 0) for j,t in enumerate(tasks) if vec[j]==i)+(b['mandatory'][d] if b['mandatory'][d] is not None else 0)
                if b['capacity'][d] is not None and load>b['capacity'][d]:ok=False
        if ok:good.append(vec)
    return ('UNKNOWN' if unknown else F) if good else I,good,trials
def main():
    cash_profiles=[(3,3,3),(2,5,4),(6,2,2),(1,6,6)]
    time_profiles=[(3,3,3),(2,4,5),(6,2,2),(1,4,4)]
    costs=[(1,1,1),(2,1,3),(0,3,2)]
    durs=[(1,2,1),(2,2,3),(0,3,0)]
    edges=[[],[(0,1)],[(0,1),(1,2)]]
    windows=[[(0,2)]*3,[(0,0),(0,1),(1,2)]]
    total=0;trial_count=0;pass_=0;unknown_cases=0;fail=[]
    for cp,tp,c,t,e,w in product(cash_profiles,time_profiles,costs,durs,edges,windows):
        s=fixture(cp,tp,c,t,e,w);variants=[s]
        # Separate deterministic subset of incomplete evidence cases; no test data used for training.
        if cp==cash_profiles[0] and tp==time_profiles[0]:
            q=deepcopy(s);q['periods'][1]['capacity']['cash_minor']=None;variants.append(q)
            q=deepcopy(s);q['tasks'][1]['minutes']=None;q['periods'][0]['mandatory']['cash_minor']=None;variants.append(q)
        for v in variants:
            want,valid,n=ref(v);a=solve(v,['all']);ok=a['status']==want
            if a['status']==F:
                d={x['task']:int(x['period'][1])-1 for x in a['witness']};vec=tuple(d[k] for k in ('a','b','c'));ok=ok and vec in valid
            elif a['status']==U:ok=ok and a['witness'] is None
            total+=1;trial_count+=n;pass_+=ok;unknown_cases+=want==U
            if not ok:fail.append(dict(scenario=v,want=want,actual=a))
    r=dict(scenarios=total,passed=pass_,explicit_assignment_checks=trial_count,expected_unknown=unknown_cases,failures=fail)
    Path(__file__).with_name('oracle25.json').write_text(json.dumps(r,ensure_ascii=False,indent=2));print(r);assert not fail
if __name__=='__main__':main()
