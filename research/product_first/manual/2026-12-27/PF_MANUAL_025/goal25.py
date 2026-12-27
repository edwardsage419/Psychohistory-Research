"""Coarse long-range goal/portfolio research. Explicit reported/assumed buckets, no ledger authority."""
from datetime import date,timedelta
from itertools import product
from copy import deepcopy
from decision_history import hashval,need,norm,integer,label
from workspace24 import exact,val

SCOPE='USER_DECLARED_GOAL_SCENARIO_WITH_INDEPENDENT_PERIOD_CAPS'
ACTION='确认目标、候选路径及分期资源仅供本次条件性规划'
DIMS=('cash_minor','minutes')
LIMIT=30000
def day(x):
    need(isinstance(x,str),'date_required');v=date.fromisoformat(x);need(v.isoformat()==x,'iso_date_required');return v

def validate(s):
    exact(s,'scope as_of timezone_offset_minutes currency periods goals tasks paths')
    need(s['scope']==SCOPE,'explicit_scenario_scope_required');asof=day(s['as_of'])
    integer(s['timezone_offset_minutes'],-840,840)
    need(s['currency'] in (None,'CNY','TWD','USD','EUR','HKD','JPY','GBP','AUD','CAD','KRW'),'single_currency_or_unknown')
    periods=s['periods'];need(isinstance(periods,list) and 1<=len(periods)<=8,'bounded_periods')
    pi={}
    for i,b in enumerate(periods):
        exact(b,'id start end kind capacity mandatory')
        label(b['id']);need(b['id'] not in pi,'duplicate_period');pi[b['id']]=i
        a,z=day(b['start']),day(b['end']);need(a<z and (z-a).days<=93 and (z-asof).days<=366,'bounded_period_dates')
        if i==0:need(a<=asof<z and b['kind']=='CURRENT_REPORTED','current_period_anchor_required')
        else:need(a==day(periods[i-1]['end']) and b['kind']=='FUTURE_ASSUMPTION','future_independent_adjacent_assumptions_required')
        for k in ('capacity','mandatory'):
            exact(b[k],'cash_minor minutes')
            for v in b[k].values():val(v)
    goals=s['goals'];need(isinstance(goals,list) and 1<=len(goals)<=3,'bounded_goals')
    gi={}
    for g in goals:
        exact(g,'id label metric unit target deadline')
        label(g['id']);label(g['label']);label(g['metric']);label(g['unit']);integer(g['target'],0,10**9)
        need(g['id'] not in gi and g['deadline'] in pi,'goal_identity_or_deadline');gi[g['id']]=g
    tasks=s['tasks'];need(isinstance(tasks,list) and len(tasks)<=9,'bounded_tasks')
    ti={}
    for t in tasks:
        exact(t,'id label cash_minor minutes earliest latest predecessors')
        label(t['id']);label(t['label']);need(t['id'] not in ti,'duplicate_task_identity');ti[t['id']]=t
        for k in DIMS:val(t[k])
        need(t['earliest'] in pi and t['latest'] in pi and pi[t['earliest']]<=pi[t['latest']],'invalid_task_period')
        need(isinstance(t['predecessors'],list) and len(set(t['predecessors']))==len(t['predecessors']),'predecessor_identity')
    for t in tasks:need(set(t['predecessors'])<=set(ti) and t['id'] not in t['predecessors'],'unknown_predecessor')
    paths=s['paths'];need(isinstance(paths,list) and 1<=len(paths)<=12,'bounded_paths')
    path_ids=set();by_goal={k:[] for k in gi}
    for p in paths:
        exact(p,'id goal tasks expected_value')
        label(p['id']);need(p['id'] not in path_ids and p['goal'] in gi,'path_identity');path_ids.add(p['id'])
        need(isinstance(p['tasks'],list) and len(set(p['tasks']))==len(p['tasks']) and set(p['tasks'])<=set(ti),'path_task_mapping')
        val(p['expected_value']);need(p['tasks'] or p['expected_value'] is None,'empty_path_has_no_forecast')
        by_goal[p['goal']].append(p)
    n=1
    for ps in by_goal.values():need(ps,'each_goal_has_user_path');n*=len(ps)
    need(n<=24,'bounded_joint_path_combinations')
    return pi,gi,ti,by_goal

def topo(ids,ti):
    order=[];left=set(ids)
    while left:
        ready=sorted(k for k in left if set(ti[k]['predecessors'])<=set(order))
        if not ready:return None
        order.extend(ready);left-=set(ready)
    return order

