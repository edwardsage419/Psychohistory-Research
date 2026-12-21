"""Structured date-level research solver, no language parser or ledger writes.
Uses actual CG11 native EDF time feasibility. Cash at explicit current cutoff,
integer minor units. Expected receipts only in separately labelled hypothesis.
"""
from datetime import date,timedelta
from itertools import combinations
from psychohistory.decision_resources import ResourceState,evaluate_resources
from pf_contract import digest

def require(ok,msg):
    if not ok:raise ValueError(msg)
def solve(problem,selected,hypothesis=False):
    require(type(hypothesis) is bool,'hypothesis_flag');start=date.fromisoformat(problem['as_of']);end=date.fromisoformat(problem['through']);n=(end-start).days+1
    require(1<=n<=62 and problem['currency']=='CNY','scope_or_currency')
    def number(v):require(type(v) is int and 0<=v<=10**12,'integer_minor_or_minutes');return v
    balance=number(problem['balance_minor']);reserve=number(problem['reserve_minor'])
    plans=problem['plans'];require(1<=len(plans)<=4 and len(set(plans))==len(plans),'plan_identity')
    selected=set(selected);require(selected<=set(plans),'unknown_plan')
    all_costs=problem['costs'];tasks=problem['tasks'];forecasts=problem['forecasts']
    ids=[c['id'] for c in all_costs]+[t['id'] for t in tasks]+[f['id'] for f in forecasts]
    require(len(set(ids))==len(ids),'duplicate_event_or_task_identity')
    costs={};credits={}
    def day(x):
        d=date.fromisoformat(x);require(start<=d<=end,'outside_horizon');return d
    for c in all_costs:
        d=day(c['date']);amount=number(c['minor']);require(c.get('plan') is None or c['plan'] in plans,'unbound_cost_plan')
        if c.get('plan') is None or c['plan'] in selected:costs[d]=costs.get(d,0)+amount
    for f in forecasts:
        d=day(f['date']);amount=number(f['minor']);require(f.get('kind')=='ESTIMATED_RECEIPT','not_estimate')
        if hypothesis:
            # Same-day chronology unconfirmed: assume available only next civil day.
            effective=d+timedelta(days=1);credits[effective]=credits.get(effective,0)+amount
    rows=[];negative=balance-reserve<0
    for i in range(n):
        d=start+timedelta(days=i);credit=credits.get(d,0);cost=costs.get(d,0);balance+=credit-cost;slack=balance-reserve;negative|=slack<0
        rows.append({'date':d.isoformat(),'hypothetical_credit_minor':credit,'cost_minor':cost,'balance_minor':balance,'reserve_margin_minor':slack})
    capacities=[]
    for ds,m in problem['capacity'].items():
        day(ds);require(type(m) is int and 0<=m<=1440,'invalid_day_capacity');capacities.append({'date':ds,'minutes':m})
    shared=[];specific=[]
    for t in tasks:
        release=day(t['release']);deadline=day(t['deadline']);require(release<=deadline,'release_after_deadline')
        total=number(t['minutes']);require(t.get('plan') is None or t['plan'] in plans,'unbound_task_plan')
        native={'id':t['id'],'label':t['id'],'total_minutes':total,'completed_minutes':0,'release':t['release'],'deadline':t['deadline'],'mode':t.get('mode','splittable'),'source':'synthetic structured development'}
        if t.get('plan') is None:shared.append(native)
        elif t['plan'] in selected:specific.append(native)
    resource=ResourceState.model_validate({'as_of':problem['as_of'],'capacity':capacities,'shared_tasks':shared,'options':[{'option_id':'joint','tasks':specific}]})
    time=evaluate_resources(resource,current_date=start)['options']['joint']['time']
    status='INSUFFICIENT' if negative or time['status']=='INFEASIBLE' else 'UNKNOWN' if time['status']!='FEASIBLE' else 'FEASIBLE'
    return {'status':status,'selected':sorted(selected),'cash_status':'INSUFFICIENT' if negative else 'FEASIBLE','time':time,'cash_rows':rows,
            'minimum_reserve_margin_minor':min([problem['balance_minor']-reserve]+[r['reserve_margin_minor'] for r in rows]),
            'qualification':'HYPOTHETICAL_RECEIPTS_NOT_AVAILABLE_CASH' if hypothesis else 'CONFIRMED_BALANCE_ONLY_CONSERVATIVE','authority':'NONE','ledger_write':False,
            'dependency':digest({'problem':problem,'selected':sorted(selected),'hypothesis':hypothesis})}

def compare(problem,hypothesis=False):
    names=sorted(problem['plans']);variants=[solve(problem,x,hypothesis) for i in range(len(names)+1) for x in combinations(names,i)]
    safe=[set(v['selected']) for v in variants if v['status']=='FEASIBLE']
    return {'maximal':sorted(sorted(v) for v in safe if not any(v<w for w in safe)),'variants':variants,'hypothesis':hypothesis,'chosen':None}
