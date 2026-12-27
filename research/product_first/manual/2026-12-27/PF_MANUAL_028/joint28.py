"""Exact bounded conditional coordination of saved selected paths.
Separate per-plan caps and one explicitly confirmed common pool; no ledger mutation.
"""
from copy import deepcopy
from itertools import combinations
from decision_history import hashval,need,norm,integer
from workspace24 import exact,val
from goal25 import validate,day,DIMS,topo

SCOPE='SHARED_POOL_CONDITIONAL_ONLY'
ACTION='确认各期共同资源上限和全部既有承诺仅供联合试算，未到账资金不计入，不预留资源'
STAGE_ACTION='确认列出的当前事项均为尚未承诺的新任务，仅核对当前账户与日历'
LIMIT=50000

def period_key(p):return (p['start'],p['end'],p['kind'])
def compatible(plans):
    need(isinstance(plans,list) and 2<=len(plans)<=3,'two_or_three_saved_plans')
    refs=[x['record'] for x in plans];need(len(set(refs))==len(refs) and 'COMMON' not in refs,'distinct_saved_records_and_reserved_pool')
    first=plans[0]['scenario'];validate(first)
    need(first['currency'] is not None,'confirm_common_currency')
    axes=[period_key(p) for p in first['periods']]
    for x in plans:
        s=x['scenario'];validate(s)
        need(s['as_of']==first['as_of'] and s['timezone_offset_minutes']==first['timezone_offset_minutes'] and s['currency']==first['currency'],'matching_date_zone_currency_required')
        need([period_key(p) for p in s['periods']]==axes,'period_boundaries_require_reconciliation')
        paths=[p for p in s['paths'] if p['id'] in x['chosen']]
        need(len(paths)==len(s['goals']) and {p['goal'] for p in paths}=={g['id'] for g in s['goals']},'one_saved_path_per_goal')
    return first

def draft(plans,generation,turn_hash):
    first=compatible(plans);rows=[];evidence=[];possible={}
    for i,p in enumerate(first['periods']):
        row=dict(id=p['id'],start=p['start'],end=p['end'],kind=p['kind'],capacity={},mandatory={})
        for k in ('capacity','mandatory'):
            for d in DIMS:
                xs=[dict(record=x['record'],plan_digest=x['plan_digest'],field=['periods',x['scenario']['periods'][i]['id'],k,d],value=x['scenario']['periods'][i][k][d]) for x in plans]
                values=[x['value'] for x in xs];v=values[0] if values[0] is not None and all(y==values[0] for y in values) else None
                row[k][d]=v;evidence.append(dict(field=[i,k,d],candidate=v,sources=xs,qualification='EQUAL_DECLARATIONS_NOT_PROVEN_SAME_POOL' if v is not None else 'MISSING_OR_DIFFERENT'))
        rows.append(row)
    for x in plans:
        s=x['scenario'];ids={k for p in s['paths'] if p['id'] in x['chosen'] for k in p['tasks']}
        for t in s['tasks']:
            if t['id'] in ids:possible.setdefault(t['label'],[]).append(dict(record=x['record'],task=t['id']))
    duplicates=[dict(label=k,references=v) for k,v in sorted(possible.items()) if len({x['record'] for x in v})>1]
    packet=norm(dict(scope=SCOPE,source_hash=turn_hash,generation=generation,
        plans=[dict(record=x['record'],revision=x['revision'],plan_digest=x['plan_digest'],report_head=x['report_head'],reconciliation_required=x['reconciliation_required']) for x in plans],
        as_of=first['as_of'],timezone_offset_minutes=first['timezone_offset_minutes'],currency=first['currency'],periods=rows,shared=[]))
    return dict(status='JOINT_DRAFT_ONLY',packet=packet,packet_hash=hashval(packet),candidates=evidence,possible_shared_tasks=duplicates,
        question='这些上限和既有承诺是否属于同一个资金及时间范围？',record_write=False)

def confirm(packet,patches,shared,action):
    need(action==ACTION and packet['scope']==SCOPE,'explicit_shared_pool_confirmation_required')
    a=deepcopy(packet);need(isinstance(patches,list) and len(patches)<=32,'bounded_common_field_patches')
    seen=set()
    for x in patches:
        exact(x,'field value');f=x['field'];need(isinstance(f,list) and len(f)==3,'explicit_period_field')
        i,k,d=f;integer(i,0,len(a['periods'])-1);need(k in ('capacity','mandatory') and d in DIMS,'only_common_capacity_mandatory_fields')
        need(tuple(f) not in seen,'duplicate_common_field_patch');seen.add(tuple(f));a['periods'][i][k][d]=val(x['value'])
    need(isinstance(shared,list) and len(shared)<=9,'bounded_shared_identity_groups')
    a['shared']=deepcopy(shared);return norm(a)

