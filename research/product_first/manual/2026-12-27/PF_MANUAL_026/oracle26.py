"""Independent exhaustive small-domain references for box feasibility, switch values and finite regret."""
from itertools import product
from pathlib import Path
from copy import deepcopy
import json
from risk26 import risk,switching,regret,RISK_ACTION,SWITCH_ACTION,BOX,F,I,U
from case26 import bind,entry,ROBF,ROBI,COND,base,pref
from case25 import per,task
from goal25 import SCOPE
CASH=['periods','p2','capacity','cash_minor'];COST=['tasks','b','cash_minor'];TIME=['periods','p1','capacity','minutes']
def miniature(pattern):
    aa,az,ba,bz,pred=pattern
    return dict(scope=SCOPE,as_of='2027-01-01',timezone_offset_minutes=480,currency='CNY',
        periods=[per('p1','2027-01-01','2027-01-08',5,4,1,1,'CURRENT_REPORTED'),per('p2','2027-01-08','2027-01-15',5,4,1,1,'FUTURE_ASSUMPTION')],
        goals=[dict(id='g',label='目标',metric='完成数',unit='项',target=2,deadline='p2')],
        tasks=[task('a','事项甲',2,2,aa,az),task('b','事项乙',2,2,ba,bz, ['a'] if pred else [])],
        paths=[dict(id='x',goal='g',tasks=['a','b'],expected_value=2),dict(id='y',goal='g',tasks=['a'],expected_value=1)])
def reference(s,path,cap,cost,time):
    tasks=[t for t in s['tasks'] if t['id'] in next(x['tasks'] for x in s['paths'] if x['id']==path)]
    allowed=[];n=0
    for vec in product(range(2),repeat=len(tasks)):
        n+=1;a={t['id']:vec[i] for i,t in enumerate(tasks)};good=True
        for t in tasks:
            k=a[t['id']]
            if not (int(t['earliest'][-1])-1<=k<=int(t['latest'][-1])-1):good=False
            if any(p not in a or a[p]>k for p in t['predecessors']):good=False
        for k in (0,1):
            cash=sum((cost if t['id']=='b' else t['cash_minor']) for t in tasks if a[t['id']]==k)+1
            minutes=sum(t['minutes'] for t in tasks if a[t['id']]==k)+1
            if cash>(5 if k==0 else cap) or minutes>(time if k==0 else 4):good=False
        if good:allowed.append(a)
    return allowed,n
def main():
    ranges=[(1,3),(2,4),(4,5),(5,7)]
    costs=[(0,2),(1,3),(2,4),(4,5)]
    times=[(1,3),(3,5),(4,6)]
    patterns=[('p1','p1','p2','p2',True),('p1','p2','p1','p2',True),('p1','p2','p1','p1',False),('p2','p2','p1','p2',True)]
    box_n=0;box_pass=0;points=0;assignment_checks=0;row_checks=0;bad=[]
    for cr,br,tr,pa in product(ranges,costs,times,patterns):
        s=miniature(pa);p=bind(s,(CASH,[entry('cap',*cr)]),(COST,[entry('cost',*br,'USER_ESTIMATE')]),(TIME,[entry('time',*tr,'USER_ASSUMPTION',unit='minutes')]))
        a=risk(s,p,RISK_ACTION,BOX);ok=True
        for row in a['rows']:
            path=row['paths'][0];feasible=[];common=row['common_witness'];w={x['task']:int(x['period'][-1])-1 for x in common} if common is not None else None
            for c,b,t in product(range(cr[0],cr[1]+1),range(br[0],br[1]+1),range(tr[0],tr[1]+1)):
                fs,n=reference(s,path,c,b,t);points+=1;assignment_checks+=n;feasible.append(bool(fs))
                if w is not None and w not in fs:ok=False
            want=ROBF if all(feasible) else ROBI if not any(feasible) else COND
            ok=ok and want==row['status'];row_checks+=1
        box_n+=1;box_pass+=ok
        if not ok:bad.append(dict(kind='box',pattern=pa,cap=cr,cost=br,time=tr))
    switch_n=0;switch_pass=0;switch_values=0
    for pa,field,rr,path in product(patterns,(CASH,COST,TIME),[(0,3),(1,5),(3,7),(0,7)],('x','y')):
        s=miniature(pa);unit='minutes' if field==TIME else 'minor:CNY';p=bind(s,(field,[entry('only',*rr,unit=unit)]))
        a=switching(s,p,field,[path],SWITCH_ACTION);vals=[]
        for v in range(rr[0],rr[1]+1):
            args=(v,2,4) if field==CASH else (5,v,4) if field==COST else (5,2,v)
            good,n=reference(s,path,*args);assignment_checks+=n;switch_values+=1
            if good:vals.append(v)
        if not vals or len(vals)==rr[1]-rr[0]+1:want='NO_SWITCH_IN_DECLARED_RANGE';th=None
        elif field==COST:want='MAX_FEASIBLE_REQUIREMENT';th=max(vals)
        else:want='MIN_FEASIBLE_CAPACITY';th=min(vals)
        ok=a['status']==want and a['threshold']==th;switch_n+=1;switch_pass+=ok
        if not ok:bad.append(dict(kind='switch',pattern=pa,field=field,range=rr,path=path,want=want,actual=a))
    # Separate finite comparison reference over all explicitly supplied metric value combinations.
    regret_cases=0;regret_pass=0;s=base(False)
    for vals in product((0,2,5),repeat=4):
        x,y,z,w=vals
        rs=[dict(id='A',rows=[dict(paths=['guided'],status=F,forecast=[dict(stated_expected=x)]),dict(paths=['self'],status=F,forecast=[dict(stated_expected=y)])]),
            dict(id='B',rows=[dict(paths=['guided'],status=F,forecast=[dict(stated_expected=z)]),dict(paths=['self'],status=F,forecast=[dict(stated_expected=w)])])]
        a=regret(s,rs,pref())
        # Compute regret directly from pair differences, no reuse of implementation's scenario table.
        direct={'guided':max(0,y-x,w-z),'self':max(0,x-y,z-w)}
        win={k for k,v in direct.items() if v==min(direct.values())}
        ok={r['paths'][0]:r['max_regret'] for r in a['rows']}==direct and {p[0] for p in a['conditional_candidates']}==win
        regret_cases+=1;regret_pass+=ok
        if not ok:bad.append(dict(kind='regret',values=vals,actual=a))
    r=dict(box_scenarios=box_n,box_pass=box_pass,box_plan_rows=row_checks,integer_points=points,assignment_checks=assignment_checks,
        switch_scenarios=switch_n,switch_pass=switch_pass,switch_integer_values=switch_values,regret_scenarios=regret_cases,regret_pass=regret_pass,failures=bad)
    Path(__file__).with_name('oracle26.json').write_text(json.dumps(r,ensure_ascii=False,indent=2));print(r);assert not bad
if __name__=='__main__':main()
