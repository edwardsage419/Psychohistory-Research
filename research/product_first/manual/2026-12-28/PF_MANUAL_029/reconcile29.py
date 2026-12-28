"""Reconcile remaining selected work against explicit current task-report evidence."""
from copy import deepcopy
from product23 import need,hashval,norm
from workspace24 import exact,val,draft
from goal25 import day,validate,solve,DIMS
from gateway22 import clock
ACTION='确认已完成事项证据、剩余工作及各期资源仅供重新试算'
SAVE='确认仅保存这一剩余计划修订及其完成证据谱系，不改变实际资源账本'
F='FEASIBLE_UNDER_DECLARED_PERIOD_CAPS'

def latest_task_reports(active):
    latest={}
    for row in active.values():
        b=row['body'];r=b['report']
        if r['completed_tasks'] is None:continue
        key=(b['revision'],r['goal'])
        if key not in latest or clock(latest[key]['body']['report']['observed_at'])<clock(r['observed_at']):
            latest[key]=row
    return latest

def original_catalog(b):
    sc=b['scenario'];chosen=[deepcopy(p) for p in sc['paths'] if p['id'] in b['chosen']]
    ids={k for p in chosen for k in p['tasks']}
    return dict(tasks=[deepcopy(t) for t in sc['tasks'] if t['id'] in ids],paths=chosen)

def evidence(r,b,active):
    old=b.get('reconciliation29') or {};catalog=old.get('catalog') or original_catalog(b)
    retired={x['task']:x for x in old.get('retired',[])}
    latest=latest_task_reports(active);current=b['revision'];anchor=old.get('identity_anchor_revision',current);candidates=[];conflicts=[];invalid=[]
    need(1<=anchor<=current,'invalid_catalog_identity_anchor')
    # Before the first residual revision, earlier ordinary versions are not treated as stable task identities.
    # Once catalog is frozen, later corrections to those catalog-bound versions must propagate.
    membership={}
    for rev in range(anchor,current+1):
        bs=r['versions'][rev-1]['body']
        for p in bs['scenario']['paths']:
            if p['id'] in bs['chosen']:
                for k in p['tasks']:membership.setdefault(k,set()).add((rev,p['goal']))
    for t in catalog['tasks']:
        k=t['id'];prev=retired.get(k);by_goal={}
        for rev,goal in sorted(membership.get(k,set())):
            row=latest.get((rev,goal))
            if row is None:continue
            oldrow=by_goal.get(goal)
            if oldrow is None or clock(oldrow['body']['report']['observed_at'])<clock(row['body']['report']['observed_at']):by_goal[goal]=row
        rows=[by_goal[i] for i in sorted(by_goal)];rev=max((x['body']['revision'] for x in rows),default=current)
        pos=[x for x in rows if k in x['body']['report']['completed_tasks']]
        neg=[x for x in rows if k not in x['body']['report']['completed_tasks']]
        proofs=[dict(id=x['body']['id'],digest=x['digest'],goal=x['body']['report']['goal'],observed_at=x['body']['report']['observed_at'],
                     source_revision=x['body']['revision'],source_plan_digest=r['versions'][x['body']['revision']-1]['digest']) for x in pos]
        if pos and neg:conflicts.append(dict(task=k,source_revision=rev,positive=proofs,negative=[x['digest'] for x in neg]))
        elif pos:candidates.append(dict(task=k,source_revision=rev,source_plan_digest=r['versions'][rev-1]['digest'],proofs=proofs))
        if prev:
            fresh=next((x for x in candidates if x['task']==k),None)
            if fresh!=prev:invalid.append(k)
    new=[x['task'] for x in candidates if x['task'] not in retired]
    return norm(dict(catalog=catalog,identity_anchor_revision=anchor,retired=list(retired.values()),candidates=candidates,conflicts=conflicts,invalid_retired=invalid,
                     newly_reported=new,requires_reconciliation=bool(invalid or conflicts or new)))