def compile_tasks(plans,confirmed):
    """Record scoped IDs remain separate unless an explicit group is exactly compatible."""
    tasks={};refmap={};planmap={};windows={}
    for i,x in enumerate(plans):
        s=x['scenario'];pi={p['id']:j for j,p in enumerate(s['periods'])};gs={g['id']:g for g in s['goals']}
        paths=[p for p in s['paths'] if p['id'] in x['chosen']]
        ids={k for p in paths for k in p['tasks']}
        for j,t in enumerate(s['tasks']):
            if t['id'] not in ids:continue
            key=(x['record'],t['id']);gid='r'+str(i+1)+'t'+str(j+1)
            refmap[key]=gid;tasks[key]=t
            windows[key]=(pi[t['earliest']],min([pi[t['latest']]]+[pi[gs[p['goal']]['deadline']] for p in paths if t['id'] in p['tasks']]))
        # Guard selected path closure and retain per-record declared limits.
        need(all(set(t['predecessors'])<=ids for t in s['tasks'] if t['id'] in ids),'saved_path_missing_predecessor')
        planmap[x['record']]=x
    seen=set()
    for group in confirmed['shared']:
        need(isinstance(group,list) and 2<=len(group)<=len(plans),'shared_group_size')
        refs=[]
        for r in group:
            exact(r,'record task');key=(r['record'],r['task'])
            need(key in refmap and key not in seen,'unknown_or_duplicate_shared_task');refs.append(key);seen.add(key)
        need(len({r[0] for r in refs})==len(refs),'shared_tasks_across_distinct_plans')
        # Do not silently reconcile unequal resource requirements or task descriptions.
        def signature(k):
            t=tasks[k];return (t['label'],t['cash_minor'],t['minutes'],windows[k])
        need(len({signature(k) for k in refs})==1,'shared_identity_conflicting_declared_fields')
        gid=min(refmap[k] for k in refs)
        for k in refs:refmap[k]=gid
    nodes={}
    for k,t in tasks.items():
        gid=refmap[k];pre=sorted(refmap[(k[0],p)] for p in t['predecessors']);need(gid not in pre,'shared_identity_creates_cycle')
        u=nodes.get(gid)
        if u:
            need(u['predecessors']==pre,'shared_identity_conflicting_dependencies')
            u['owners'].append(k[0]);u['refs'].append(dict(record=k[0],task=k[1]))
        else:nodes[gid]=dict(id=gid,label=t['label'],cash_minor=t['cash_minor'],minutes=t['minutes'],earliest=windows[k][0],latest=windows[k][1],
                            predecessors=pre,owners=[k[0]],refs=[dict(record=k[0],task=k[1])])
    return nodes,planmap

