"""Independent exact enumeration: public synthetic author-developed, no native defect claim."""
from dated_accounts import solve
from fixtures import *
from datetime import datetime,timedelta,timezone
from itertools import product
from pathlib import Path
import json,time
def ref(p,scenario,provided=None):
    # Independent minute/time arithmetic; no compile_problem or cash_prefix.
    start=datetime.fromisoformat(p['as_of']);end=datetime.fromisoformat(p['through']);step=timedelta(minutes=p['step'])
    n=int((end-start)/step)
    def idx(s):return int((datetime.fromisoformat(s)-start)/step)
    if scenario and any(x['at'] is None for x in p['receipts']):return None
    if scenario and any(x['arrival'] is None for x in p['transfers']):return None
    free=[i for i in range(n) if any(idx(a)<=i<idx(b) for a,b in p['available']) and not any(idx(a)<=i<idx(b) for a,b in p['occupied'])]
    names=sorted(p['tasks']);qs=[p['tasks'][t] for t in names]
    windows=[]
    for q in qs:
        k=q['minutes']//p['step']
        windows.append([(i,i+k) for i in free if i>=idx(q['release']) and i+k<=idx(q['deadline']) and all(j in free for j in range(i,i+k)) and (q['pay_at']=='START' or idx(q['pay_at'])<=i)])
    if provided is not None:
        if set(provided)!=set(names):return False
        combos=[tuple(provided[t] for t in names)]
    else:combos=product(*windows)
    for combo in combos:
        if any(s not in w for s,w in zip(combo,windows)):continue
        a=dict(zip(names,combo));used=[i for l,r in combo for i in range(l,r)]
        if len(set(used))!=len(used) or any(a[b][1]>a[t][0] for t,b in p['dependencies']):continue
        event=[]
        for h in p['holds']:event.append((0,h['account'],-h['minor']))
        for h in p['due']:event.append((idx(h['at']),h['account'],-h['minor']))
        for h in p['receipts']:
            if scenario and idx(h['at'])<n:event.append((idx(h['at']),h['account'],h['minor']))
        for tr in p['transfers']:
            if tr['kind']=='COMMITTED_UNSETTLED_TRANSFER':event.append((0,tr['from'],-tr['minor']))
            elif scenario:event.append((idx(tr['dispatch']),tr['from'],-tr['minor']))
            if scenario and idx(tr['arrival'])<n:event.append((idx(tr['arrival']),tr['to'],tr['minor']))
        for t,q in zip(names,qs):event.append((a[t][0] if q['pay_at']=='START' else idx(q['pay_at']),q['account'],-q['minor']))
        ok=True
        for acct,b in p['accounts'].items():
            if b['opening']<b['reserve']:ok=False
            # At each instant before credit: cumulative earlier deltas and same-time debits.
            for time in {x[0] for x in event if x[1]==acct}|{0}:
                current=b['opening']+sum(d for t,x,d in event if x==acct and (t<time or t==time and d<0))
                if current<b['reserve']:ok=False
        if ok:return True
    return False

def cash_witness(p,sc,z):
    # Sum contributions per account and independent minimum at pre-credit phase.
    initial={a:b['opening'] for a,b in p['accounts'].items()};events=[]
    start=datetime.fromisoformat(p['as_of']);step=timedelta(minutes=p['step']);end=datetime.fromisoformat(p['through'])
    def slot(s):return int((datetime.fromisoformat(s)-start)/step)
    def add(a,t,d):events.append((a,t,d))
    for h in p['holds']:add(h['account'],0,-h['minor'])
    for h in p['due']:add(h['account'],slot(h['at']),-h['minor'])
    for h in p['receipts']:
        if sc and datetime.fromisoformat(h['at'])<end:add(h['account'],slot(h['at']),h['minor'])
    for h in p['transfers']:
        if h['kind']=='COMMITTED_UNSETTLED_TRANSFER':add(h['from'],0,-h['minor'])
        elif sc:add(h['from'],slot(h['dispatch']),-h['minor'])
        if sc and datetime.fromisoformat(h['arrival'])<end:add(h['to'],slot(h['arrival']),h['minor'])
    for w in z['placements']:add(w['account'],slot(w['pay_at']),-w['minor'])
    ending={};minimum={}
    for a,b in p['accounts'].items():
        ending[a]=initial[a]+sum(d for x,t,d in events if x==a)
        times={t for x,t,d in events if x==a}
        minimum[a]=min([initial[a]-b['reserve']]+[initial[a]-b['reserve']+sum(d for x,t,d in events if x==a and (t<k or t==k and d<0)) for k in times])
    return ending==z['cash']['ending_available'] and minimum==z['cash']['minimum_margin'] and sum(ending.values())==sum(initial.values())+sum(d for _,_,d in events)