def make_packet(record,r,active,generation,as_of,turns):
    v=r['versions'][-1];b=v['body'];sc=b['scenario'];ev=evidence(r,b,active)
    keep=[deepcopy(p) for p in sc['periods'] if day(p['end'])>day(as_of)]
    need(keep and day(keep[0]['start'])<=day(as_of)<day(keep[0]['end']),'goal_period_elapsed_requires_new_goal')
    need(all(t['deadline'] in {p['id'] for p in keep} for t in sc['goals']),'goal_deadline_elapsed_requires_new_goal')
    # Every current capacity is newly confirmed remaining resource, never old totals minus planned effort.
    keep[0]['kind']='CURRENT_REPORTED';keep[0]['start']=as_of
    keep[0]['capacity']={d:None for d in DIMS};keep[0]['mandatory']={d:None for d in DIMS}
    for p in keep[1:]:p['kind']='FUTURE_ASSUMPTION'
    active_ids={p['id'] for p in keep};catalog=deepcopy(ev['catalog'])
    selected={c['task'] for c in ev['candidates']}
    # Tasks proposed for the residual graph. Original edges retained in catalog and can be restored.
    remaining=[];missing=[]
    for t in catalog['tasks']:
        if t['id'] in selected:continue
        a=deepcopy(t)
        if a['earliest'] not in active_ids:a['earliest']=keep[0]['id']
        if a['latest'] not in active_ids:a['latest']=None;missing.append(a['id'])
        a['predecessors']=[p for p in a['predecessors'] if p not in selected]
        remaining.append(a)
    paths=[]
    for p in catalog['paths']:
        z=deepcopy(p);z['tasks']=[k for k in p['tasks'] if k not in selected];z['expected_value']=None;paths.append(z)
    proposal=dict(scope=sc['scope'],as_of=as_of,timezone_offset_minutes=sc['timezone_offset_minutes'],currency=sc['currency'],periods=keep,
                  goals=sc['goals'],tasks=remaining,paths=paths)
    packet=norm(dict(record=record,plan_digest=v['digest'],prior=b['revision'],report_head=r['reports'][-1]['digest'] if r['reports'] else 'GENESIS',
                     generation=generation,source_hash=draft(turns)['source_hash'],catalog=catalog,evidence=ev,proposal=proposal,
                     expired_task_windows=missing,required_current_remaining_fields=[[keep[0]['id'],k,d] for k in ('capacity','mandatory') for d in DIMS]))
    return dict(status='RECONCILIATION_DRAFT_ONLY',packet=packet,packet_hash=hashval(packet),
                question='请确认已完成事项，并填写当前剩余可用资金、时间与必须保留的资源。',record_write=False)

def transform(packet,retire,patches,action):
    need(action==ACTION,'explicit_reconciliation_scope_required')
    ev=packet['evidence'];need(not ev['conflicts'],'conflicting_task_reports_require_correction')
    expected=sorted(x['task'] for x in ev['candidates'])
    need(isinstance(retire,list) and len(set(retire))==len(retire) and sorted(retire)==expected,'explicit_complete_evidence_selection_required')
    s=deepcopy(packet['proposal']);catalog=deepcopy(packet['catalog']);periods={p['id']:p for p in s['periods']};tasks={t['id']:t for t in s['tasks']};paths={p['id']:p for p in s['paths']}
    need(isinstance(patches,list) and len(patches)<=64,'bounded_reconciliation_patches');seen=set()
    for x in patches:
        exact(x,'field value');p=x['field'];need(isinstance(p,list) and len(p) in (3,4) and tuple(p) not in seen,'unique_reconciliation_field');seen.add(tuple(p));v=x['value']
        if len(p)==4 and p[0]=='periods' and p[1] in periods and p[2] in ('capacity','mandatory') and p[3] in DIMS:periods[p[1]][p[2]][p[3]]=val(v)
        elif len(p)==3 and p[0]=='tasks' and p[1] in tasks:
            if p[2] in DIMS:tasks[p[1]][p[2]]=val(v)
            elif p[2] in ('earliest','latest'):need(v in periods,'explicit_current_or_future_period');tasks[p[1]][p[2]]=v
            else:raise ValueError('unsupported_task_patch')
        elif len(p)==3 and p[0]=='paths' and p[1] in paths and p[2]=='expected_value':paths[p[1]]['expected_value']=val(v)
        else:raise ValueError('unsupported_reconciliation_patch')
    # Expired task deadline requires explicit replacement; no silently moving overdue work.
    need(all(t['latest'] is not None for t in s['tasks']),'expired_task_window_requires_explicit_revision')
    validate(s)
    chosen=[p['id'] for p in s['paths']];result=solve(s,chosen)
    # Update only evidence-independent planning values; full graph and paths kept in the catalog for restoration.
    for t in catalog['tasks']:
        if t['id'] in tasks:
            a=tasks[t['id']]
            for k in ('cash_minor','minutes','earliest','latest'):t[k]=a[k]
    lineage=norm(dict(schema='reconciliation29-v1',source_plan_digest=packet['plan_digest'],source_report_head=packet['report_head'],
                       catalog=catalog,identity_anchor_revision=ev['identity_anchor_revision'],retired=ev['candidates'],restored=[k for k in ev['invalid_retired'] if k not in retire],reconfirmed=[k for k in ev['invalid_retired'] if k in retire],current_resources_redeclared=True,
                       actual_ledger_delta=None,forecast_from_completion=False))
    return norm(dict(status='RECONCILIATION_COMPARISON_ONLY',scenario=s,chosen=chosen,projection=result,lineage=lineage,record_write=False,
                      qualification='REMAINING_WORK_CONDITIONAL_NOT_LEDGER_RECONCILIATION'))
