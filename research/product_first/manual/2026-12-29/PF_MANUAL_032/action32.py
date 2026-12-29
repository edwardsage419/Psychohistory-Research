"""Explicit typed source and action state for a saved goal. Research-only adapter.
No fake native session/forecast, no new accounting solver, no external action.
"""
from copy import deepcopy
from datetime import datetime,timedelta,timezone
from product23 import need,norm,hashval,clock,port
from workspace24 import exact,aggregate,DIM
from goal25 import day
from decision_history import label
from portfolio import core_basis,mandatory_events,NEW_SCOPE
from dated_accounts import compile_problem
from settlement import registry,taskkey,terminal_tasks
from segments import status_item,bytask
from resource30 import envelope

TYPE='GOAL_CURRENT_STAGE32'
SOURCE_PREFIX='goal-action32:'
SCOPE='确认这是现有目标当前阶段的新事项，未执行且未另行承诺；明确账户与允许时段，仅生成本地预留审阅'
RESERVE='确认所列资金与时间只在本地研究账本预留，不付款、不预约、不执行外部行动'
FEEDBACK='确认按本次核对的本人累计任务完成状态保存目标报告，成果数值仍未知'
def canonical(record,task):return 'gt32:'+hashval([record,task])[:36]
def source_id(record,bundle):return SOURCE_PREFIX+hashval([record,bundle])[:36]
def latest_head(r):return r['reports'][-1]['digest'] if r['reports'] else 'GENESIS'
def minute(now):return now.astimezone(timezone.utc).replace(second=0,microsecond=0).isoformat()

def typed_sources(s,record=None):
    """Legacy integrity slot is a typed immutable source anchor, not a native-session forecast."""
    rows=[]
    for key,r in s.get('records',{}).items():
        if r.get('record_type')!=TYPE:continue
        vs=r['versions'];need(len(vs)==1 and not vs[0]['observations'],'typed_source_immutable')
        f=vs[0]['forecast'];need(f['type']==TYPE and hashval(f)==vs[0]['forecast_hash'] and key==source_id(f['record'],f['bundle']),'typed_source_integrity')
        if record is None or f['record']==record:rows.append((key,f,vs[0]['forecast_hash']))
    return sorted(rows)

def action_rows(s,record,r):
    p=port(s);log=p.get('segment_log',{'payments':{},'refunds':{},'work':{}});rg=registry(p);rows=[]
    for key,f,h in typed_sources(s,record):
        v=r['versions'][f['revision']-1];need(v['digest']==f['plan_digest'],'typed_source_plan_integrity')
        b=p['bundles'].get(f['bundle']);need(b and b['source_hashes']==[h] and b['selection']==[f['selection']],'typed_source_bundle_integrity')
        snap=b['source_snapshot'];ds=snap['descriptors']
        need(snap['digest']==hashval(ds) and len(ds)==1 and ds[0]['forecast_hash']==h and hashval(ds[0]['problem'])==f['problem_hash']
             and {k:ds[0][k] for k in f['selection']}==f['selection'],'typed_source_snapshot_integrity')
        held={x['task']:x for x in b['placements']} if b['status']=='HELD' else {}
        tasks=[]
        for t in f['tasks']:
            tid=t['ledger_task'];k=taskkey(f['bundle'],tid);it=rg['items'].get(k)
            actual=None;proof=None
            if it:
                status=status_item(it);actual=bytask(log,k)
                # First terminal COMPLETE remains the historical completion attestation; later monetary corrections need not erase it.
                if status=='COMPLETE':
                    v=next(x for x in it['versions'] if x['kind']=='COMPLETE')
                    proof=dict(bundle=f['bundle'],ledger_task=tid,task=t['task'],source_hash=h,terminal_version_hash=hashval(v),reported_at=v['reported_at'])
            elif tid in held:status='HELD'
            elif b['status']=='CANCELED':status='RELEASED_UNUSED'
            else:status='UNKNOWN'
            tasks.append(dict(task=t['task'],label=t['label'],ledger_task=tid,status=status,
                forecast=dict(cash_minor=t['cash_minor'],minutes=t['minutes']),remaining=held.get(tid),
                actual_reported=actual,completion_receipt=proof))
        rows.append(dict(bundle=f['bundle'],source=key,source_hash=h,revision=f['revision'],plan_digest=f['plan_digest'],status=b['status'],tasks=tasks))
    return norm(rows)

def action_summary(s,record,r):
    rows=action_rows(s,record,r);selected={k for p in r['versions'][-1]['body']['scenario']['paths'] if p['id'] in r['versions'][-1]['body']['chosen'] for k in p['tasks']}
    active=[x for row in rows for x in row['tasks'] if x['status'] in ('HELD','PARTIAL')]
    # An old terminal task must not be reactivated even if the current plan is an ordinary new revision.
    current_terminal=[x for row in rows for x in row['tasks'] if x['task'] in selected and x['status'] in ('COMPLETE','STOPPED','UNKNOWN')]
    return dict(rows=rows,active_count=len(active),terminal_current_count=len(current_terminal),
        complete_count=sum(x['status']=='COMPLETE' for row in rows for x in row['tasks']),
        active=bool(active),blocks_current_trial=bool(active or current_terminal),
        complete_tasks=sorted({x['task'] for x in current_terminal if x['status']=='COMPLETE'}),
        all_complete_tasks=sorted({x['task'] for row in rows for x in row['tasks'] if x['status']=='COMPLETE'}),
        stopped_or_unknown=sorted({x['task'] for x in current_terminal if x['status'] in ('STOPPED','UNKNOWN')}))

