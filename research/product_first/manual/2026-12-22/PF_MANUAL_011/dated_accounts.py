"""PF11 bounded dated multi-account/time solver. Research-only.
All resource identities and inputs are explicit structured synthetic premises.
No actual cash movement, record/commit authority, model inference, or external service.
"""
from datetime import datetime, timezone, timedelta
from collections import defaultdict
from itertools import product
import json, hashlib

MAX_NODES=200000
class Unknown(ValueError): pass
def need(c,r):
    if not c:raise Unknown(r)
def integer(v,lo=0,hi=10**12):
    need(type(v)is int and lo<=v<=hi,'invalid_exact_integer');return v
def key(v):
    need(isinstance(v,str) and 0<len(v)<=128 and v==v.strip(),'invalid_identity');return v
def strict(obj,fields):need(isinstance(obj,dict) and set(obj)==set(fields),'invalid_fields')
def digest(x):return hashlib.sha256(json.dumps(x,sort_keys=True,ensure_ascii=False,separators=(',',':'),allow_nan=False).encode()).hexdigest()
def clock(s):
    need(isinstance(s,str),'timestamp_required')
    try:d=datetime.fromisoformat(s)
    except ValueError:raise Unknown('invalid_timestamp')
    need(d.tzinfo is not None and d.utcoffset() is not None and d.second==0 and d.microsecond==0,'explicit_minute_timezone_required')
    return d.astimezone(timezone.utc)
def stamp(d):return d.isoformat(timespec='minutes')