def solve_group(nodes,planmap,confirmed,group,limit=LIMIT):
    integer(limit,1,LIMIT)
    group=tuple(group);gx=set(group)
    selected={k:dict(v,owners=[r for r in v['owners'] if r in gx],refs=[r for r in v['refs'] if r['record'] in gx]) for k,v in nodes.items() if gx.intersection(v['owners'])}
    base=dict(records=list(group),task_count=len(selected),shared_count=sum(len(t['owners'])>1 for t in selected.values()),record_write=False)
    def ret(status,reason,**kw):return norm(dict(base,status=status,reason=reason,**kw))
    if any(planmap[x]['reconciliation_required'] for x in group):return ret('UNKNOWN','reported_completed_tasks_require_plan_reconciliation',nodes=0,witness=None)
    if len(selected)>9:return ret('UNKNOWN','bounded_joint_task_limit',nodes=0,witness=None)
    order=topo(selected,selected)
    if order is None:return ret('INFEASIBLE','joint_dependency_cycle',nodes=0,witness=None)
    # One shared pool + each saved plan's independently declared ceiling. No summation of plan capacities or mandatory obligations.
    pools={'COMMON':confirmed['periods']};pools.update({r:planmap[r]['scenario']['periods'] for r in group})
    remaining={};missing=[];deficits=[]
    for r,ps in pools.items():
        remaining[r]=[]
        for i,p in enumerate(ps):
            rr={}
            for d in DIMS:
                c,m=p['capacity'][d],p['mandatory'][d]
                if c is None:missing.append([r,i,'capacity',d])
                if m is None:missing.append([r,i,'mandatory',d])
                rr[d]=None if c is None else c-(m or 0)
                if rr[d] is not None and rr[d]<0:deficits.append(dict(pool=r,period=i,dimension=d,shortfall=-rr[d]))
            remaining[r].append(rr)
    if deficits:return ret('INFEASIBLE','mandatory_shortfall',deficits=deficits,nodes=0,witness=None)
    # Explain certified lower-bound gaps directly. These are necessary constraints, not additive deficits.
    forced=[]
    for r,ps in pools.items():
        relevant=[t for t in selected.values() if r=='COMMON' or r in t['owners']]
        for i,p in enumerate(ps):
            for d in DIMS:
                lower=(p['mandatory'][d] or 0)+sum(t[d] or 0 for t in relevant if t['earliest']==t['latest']==i)
                if p['capacity'][d] is not None and lower>p['capacity'][d]:
                    forced.append(dict(pool=r,period=i,dimension=d,known_required_lower=lower,capacity=p['capacity'][d],shortfall=lower-p['capacity'][d]))
        for d in DIMS:
            if all(p['capacity'][d] is not None for p in ps):
                cap=sum(p['capacity'][d] for p in ps);lower=sum(p['mandatory'][d] or 0 for p in ps)+sum(t[d] or 0 for t in relevant)
                if lower>cap:forced.append(dict(pool=r,period=None,dimension=d,known_required_lower=lower,capacity=cap,shortfall=lower-cap))
    if forced:return ret('INFEASIBLE','certified_resource_lower_bound_gap',deficits=forced,nodes=0,witness=None)
    for k,t in selected.items():
        for d in DIMS:
            if t[d] is None:missing.append(['task',k,d])
    used={r:[{d:0 for d in DIMS} for p in ps] for r,ps in pools.items()};assign={};visited=0;cut=False
    def visit(j):
        nonlocal visited,cut
        if j==len(order):return True
        k=order[j];t=selected[k];lo=max([t['earliest']]+[assign[p] for p in t['predecessors']])
        for i in range(lo,t['latest']+1):
            if visited>=limit:cut=True;return False
            visited+=1;owners=['COMMON']+t['owners']
            if any(remaining[r][i][d] is not None and used[r][i][d]+(t[d] or 0)>remaining[r][i][d] for r in owners for d in DIMS):continue
            assign[k]=i
            for r in owners:
                for d in DIMS:used[r][i][d]+=t[d] or 0
            if visit(j+1):return True
            for r in owners:
                for d in DIMS:used[r][i][d]-=t[d] or 0
            del assign[k]
            if cut:return False
        return False
    if not visit(0):return ret('UNKNOWN' if cut else 'INFEASIBLE','search_limit' if cut else 'joint_no_assignment_under_known_lower_bounds',nodes=visited,witness=None,missing=missing)
    witness=[dict(task=k,period=assign[k],owners=selected[k]['owners'],refs=selected[k]['refs'],label=selected[k]['label']) for k in order]
    out_usage=[]
    for r,ps in pools.items():
        for i,p in enumerate(ps):
            req={}
            for d in DIMS:
                members=[t for k,t in selected.items() if assign[k]==i and (r=='COMMON' or r in t['owners'])]
                basev=used[r][i][d]+(p['mandatory'][d] or 0)
                unk=p['mandatory'][d] is None or any(t[d] is None for t in members)
                req[d]=dict(capacity=p['capacity'][d],known_required_lower=basev,required=None if unk else basev,
                            remaining=None if unk or p['capacity'][d] is None else p['capacity'][d]-basev)
            out_usage.append(dict(pool=r,period=i,dimensions=req))
    return ret('UNKNOWN' if missing else 'FEASIBLE_UNDER_DECLARED_COMMON_AND_PLAN_CAPS','relaxed_witness_only' if missing else 'joint_assignment_witness',nodes=visited,
               witness=None if missing else witness,relaxed_assignment=witness if missing else None,usage=out_usage,missing=missing)

def compare(plans,confirmed,limit=LIMIT):
    compatible(plans);nodes,pm=compile_tasks(plans,confirmed)
    ids=[x['record'] for x in plans];rows=[]
    for n in range(1,len(ids)+1):
        for group in combinations(ids,n):rows.append(solve_group(nodes,pm,confirmed,group,limit))
    fits=[x['records'] for x in rows if x['status']=='FEASIBLE_UNDER_DECLARED_COMMON_AND_PLAN_CAPS']
    maximal=[r for r in fits if not any(set(r)<set(z) for z in fits)]
    whole=rows[-1];question=None
    if whole['status']=='UNKNOWN':
        if whole['reason']=='reported_completed_tasks_require_plan_reconciliation':
            question='是否先根据已报告完成的事项修订相关计划？'
        else:
            missing=whole.get('missing',[])
            if missing:
                m=missing[0]
                if m[0]=='task':question='请确认“'+nodes[m[1]]['label']+'”还需要多少'+('资金' if m[2]=='cash_minor' else '时间')+'？'
                else:
                    p=confirmed['periods'][m[1]];question='请确认'+('共同范围' if m[0]=='COMMON' else m[0])+'在'+p['start']+'至'+p['end']+'期间的'+('可用' if m[2]=='capacity' else '必留')+('资金' if m[3]=='cash_minor' else '时间')+'？'
    return norm(dict(status='JOINT_COMPARISON_ONLY',question=question,confirmed_hash=hashval(confirmed),rows=rows,maximal_feasible_groups=maximal,selected=None,
        nodes=nodes,common_pool_counted_once=True,shared_tasks_explicit_only=True,whole_calendar_proven=False,record_write=False,qualification='DECLARED_CONDITIONAL_CAPS_NOT_CURRENT_ACCOUNT_OR_RESERVATION; SEPARATE_RISK_PROFILES_NOT_COMPOSED'))