def draft_packet(s,g,record,r,stage,now):
    e=envelope(s,now);need(e['new_work_bound'] is not None,'fresh_consistent_actual_resource_required')
    f=stage['form'];p=stage['period'];zone=timezone(timedelta(minutes=stage['offset']))
    need(f['currency']==e['currency'] and stage['offset']==e['offset'],'goal_currency_or_timezone_scope_changed')
    need(all(f['capacity'][k] is not None and f['mandatory'][k]==0 for k in DIM),'extra_unlocated_obligations_require_separate_registration')
    ids=[x['id'] for x in f['items']]
    need(aggregate(f,ids)['status']=='FEASIBLE_FOR_LISTED_TOTALS','saved_stage_aggregate_not_feasible')
    need(all(x['minutes'] is not None and x['minutes']>0 and x['minutes']%15==0 and x['cash_minor'] is not None for x in f['items']),'known_positive_grid_tasks_required')
    need(not {canonical(record,x) for x in ids}&set(e['actual_task_identity_conflicts']),'existing_or_terminal_economic_identity')
    # Exact label collision is a conservative review trigger across typed and legacy task IDs.
    labels={x['label'] for x in f['items']}
    need(len(labels)==len(ids),'same_label_requires_identity_review')
    need(not labels&set(e['actual_task_identity_conflicts']),'known_task_label_collision')
    for _,old,_ in typed_sources(s):
        row=port(s)['bundles'].get(old['bundle'])
        if row and row['status']=='HELD':need(not labels&{x['label'] for x in old['tasks']},'possible_shared_existing_goal_task_requires_reconciliation')
    start=datetime.combine(day(p['start']),datetime.min.time(),tzinfo=zone);end=datetime.combine(day(p['end']),datetime.min.time(),tzinfo=zone)
    finish=min(end,clock(e['through']));need(start<=clock(e['as_of'])<finish,'stage_outside_observed_window')
    b=port(s)['basis'];v=r['versions'][-1]
    z=norm(dict(record=record,revision=v['body']['revision'],plan_digest=v['digest'],report_head=latest_head(r),stage=stage,generation=g,
        resource=e,accounts=sorted(b['accounts']),available=b['available'],occupied=b['occupied'],
        from_at=e['as_of'],through=finish.isoformat(),qualification='CURRENT_STAGE_ONLY_NO_FUTURE_CAPACITY_OR_EXECUTION'))
    return dict(status='GOAL_ACTION_DRAFT_ONLY',packet=z,packet_hash=hashval(z),question='请确认这些事项尚未执行或另行承诺，并选择账户和允许时段。',record_write=False)

def stage_source(s,z,mapping,action,now):
    need(action==SCOPE,'explicit_new_goal_stage_scope_required')
    e=z['resource'];b=port(s)['basis'];stage=z['stage'];f=stage['form'];ids={x['id']:x for x in f['items']}
    need(isinstance(mapping,dict) and set(mapping)==set(ids),'exact_current_task_mapping')
    taskdefs={};refs=[];selection_tasks={}
    for k,x in ids.items():
        a=mapping[k];exact(a,'account release deadline')
        need(a['account'] in b['accounts'],'unknown_account')
        start,finish=clock(a['release']),clock(a['deadline'])
        need(clock(z['from_at'])<=start<finish<=clock(z['through']) and start>now,'unstarted_window_within_observed_stage_required')
        taskdefs[k]=dict(account=a['account'],minor=x['cash_minor'],minutes=x['minutes'],release=start.isoformat(),deadline=finish.isoformat(),pay_at='START',scope='NEW_UNCOMMITTED_TASK')
        tid=canonical(z['record'],k);selection_tasks[k]=tid;refs.append(dict(task=k,ledger_task=tid,label=x['label'],cash_minor=x['cash_minor'],minutes=x['minutes']))
    # Frozen source carries the original reported resource restrictions and true local task graph.
    problem=core_basis(b);problem.update(tasks=taskdefs,dependencies=[[v,u] for u,v in stage['dependencies']]);compile_problem(problem)
    bundle='gb32:'+hashval([z['record'],z['plan_digest'],z['generation'],mapping])[:36];key=source_id(z['record'],bundle)
    selection=norm(dict(record=key,revision=1,tasks=selection_tasks,accounts={k:k for k in b['accounts']},events={k:k for k in mandatory_events(problem)},scope=NEW_SCOPE))
    fsrc=norm(dict(type=TYPE,record=z['record'],revision=z['revision'],plan_digest=z['plan_digest'],report_head=z['report_head'],bundle=bundle,
        source_hash=stage['form']['source_hash'],stage_hash=hashval(stage),basis_hash=e['basis_hash'],portfolio_hash=e['portfolio_hash'],generation=z['generation'],
        as_of=e['as_of'],through=z['through'],selection=selection,tasks=refs,taskdefs=taskdefs,dependencies=problem['dependencies'],problem_hash=hashval(problem),
        qualification='TYPED_GOAL_STAGE_SOURCE_NOT_NATIVE_SESSION_FORECAST'))
    return key,fsrc,problem