def solve(s,chosen,limit=LIMIT):
    pi,gi,ti,by=validate(s);integer(limit,1,LIMIT)
    need(isinstance(chosen,list) and len(chosen)==len(gi) and len(set(chosen))==len(chosen),'explicit_one_path_per_goal')
    paths=[p for p in s['paths'] if p['id'] in chosen];need(len(paths)==len(gi) and {p['goal'] for p in paths}==set(gi),'one_path_per_goal')
    ids={k for p in paths for k in p['tasks']}
    forecast=[dict(goal=p['goal'],path=p['id'],metric=gi[p['goal']]['metric'],unit=gi[p['goal']]['unit'],target=gi[p['goal']]['target'],stated_expected=p['expected_value'],
                   stated_gap=None if p['expected_value'] is None else max(0,gi[p['goal']]['target']-p['expected_value']),actual=None,scope='USER_REPORTED_PLAN_ESTIMATE_ONLY') for p in paths]
    base=dict(paths=sorted(chosen),forecast=forecast,selected_tasks=sorted(ids),no_actual_or_reservation=True,whole_calendar_proven=False)
    def early(status,reason,**kw):return norm(dict(base,status=status,reason=reason,**kw))
    if any(not set(ti[k]['predecessors'])<=ids for k in ids):
        return early('INFEASIBLE','selected_path_missing_predecessor',witness=None,nodes=0)
    order=topo(ids,ti)
    if order is None:return early('INFEASIBLE','selected_dependency_cycle',witness=None,nodes=0)
    latest={k:min([pi[ti[k]['latest']]]+[pi[gi[p['goal']]['deadline']] for p in paths if k in p['tasks']]) for k in ids}
    missing=[];remaining=[];baseline_deficits=[]
    for i,b in enumerate(s['periods']):
        r={}
        for d in DIMS:
            c,m=b['capacity'][d],b['mandatory'][d]
            if c is None:missing.append(dict(field=['periods',b['id'],'capacity',d]));r[d]=None
            elif m is None:missing.append(dict(field=['periods',b['id'],'mandatory',d]));r[d]=c
            else:r[d]=c-m
            if m is None and c is None:missing.append(dict(field=['periods',b['id'],'mandatory',d]))
            if r[d] is not None and r[d]<0:baseline_deficits.append(dict(period=b['id'],dimension=d,shortfall=-r[d]))
        remaining.append(r)
    if baseline_deficits:return early('INFEASIBLE','mandatory_period_shortfall',deficits=baseline_deficits,witness=None,nodes=0)
    for k in order:
        for d in DIMS:
            if ti[k][d] is None:missing.append(dict(field=['tasks',k,d]))
    used=[{d:0 for d in DIMS} for _ in remaining];assigned={};nodes=0;cut=False
    def visit(j):
        nonlocal nodes,cut
        if j==len(order):return True
        k=order[j];t=ti[k]
        lo=max([pi[t['earliest']]]+[assigned[p] for p in t['predecessors']])
        for i in range(lo,latest[k]+1):
            if nodes>=limit:cut=True;return False
            nodes+=1
            delta={d:t[d] or 0 for d in DIMS} # Known nonnegative lower bound ONLY if missing.
            if any(remaining[i][d] is not None and used[i][d]+delta[d]>remaining[i][d] for d in DIMS):continue
            assigned[k]=i
            for d in DIMS:used[i][d]+=delta[d]
            if visit(j+1):return True
            for d in DIMS:used[i][d]-=delta[d]
            assigned.pop(k)
            if cut:return False
        return False
    ok=visit(0)
    if not ok:return early('UNKNOWN' if cut else 'INFEASIBLE','bounded_search_exhausted' if cut else 'no_assignment_even_under_known_lower_bounds',witness=None,nodes=nodes,missing=missing)
    witness=[dict(task=k,period=s['periods'][assigned[k]]['id'],order=i,kind=s['periods'][assigned[k]]['kind']) for i,k in enumerate(order)]
    usage=[]
    for i,b in enumerate(s['periods']):
        assigned_here=[k for k in ids if assigned[k]==i]
        dims={}
        for d in DIMS:
            vals=[ti[k][d] for k in assigned_here];m=b['mandatory'][d];c=b['capacity'][d]
            known=sum(v for v in vals if v is not None)+(m or 0);unknown=sum(v is None for v in vals)+(m is None)
            dims[d]=dict(capacity=c,known_required_lower=known,required=None if unknown else known,remaining=None if c is None or unknown else c-known)
        usage.append(dict(period=b['id'],kind=b['kind'],tasks=sorted(assigned_here),dimensions=dims))
    return early('UNKNOWN' if missing else 'FEASIBLE_UNDER_DECLARED_PERIOD_CAPS','relaxed_lower_bound_only' if missing else 'aggregate_ordered_witness',
                 witness=None if missing else witness,relaxed_assignment=witness if missing else None,usage=usage,nodes=nodes,missing=missing,
                 current_tasks=[] if missing else [x['task'] for x in witness if x['kind']=='CURRENT_REPORTED'],
                 future_assumptions=[b['id'] for b in s['periods'] if b['kind']=='FUTURE_ASSUMPTION'])

def compare(s,action,limit=LIMIT):
    need(action==ACTION,'explicit_scenario_confirmation_required')
    pi,gi,ti,by=validate(s);rows=[]
    for ps in product(*by.values()):rows.append(solve(s,[p['id'] for p in ps],limit))
    return norm(dict(status='GOAL_COMPARISON_ONLY',scenario_hash=hashval(s),rows=rows,selected=None,record_write=False,
        comparison='CURRENT_REPORTED_AND_FUTURE_ASSUMPTIONS_ONLY',independent_period_budgets=True))