def compile_problem(p):
    strict(p,('as_of','through','step','currency','calendar','accounts','available','occupied','holds','due','receipts','transfers','tasks','dependencies'))
    need(p['currency']=='CNY','unsupported_currency');key(p['calendar'])
    begin,end=clock(p['as_of']),clock(p['through']);step=integer(p['step'],15,120)
    need(step in (15,30,60,120),'unsupported_grid')
    n0=(end-begin).total_seconds();need(0<n0<=7*86400 and n0%(step*60)==0,'invalid_horizon')
    n=int(n0//(step*60));need(n<=336,'grid_limit')
    def index(s,*,end_ok=False):
        q=(clock(s)-begin).total_seconds()
        need(0<=q<=n0 and q%(step*60)==0 and (end_ok or q<n0),'off_grid_or_horizon')
        return int(q//(step*60))
    def future_index(s):
        q=(clock(s)-begin).total_seconds()
        need(0<=q<=62*86400 and q%(step*60)==0,'off_grid_or_receipt_time_bound')
        return int(q//(step*60))
    identities=set()
    def eid(v):
        v=key(v);need(v not in identities,'duplicate_economic_or_task_identity');identities.add(v);return v
    need(isinstance(p['accounts'],dict) and 1<=len(p['accounts'])<=4,'account_limit')
    accounts={};basis_sources=set()
    for a,v in p['accounts'].items():
        key(a);strict(v,('opening','reserve','basis','currency'))
        need(v['currency']==p['currency'],'mixed_currency')
        b=key(v['basis']);need(b not in basis_sources,'ambiguous_account_basis_alias');basis_sources.add(b)
        accounts[a]={'opening':integer(v['opening']),'reserve':integer(v['reserve']),'basis':b}
    def account(a):need(a in accounts,'unbound_account');return a
    def slots(xs):
        need(isinstance(xs,list) and len(xs)<=48,'interval_limit')
        used=set()
        for x in xs:
            need(isinstance(x,list) and len(x)==2,'interval_fields')
            a,b=index(x[0]),index(x[1],end_ok=True);need(a<b,'invalid_interval');used.update(range(a,b))
        return used
    free=slots(p['available'])-slots(p['occupied'])
    # Fixed obligations are new deductions relative to opening basis; already reflected
    # economic events are not input again. Held amounts reduce available cash at cutoff.
    fixed=[];conditional=[];excluded=[]
    for k in ('holds','due','receipts','transfers'):
        need(isinstance(p[k],list) and len(p[k])<=32,'economic_event_limit')
    for h in p['holds']:
        strict(h,('id','account','minor','scope'));need(h['scope']=='UNREFLECTED_EXISTING_HOLD','unreconciled_hold')
        fixed.append((0,account(h['account']),-integer(h['minor']),eid(h['id']),'hold'))
    for h in p['due']:
        strict(h,('id','account','minor','at','scope'));need(h['scope']=='UNHELD_MANDATORY_DEBIT','unreconciled_due')
        fixed.append((index(h['at']),account(h['account']),-integer(h['minor']),eid(h['id']),'mandatory'))
    for h in p['receipts']:
        strict(h,('id','account','minor','at','kind'));i=eid(h['id']);a=account(h['account']);m=integer(h['minor'])
        need(h['kind']=='PENDING_EXTERNAL_RECEIPT','receipt_not_pending_or_already_in_basis')
        at=None if h['at'] is None else future_index(h['at'])
        excluded.append({'id':i,'account':a,'minor':m,'arrival_slot':at,'kind':h['kind']})
        if at is not None and at<n:conditional.append((at,a,m,i,'assumed_external_receipt'))
    for h in p['transfers']:
        strict(h,('id','from','to','minor','dispatch','arrival','kind'));i=eid(h['id']);a=account(h['from']);b=account(h['to'])
        need(a!=b,'self_transfer');m=integer(h['minor'],1)
        need(h['kind'] in ('PROPOSED_TRANSFER','COMMITTED_UNSETTLED_TRANSFER'),'transfer_scope')
        s=index(h['dispatch']);e=None if h['arrival'] is None else future_index(h['arrival'])
        need(e is None or e>s,'transfer_arrival_must_follow_dispatch')
        # Committed unsettled outgoing funds reserved at cutoff. No duplicate dispatch debit.
        if h['kind']=='COMMITTED_UNSETTLED_TRANSFER':fixed.append((0,a,-m,i,'committed_transfer_hold'))
        elif e is not None:conditional.append((s,a,-m,i,'proposed_transfer_debit'))
        if e is not None and e<n:conditional.append((e,b,m,i,'assumed_transfer_credit'))
        excluded.append({'id':i,'account':b,'source_account':a,'minor':m,'arrival_slot':e,'kind':h['kind']})
    need(isinstance(p['tasks'],dict) and 1<=len(p['tasks'])<=6,'task_limit')
    tasks={}
    for t,q in p['tasks'].items():
        eid(t);strict(q,('account','minor','minutes','release','deadline','pay_at','scope'))
        need(q['scope']=='NEW_UNCOMMITTED_TASK','task_scope_unreconciled')
        m=integer(q['minutes'],1,7*1440);need(m%step==0,'duration_not_on_grid')
        a=index(q['release']);b=index(q['deadline'],end_ok=True);need(a<b,'invalid_task_window')
        pay=None if q['pay_at']=='START' else index(q['pay_at'])
        tasks[t]={'account':account(q['account']),'minor':integer(q['minor']),'length':m//step,'release':a,'deadline':b,'pay':pay,'pred':set()}
    need(isinstance(p['dependencies'],list),'dependency_fields')
    for pair in p['dependencies']:
        need(isinstance(pair,list) and len(pair)==2,'dependency_tuple')
        a,b=pair;need(a in tasks and b in tasks and a!=b and b not in tasks[a]['pred'],'invalid_duplicate_dependency')
        tasks[a]['pred'].add(b)
    ordered=[];rest=set(tasks)
    while rest:
        ready=sorted(t for t in rest if tasks[t]['pred']<=set(ordered))
        need(ready,'dependency_cycle');ordered+=ready;rest-=set(ready)
    return dict(accounts=accounts,begin=begin,n=n,step=step,free=free,fixed=fixed,conditional=conditional,excluded=excluded,tasks=tasks,order=ordered)

def cash_prefix(c,events):
    """Debit-first at tied time; check pre-credit and post-credit per account.
    Holds are availability deductions, not accounting transactions.
    """
    bal={a:x['opening'] for a,x in c['accounts'].items()};margin={a:bal[a]-x['reserve'] for a,x in c['accounts'].items()}
    rows=[];first=next((dict(slot=0,account=a,event='opening_reserve',shortfall=-m) for a,m in margin.items() if m<0),None)
    for t,a,d,i,kind in sorted(events,key=lambda x:(x[0],x[2]>=0,x[1],x[3],x[4])):
        bal[a]+=d;slack=bal[a]-c['accounts'][a]['reserve'];margin[a]=min(margin[a],slack)
        rows.append(dict(slot=t,account=a,event=i,kind=kind,delta=d,available=bal[a],reserve_margin=slack))
        if slack<0 and first is None:first=dict(slot=t,account=a,event=i,shortfall=-slack)
    if first is None and any(v<0 for v in margin.values()):
        a=next(a for a,v in margin.items() if v<0);first=dict(slot=0,account=a,event='opening_reserve',shortfall=-margin[a])
    return dict(pass_=all(x>=0 for x in margin.values()),minimum_margin=margin,ending_available=bal,rows=rows,first_shortfall=first)

def solve(p,scenario=False,*,node_limit=MAX_NODES):
    base=dict(authority='NONE',ledger_write=False,execution=False,schedule_authorized=False,handoff_eligible=False)
    try:
        need(type(scenario)is bool,'scenario_flag');integer(node_limit,1,MAX_NODES);c=compile_problem(p)
        # A conditional receipt is never promoted to current balance. Missing transfer arrival
        # prevents a complete conditional transfer scenario (reserved source debit remains base).
        if scenario and any(x['arrival_slot'] is None for x in c['excluded']):raise Unknown('conditional_arrival_unknown')
        fixed=c['fixed']+(c['conditional'] if scenario else [])
        f=cash_prefix(c,fixed);qualification='CONDITIONAL_ASSUMED_RECEIPTS_TRANSFERS' if scenario else 'OPENING_ONLY_EXCLUDE_UNSETTLED_CREDITS'
        common=dict(base,qualification=qualification,scenario=scenario,excluded_unsettled=c['excluded'],basis_sha256=digest(p),tie_policy='DEBIT_BEFORE_CREDIT',node_limit=node_limit)
        if not f['pass_']:return dict(common,status='INFEASIBLE',reason='fixed_cash_prefix',cash=f,placements=[],nodes=0,complete_time_witnesses=0)
        possible={}
        for name,t in c['tasks'].items():
            possible[name]=[s for s in range(t['release'],t['deadline']-t['length']+1)
                            if (t['pay'] is None or t['pay']<=s) and set(range(s,s+t['length']))<=c['free']]
        if any(not x for x in possible.values()):return dict(common,status='INFEASIBLE',reason='no_contiguous_task_window',cash=f,placements=[],nodes=0,complete_time_witnesses=0)
        placed={};used=set();events=[];nodes=0;full=0;fail_cash=None;solution=None;limited=False
        def visit(j):
            nonlocal nodes,full,fail_cash,solution,limited
            if j==len(c['order']):
                full+=1;check=cash_prefix(c,fixed+events)
                if check['pass_']:solution=(dict(placed),check);return True
                if fail_cash is None:fail_cash=check
                return False
            name=c['order'][j];t=c['tasks'][name]
            for s in possible[name]:
                if nodes>=node_limit:limited=True;return False
                nodes+=1;e=s+t['length'];slots=set(range(s,e))
                if used&slots or any(placed[b][1]>s for b in t['pred']):continue
                placed[name]=(s,e);used.update(slots)
                events.append((s if t['pay'] is None else t['pay'],t['account'],-t['minor'],name,'task_payment'))
                if visit(j+1):return True
                events.pop();used.difference_update(slots);del placed[name]
                if limited:return False
            return False
        visit(0)
        if solution:
            loc,cash=solution
            def at(s):return stamp(c['begin']+timedelta(minutes=c['step']*s))
            placements=[dict(task=t,start=at(s),end=at(e),account=c['tasks'][t]['account'],minor=c['tasks'][t]['minor'],
                        pay_at=at(s if c['tasks'][t]['pay'] is None else c['tasks'][t]['pay'])) for t,(s,e) in sorted(loc.items())]
            return dict(common,status='FEASIBLE',reason='witness',cash=cash,placements=placements,nodes=nodes,complete_time_witnesses=full)
        return dict(common,status='UNKNOWN' if limited else 'INFEASIBLE',reason='search_limit' if limited else ('all_time_witnesses_cash_infeasible' if full else 'joint_time_conflict'),
                    cash=fail_cash or f,placements=[],nodes=nodes,complete_time_witnesses=full)
    except (Unknown,TypeError,ValueError,KeyError,IndexError,OverflowError) as e:return dict(base,status='UNKNOWN',reason=str(e),scenario=scenario,placements=[])