def source_problem(s,src):
    b=port(s)['basis'];need(hashval(b)==src['basis_hash'] and hashval(port(s))==src['portfolio_hash'],'typed_source_basis_changed')
    p=core_basis(b);p.update(tasks=src['taskdefs'],dependencies=src['dependencies']);compile_problem(p)
    need(hashval(p)==src['problem_hash'],'typed_source_problem_integrity')
    return p

SETTLE_SCOPE='确认所选任务的本次分段实际、新报告账户余额及完整观察窗口；没有未列明其他实际变动，仅生成本地核销审阅'
def settlement_packet(s,g,record,r,bundle,task,now):
    from gateway22 import check_recovery
    p=port(s);check_recovery(p);basis=p['basis'];before=clock(basis['as_of']);after=now.replace(second=0,microsecond=0)
    need(before<=after<clock(basis['through']) and (after-before).total_seconds()%900==0,'actual_report_cutoff_requires_current_observed_grid')
    rows=action_rows(s,record,r);row=next((x for x in rows if x['bundle']==bundle),None)
    need(row and row['status']=='HELD','active_selected_goal_bundle_required')
    x=next((v for v in row['tasks'] if v['task']==task),None)
    need(x and x['status'] in ('HELD','PARTIAL') and x['remaining'],'active_selected_goal_task_required')
    z=norm(dict(record=record,bundle=bundle,task=task,ledger_task=x['ledger_task'],source_hash=row['source_hash'],
        generation=g,basis_hash=hashval(basis),portfolio_hash=hashval(p),prior=len(p['basis_history']),
        before=basis['as_of'],cutoff=after.isoformat(),account=x['remaining']['account'],
        task_status=x['status'],forecast=x['forecast'],previous_reported=x['actual_reported'],remaining=x['remaining'],
        accounts={a:dict(previous_opening=v['opening'],reserve=v['reserve'],currency=v['currency']) for a,v in basis['accounts'].items()},
        qualification='REPORT_FACTS_NOT_FORECAST_OR_AUTOMATIC_BALANCE'))
    return dict(status='GOAL_ACTION_SETTLEMENT_DRAFT_ONLY',packet=z,packet_hash=hashval(z),
        question='请核对本次实际支付、工时、剩余事项及各账户报告余额；明确本窗口没有其他未列明变动。',record_write=False)

def settlement_request(s,z,packet_hash,report,action):
    from segments import PAID,WORK,PART,DONE,STOP,WINDOW
    from decision_history import integer
    need(action==SETTLE_SCOPE and hashval(z)==packet_hash,'explicit_complete_observed_window_required')
    exact(report,'payments work status remaining evidence accounts')
    need(report['status'] in ('PARTIAL','COMPLETE','STOPPED'),'explicit_task_status_required')
    label(report['evidence'])
    p=port(s);b=p['basis'];need(hashval(b)==z['basis_hash'] and hashval(p)==z['portfolio_hash'],'settlement_snapshot_changed')
    accounts=report['accounts'];need(isinstance(accounts,dict) and set(accounts)==set(b['accounts']),'explicit_report_all_accounts')
    sup={}
    for k,x in accounts.items():
        exact(x,'opening basis');integer(x['opening']);label(x['basis'])
        sup[k]=dict(opening=x['opening'],basis=x['basis'],reserve=b['accounts'][k]['reserve'],currency=b['currency'])
    need(isinstance(report['payments'],list) and isinstance(report['work'],list) and len(report['payments'])+len(report['work'])<=23,'bounded_actual_segments')
    pair=dict(bundle=z['bundle'],task=z['ledger_task']);cash=[];work=[]
    for x in report['payments']:
        exact(x,'receipt minor at evidence');cash.append(dict(kind='PAY',**pair,account=z['account'],scope=PAID,**x))
    for x in report['work']:
        exact(x,'segment start end evidence');work.append(dict(**pair,scope=WORK,**x))
    update=dict(**pair,status=report['status'],remaining=report['remaining'],evidence=report['evidence'],
                scope={'PARTIAL':PART,'COMPLETE':DONE,'STOPPED':STOP}[report['status']])
    return norm(dict(id='ga32-window:'+hashval([packet_hash,report])[:36],prior=z['prior'],as_of=z['cutoff'],scope=WINDOW,accounts=sup,cash=cash,work=work,updates=[update]))