def validate(p,s,z):
    assert z['authority']=='NONE' and not any(z[k] for k in ('execution','ledger_write','schedule_authorized','handoff_eligible'))
    if z['status']=='FEASIBLE':
        start=datetime.fromisoformat(p['as_of']);step=timedelta(minutes=p['step'])
        witness={x['task']:(int((datetime.fromisoformat(x['start'])-start)/step),int((datetime.fromisoformat(x['end'])-start)/step)) for x in z['placements']}
        return ref(p,s,witness) is True and cash_witness(p,s,z)
    return not z['placements']
def main():
    root=Path(__file__).parent;t=time.perf_counter();explicit=[];grid=[]
    for c in cases():
        for sc,expected in zip((False,True),c['expected']):
            p=c['problem'];z=solve(p,sc)
            # For valid explicit fixtures, compare exact independent oracle as well.
            rr=None if expected=='UNKNOWN' else ref(p,sc)
            ok=z['status']==expected and validate(p,sc,z) and (rr is None or rr==(expected=='FEASIBLE'))
            explicit.append(dict(id=c['id'],scenario=sc,expected=expected,actual=z['status'],reason=z.get('reason'),match=ok,reference=rr,result=z))
    # Different account splits, receipt/transfer timing, shared-task windows and existing holds.
    for openings,arrival,mask,hold_amount,sc in product([(4000,6000),(6500,3500),(4000,5999),(6500,6000)],
            [None,ts(23,9),ts(23,10),ts(23,11),ts(23,12)],
            [(1,1,1,1),(1,1,1,0),(1,0,1,1),(1,1,0,1)],[0,1],(False,True)):
        p=base();p['accounts']['A']['opening'],p['accounts']['B']['opening']=openings;p['transfers'][0]['arrival']=arrival
        p['occupied']=[x for x,on in zip([[ts(22,10),ts(22,11)],[ts(22,11),ts(22,12)],[ts(23,10),ts(23,11)],[ts(23,11),ts(23,12)]],mask) if not on]
        if hold_amount:p['holds']=[hold('B',hold_amount)]
        z=solve(p,sc);r=ref(p,sc);expected='UNKNOWN' if r is None else 'FEASIBLE' if r else 'INFEASIBLE'
        pooled_naive=sum(openings)>=10000+hold_amount and sum(mask)>=4
        grid.append(dict(openings=openings,arrival=arrival,mask=mask,hold=hold_amount,scenario=sc,expected=expected,actual=z['status'],reason=z.get('reason'),
                         match=expected==z['status'] and validate(p,sc,z),pooled_naive=pooled_naive))
    # Search exhaustion must never manufacture infeasibility.
    lim=solve(base(),True,node_limit=1);limit_ok=lim['status']=='UNKNOWN' and lim['reason']=='search_limit' and not lim['placements']
    summary=dict(classification='PUBLIC_AUTHOR_DEVELOPMENT_ONLY',explicit_cases=len(cases()),explicit_runs=len(explicit),explicit_matches=sum(r['match'] for r in explicit),
                 grid_runs=len(grid),grid_matches=sum(r['match'] for r in grid),grid_feasible=sum(r['expected']=='FEASIBLE' for r in grid),
                 grid_infeasible=sum(r['expected']=='INFEASIBLE' for r in grid),grid_unknown=sum(r['expected']=='UNKNOWN' for r in grid),
                 grid_false_allows=sum(r['actual']=='FEASIBLE' and r['expected']!='FEASIBLE' for r in grid),
                 naive_false_allows_on_determined_grid=sum(r['pooled_naive'] and r['expected']=='INFEASIBLE' for r in grid),node_limit_unknown=limit_ok,
                 failures=[{k:r.get(k) for k in ('id','scenario','expected','actual','reason','openings','arrival','mask','hold')} for r in explicit+grid if not r['match']],elapsed_seconds=round(time.perf_counter()-t,3))
    for name,x in [('solver_results',summary),('explicit_rows',explicit),('grid_rows',grid)]: (root/(name+'.json')).write_text(json.dumps(x,ensure_ascii=False,indent=2))
    print(json.dumps(summary,ensure_ascii=False,indent=2))
if __name__=='__main__':main()
