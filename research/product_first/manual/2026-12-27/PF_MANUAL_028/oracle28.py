"""Independent exhaustive arithmetic for the bounded coordination algorithm.
Public author-generated finite grid; not an independent holdout.
"""
from itertools import product,combinations
from copy import deepcopy
import json
from pathlib import Path
from joint28 import solve_group,LIMIT
F='FEASIBLE_UNDER_DECLARED_COMMON_AND_PLAN_CAPS'
D=('cash_minor','minutes')
def independent(nodes,pm,common,group):
    active=[v for v in nodes.values() if set(v['owners'])&set(group)]
    if any(pm[r]['reconciliation_required'] for r in group):return 'UNKNOWN',0
    pools={'COMMON':common['periods'],**{r:pm[r]['scenario']['periods'] for r in group}}
    unknown=any(v[d] is None for v in active for d in D) or any(p[k][d] is None for ps in pools.values() for p in ps for k in ('capacity','mandatory') for d in D)
    count=0;fit=False
    for xs in product(*(range(t['earliest'],t['latest']+1) for t in active)):
        count+=1;where=dict(zip([t['id'] for t in active],xs))
        if any(q not in where or where[q]>where[t['id']] for t in active for q in t['predecessors']):continue
        ok=True
        for r,ps in pools.items():
            for i,p in enumerate(ps):
                for d in D:
                    amount=(p['mandatory'][d] or 0)+sum(t[d] or 0 for t in active if where[t['id']]==i and (r=='COMMON' or r in t['owners']))
                    if p['capacity'][d] is not None and amount>p['capacity'][d]:ok=False
        if ok:fit=True
    # A cycle invalid even when same coarse period would satisfy non-strict predecessor placement.
    left={x['id']:set(x['predecessors']) for x in active};done=set()
    while left:
        ready={k for k,p in left.items() if p<=done}
        if not ready:return 'INFEASIBLE',count
        done|=ready
        for k in ready:del left[k]
    return ('UNKNOWN' if unknown else F) if fit else 'INFEASIBLE',count

def bucket(c,t,mc=0,mt=0):return dict(capacity=dict(cash_minor=c,minutes=t),mandatory=dict(cash_minor=mc,minutes=mt))
def fixtures():
    # 3x3x3x3x3x2 = 486 combinations, including unknown amounts, common and plan ceilings.
    for a,b,c,d,shared,dep in product([0,1,None],[1,2,None],[0,1,2],[1,2,None],[False,True,None],[False,True]):
        nodes={'a':dict(id='a',label='A',cash_minor=1,minutes=1,earliest=0,latest=1,predecessors=[],owners=['A'],refs=[]),
               'b':dict(id='b',label='B',cash_minor=a,minutes=1,earliest=0,latest=1,predecessors=['a'] if shared is True else [],owners=['A','B'] if shared is True else ['B'],refs=[])}
        if shared is True:nodes['a']['owners']=['A','B']
        if dep:nodes['a']['latest']=0
        if shared is None:nodes['b']['earliest']=1
        pm={'A':dict(reconciliation_required=False,scenario=dict(periods=[bucket(b,2),bucket(c,2)])),
            'B':dict(reconciliation_required=False,scenario=dict(periods=[bucket(c,2),bucket(b,2)]))}
        common=dict(periods=[bucket(d,2,0,0),bucket(c,2,1 if dep else 0,0)])
        yield nodes,pm,common

def run():
    cases=0;checks=0;assignments=0;fails=[];states={}
    for n,pm,co in fixtures():
        cases+=1
        for group in [['A'],['B'],['A','B']]:
            expected,num=independent(n,pm,co,group);assignments+=num;actual=solve_group(n,pm,co,group);checks+=1
            states[expected]=states.get(expected,0)+1
            if actual['status']!=expected:fails.append(dict(nodes=n,pm=pm,common=co,group=group,expected=expected,actual=actual))
            # Independently validate exact witness and all per-plan constraints by forcing reported placements.
            if actual['status']==F:
                forced=deepcopy(n)
                for x in actual['witness']:forced[x['task']]['earliest']=forced[x['task']]['latest']=x['period']
                w,_=independent(forced,pm,co,group)
                if w!=F:fails.append(dict(reason='bad_witness',actual=actual,expected=w))
    result=dict(fixtures=cases,group_checks=checks,explicit_assignment_checks=assignments,expected_status_counts=states,failures=fails)
    print(json.dumps(result,ensure_ascii=False));(Path(__file__).parent/'oracle28.json').write_text(json.dumps(result,ensure_ascii=False,indent=2))
    assert not fails
if __name__=='__main__':run()
