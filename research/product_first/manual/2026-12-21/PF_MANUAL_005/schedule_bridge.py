"""Research-only composition of PF4 dated solver and PF5 shared journal.
Explicit, typed, already-reconciled owner pool map. No natural-language claim release.
Amounts and tasks are new plan demands, not already reflected commitments.
"""
from datetime import date
from dated_plan import solve
from shared_journal import require,ident,numeric

def preview(journal,owner,token,plan_id,rev,problem,cash_pool,time_pools,*,prior_unused=False,hypothesis=False):
    view=journal.view(owner,token);pool=view['pools'];p=view['plans'].get(plan_id);old=p['alloc'] if p and p['status']=='ACTIVE' and p['rev']==rev else {}
    require((p is None and rev==0) or (p and p['rev']==rev and p['status']=='ACTIVE' and prior_unused is True),'stale_or_unreconciled_prior_plan')
    cash=pool[cash_pool];as_of=problem['as_of']
    require(cash['kind']=='cash' and cash['unit']==problem['currency']=='CNY' and cash['as_of']==as_of,'cash_pool_scope')
    require(len(set(time_pools.values()))==len(time_pools),'duplicate_time_pool_alias')
    caps={}
    for day,key in time_pools.items():
        tp=pool[key];require(tp['kind']=='time' and tp['unit']=='min' and tp['day']==day and tp['as_of']==as_of,'time_pool_scope')
        available=tp['remaining']+old.get(key,0)
        if available<0:return {'status':'INSUFFICIENT','reason':'existing_time_commitment_shortfall','offer':None,'authority':'NONE'}
        caps[day]=available
    available_cash=cash['remaining']+old.get(cash_pool,0)
    if available_cash<0:return {'status':'INSUFFICIENT','reason':'existing_cash_commitment_shortfall','offer':None,'authority':'NONE'}
    # This explicit contract states all listed obligations are newly requested or replace the
    # current plan's unused commitment. Already reserved shared obligations stay in the journal.
    require(problem.get('demand_scope')=='NEW_OR_REPLACE_UNUSED_PLAN_ONLY','demand_scope_not_reconciled')
    data={**problem,'balance_minor':available_cash,'reserve_minor':0,'capacity':caps}
    result=solve(data,data['plans'],hypothesis)
    base={'status':result['status'],'research':result,'offer':None,'authority':'NONE','execution':False,'generation':view['generation']}
    if hypothesis or result['status']!='FEASIBLE':return base
    amount=sum(x['minor'] for x in data['costs']);alloc={}
    if amount:alloc[cash_pool]=amount
    tasks={x['id']:x for x in data['tasks']};used={k:0 for k in tasks}
    for s in result['time']['schedule']:
        ds,tid,mins=s['date'],s['task_id'],s['minutes'];require(tid in tasks and tasks[tid]['release']<=ds<=tasks[tid]['deadline'] and ds in time_pools and type(mins) is int and mins>0,'invalid_schedule_witness')
        key=time_pools[ds];alloc[key]=alloc.get(key,0)+mins;used[tid]+=mins
    require(all(used[k]==x['minutes'] for k,x in tasks.items()),'schedule_witness_incomplete')
    require(alloc,'empty_commitment')
    offer=journal.prepare(owner,token,plan_id,rev,alloc,as_of,prior_unused=prior_unused)
    if offer['generation']!=view['generation'] or offer['status']!='READY':return {**base,'status':'STALE_OR_INSUFFICIENT','reason':'shared_resources_changed','offer':None}
    return {**base,'offer':offer,'qualification':'RESEARCH_SCHEDULE_TO_ATOMIC_EXPLICIT_CONFIRMATION'}
