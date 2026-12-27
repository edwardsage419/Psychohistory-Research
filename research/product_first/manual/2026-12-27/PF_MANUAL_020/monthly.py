"""PF20 independent monthly allowance, rolling short calendar, and protected future commitments.
Research only; no real payment/calendar/action. Legacy PF19 stays on its own protocol.
"""
from kernel20 import *
from datetime import timezone,datetime
MONTH_SCOPE='CONFIRMED_INDEPENDENT_CALENDAR_MONTH_TASK_CAPS'
SHIFT_SCOPE='CONFIRMED_COMPLETE_WINDOW_SAME_MONTH_NO_CAP_RESET'
MONTH_CLOSE_SCOPE='CONFIRMED_COMPLETE_MONTH_BOUNDARY_NEW_INDEPENDENT_CAPS'
LONG_SCOPE='CONFIRMED_REVISABLE_LONG_TASK_WINDOW_NO_EXTERNAL_HARD_DEADLINE_OR_FIXED_APPOINTMENT'
MONTH_OPEN='确认独立整月上限和首个短排程视窗，仅建立本地研究记录'
WINDOW_SHIFT='确认实际与未完承诺，以同一月预算和新日程视窗重算'
MONTH_CLOSE='确认本月完整核销和下月独立上限及承诺结转'
LONG_POLICY='DECLARED_LONG_WINDOW_CURRENT_OBSERVED_CALENDAR_ONLY'
LEGACY_TIME_LIMIT=10080

def calendar_month(b):
    exact(b,'id scope start end offset_minutes cash_cap time_cap')
    label(b['id']);need(b['scope']==MONTH_SCOPE,'explicit_month_scope')
    integer(b['offset_minutes']+720,0,1560);need(type(b['offset_minutes'])is int and b['offset_minutes']%15==0,'fixed_offset_grid')
    tz=timezone(timedelta(minutes=b['offset_minutes']));a=clock(b['start']).astimezone(tz);z=clock(b['end']).astimezone(tz)
    need(a.day==1 and a.hour==0 and a.minute==0,'month_must_start_local_midnight')
    ny,nm=(a.year+1,1) if a.month==12 else (a.year,a.month+1)
    need(z==datetime(ny,nm,1,tzinfo=tz),'month_end_must_be_next_local_first')
    integer(b['cash_cap']);integer(b['time_cap'],0,int((z-a).total_seconds()/60))
    return clock(b['start']),clock(b['end'])

def new_basis(inp,caps):
    exact(inp,'id scope cap_scope as_of through step currency calendar accounts available occupied holds due receipts transfers')
    b=deepcopy(inp);b.update(cash_cap=max(0,caps['cash_remaining']),time_cap=min(LEGACY_TIME_LIMIT,max(0,caps['time_remaining'])))
    basis_check(b);return b

def budget_nominal(b):return dict(cash_remaining=b['cash_cap'],time_remaining=b['time_cap'])
def month_active(p):return 'current_budget20' in p
def anchor20(p):return p['current_budget20']['anchor']
def used20(p):
    return {b['id'] for b in p['basis_history']}|{r['body']['closing_id'] for r in p.get('window_rolls20',[])}|{r['body']['closing_id'] for r in p.get('budget_closures20',[])}

def check20(p):
    """Journal already verifies state; additionally close-chain, opening anchor and rolling links."""
    need(month_active(p) and not p.get('current_period19'),'independent_month_mode_required')
    prior='GENESIS';closed=p.get('budget_closures20',[]);prior_next=None;prior_end=None;prior_offset=None;ids=set()
    anchor_hashes=set()
    for r in closed:
        b=r['body'];need(r['digest']==hashval(b) and b['prior_close']==prior and b['anchor_hash']==hashval(b['anchor']),'month_close_chain_integrity')
        bu=b['anchor']['budget'];begin,end=calendar_month(bu)
        need(bu['id'] not in ids and (prior_next is None or (b['anchor_hash']==prior_next and begin==prior_end and bu['offset_minutes']==prior_offset)),'month_sequence_integrity')
        ids.add(bu['id']);prior_next=b['next_anchor_hash'];prior_end=end;prior_offset=bu['offset_minutes']
        anchor_hashes.add(b['anchor_hash']);prior=r['digest']
    cur=p['current_budget20'];a=cur['anchor'];need(cur['anchor_hash']==hashval(a) and cur['prior_close']==prior,'month_anchor_integrity')
    anchor_hashes.add(cur['anchor_hash'])
    begin,end=calendar_month(a['budget']);basis=p['basis'];epoch=registry(p)['epoch']
    need(a['budget']['id'] not in ids and (prior_end is None or (begin==prior_end and a['budget']['offset_minutes']==prior_offset)),'current_month_sequence_integrity')
    hist=p['basis_history'];need(hist and hashval(hist[-1])==hashval(basis) and len({b['id'] for b in hist})==len(hist) and all(clock(u['as_of'])<=clock(v['as_of']) for u,v in zip(hist,hist[1:])),'basis_history_integrity')
    need(any(hashval(b)==a['opening_basis_hash'] and clock(b['as_of'])==begin for b in hist) and begin<=clock(basis['as_of'])<clock(basis['through'])<=end and clock(epoch['through'])==clock(basis['through']) and epoch['basis']==a['budget']['id'],'month_calendar_separation_integrity')
    need(not closed or closed[-1]['body']['next_anchor_hash']==cur['anchor_hash'],'month_anchor_not_linked_to_close')
    historical={hashval(b):i for i,b in enumerate(hist)};roll='GENESIS'
    for r in p.get('window_rolls20',[]):
        b=r['body'];need(r['digest']==hashval(b) and b['prior_roll']==roll and b['anchor_hash'] in anchor_hashes and b['old_basis_hash'] in historical and b['new_basis_hash'] in historical,'horizon_roll_chain_integrity')
        need(historical[b['new_basis_hash']]==historical[b['old_basis_hash']]+1,'horizon_roll_basis_sequence')
        roll=r['digest']
    return prior,roll

def caps20(s,cutoff=None):
    p=port(s);check20(p);a=anchor20(p);b=a['budget'];begin,end=calendar_month(b)
    upper=cutoff if cutoff is not None else clock(p['basis']['as_of']);need(begin<=upper<=end,'month_actual_cutoff')
    l=p['segment_log'];gross=own=older=mins=0
    for v in l['payments'].values():
        if begin<clock(v['paid_at'])<=upper:gross+=v['versions'][-1]['minor']
    for v in l['refunds'].values():
        if begin<clock(v['at'])<=upper:
            t=clock(l['payments'][v['ref_payment']]['paid_at'])
            if t<=begin:older+=v['minor']
            else:own+=v['minor']
    for v in l['work'].values():
        if begin<=clock(v['start'])<clock(v['end'])<=upper:mins+=v['minutes']
    spent=gross-own;raw=cap_result(registry(p))
    caps=dict(cash_spent=spent,time_spent=mins,cash_remaining=b['cash_cap']-spent,time_remaining=b['time_cap']-mins)
    need(spent>=0 and raw['cash_spent']==a['lifetime_cash_at_start']+spent-older and raw['time_spent']==a['lifetime_minutes_at_start']+mins and raw['cash_remaining']==caps['cash_remaining'] and raw['time_remaining']==caps['time_remaining'],'monthly_caps_do_not_reconcile_with_lifetime')
    return dict(caps=caps,lifetime=dict(cash=raw['cash_spent'],minutes=raw['time_spent']),prior_payment_refunds=older,budget=deepcopy(b))

def install_anchor(p,b,basis,lifetime,prior):
    a=dict(budget=deepcopy(b),opening_basis_hash=hashval(basis),lifetime_cash_at_start=lifetime['cash'],lifetime_minutes_at_start=lifetime['minutes'])
    p['current_budget20']=dict(anchor=a,anchor_hash=hashval(a),prior_close=prior)
    p['reconciliation']['epoch']=dict(basis=b['id'],cash_cap=b['cash_cap']+lifetime['cash'],time_cap=b['time_cap']+lifetime['minutes'],through=basis['through'])
    return a

def initialize_month(s,req,now):
    exact(req,'budget window');b=req['budget'];begin,end=calendar_month(b)
    need(port(s)['basis'] is None and not port(s)['bundles'] and not month_active(port(s)),'fresh_month_requires_new_resource_journal')
    basis=new_basis(req['window'],budget_nominal(b))
    need(clock(basis['as_of'])==begin==now.replace(second=0,microsecond=0) and clock(basis['through'])<=end,'first_month_window_at_calendar_beginning')
    s=deepcopy(s);p=s.setdefault('portfolio',empty());p['basis']=basis;p['basis_history']=[deepcopy(basis)]
    p['reconciliation']=registry(p);log_init(p);install_anchor(p,b,basis,dict(cash=0,minutes=0),'GENESIS')
    return norm(s),norm(dict(basis=basis,resources=remaining20(s)))

def prepare20(s,req):
    p=port(s);summary=caps20(s);need(req['id'] not in used20(p),'historical_window_identity_reused')
    start=clock(anchor20(p)['budget']['start']);l=p['segment_log'];older=0
    for e in req['cash']:
        if e.get('kind')=='CORRECT_PAYMENT':
            root=l['payments'].get(e['receipt']);need(root and clock(root['paid_at'])>start,'closed_month_correction_requires_restatement')
        if e.get('kind')=='REFUND':
            root=l['payments'].get(e['ref_payment'])
            if root and clock(root['paid_at'])<=start:integer(e['minor'],1);older+=e['minor']
    registry(p)['epoch']['cash_cap']-=older

def stored_sources(s):
    p=port(s);snaps={b:r['source_snapshot'] for b,r in p['bundles'].items() if r['status']=='HELD' and 'source_snapshot' in r}
    need(set(snaps)=={v['bundle'] for v in active(s).values()},'monthly_active_source_not_captured')
    return snaps

def edge_set20(s,snaps):
    rules,edges=edge_set(s,snaps);b=port(s)['basis']
    for k,v in rules.items():
        r=amended_source(s,k,snaps[pair(k)[0]])
        if r:
            w=deepcopy(r['window'])
            if r.get('calendar_policy')==LONG_POLICY:
                # User authorizes the long deadline, never invents future availability.
                w.update(available=deepcopy(b['available']),occupied=deepcopy(b['occupied']))
            v['windows']=[w]
    return rules,edges

def temporal_bounds20(acts,rules,edges,now,state_fn):
    """Necessary earliest-finish bounds for the whole dependency graph, ignoring future availability.
    A passing bound is not a complete schedule; a failing one is a proof under current deadlines.
    """
    data={};bad={};pending=set(acts);linked={k:{a for a,z in edges if z==k and a in acts} for k in acts}
    while pending:
        ready=sorted(k for k in pending if not linked[k]&pending)
        if not ready:
            for k in pending:bad[k]='dependency_cycle'
            break
        for k in ready:
            x=acts[k]['placement'];ws=rules[k]['windows']
            start=max([now,*[clock(v['release']) for v in ws],*[clock(data[a]['earliest_end']) for a in linked[k] if a in data]])
            end=start+timedelta(minutes=x['minutes']);deadline=min(clock(v['deadline']) for v in ws)
            data[k]=dict(earliest_start=utcstamp(start),earliest_end=utcstamp(end),deadline=utcstamp(deadline))
            if any(z==k and a not in acts and state_fn(a)!='COMPLETE' for a,z in edges):bad[k]='predecessor_completion_unproven'
            elif any(a in bad for a in linked[k]):bad[k]='predecessor_window_bound_failed'
            elif end>deadline:bad[k]='earliest_finish_after_deadline'
            pending.remove(k)
    return data,bad

def split_tasks(s,snaps=None):
    """Future-only = explicit long window releases at/after current horizon.
    An unknown, expired, conflicted or due-in-window commitment is not parked.
    """
    p=port(s);snaps=stored_sources(s) if snaps is None else snaps;acts=active(s);rules,edges=edge_set20(s,snaps);future=set();scheduled=set();unresolved=set()
    for k,v in acts.items():
        x=v['placement']
        if x.get('schedule_status')!='UNSCHEDULED':
            scheduled.add(k);continue
        w=amended_source(s,k,snaps[v['bundle']])
        if w and w.get('calendar_policy')==LONG_POLICY and clock(w['window']['release'])>=clock(p['basis']['through']):
            future.add(k)
        else:unresolved.add(k)
    # Active known predecessor may remain outstanding; stopped/unknown or historical contradiction blocks proof.
    for a,z in edges:
        if z in future and ((a not in acts and state_of(s,a)!='COMPLETE') or (a in acts and work_exists(s,z))):
            future.remove(z);unresolved.add(z)
    # Check all live dependency cycles, including future-only tasks. Never label a cycle as safely parked.
    live_edges=[(a,z) for a,z in edges if a in acts and z in acts];left=set(acts)
    while left:
        heads={k for k in left if not any(z==k and a in left for a,z in live_edges)}
        if not heads:
            bad=left&future;future-=bad;unresolved|=bad;break
        left-=heads
    _,bad=temporal_bounds20(acts,rules,edges,clock(p['basis']['as_of']),lambda k:state_of(s,k))
    unresolved|=set(bad)&future;future-=set(bad)
    return acts,rules,edges,scheduled,future,unresolved

def remaining20(s):
    r=remaining17(s);r.update(caps20(s));p=port(s)
    need(p['basis']['cash_cap']==max(0,r['caps']['cash_remaining']) and p['basis']['time_cap']==min(LEGACY_TIME_LIMIT,max(0,r['caps']['time_remaining'])),'local_projection_cap_mismatch')
    acts,rules,edges,scheduled,future,unresolved=split_tasks(s)
    bounds,fail=temporal_bounds20(acts,rules,edges,clock(p['basis']['as_of']),lambda k:state_of(s,k))
    r['temporal_bound_conflicts']=[dict(task=pair(k),reason=v,bound=bounds.get(k)) for k,v in sorted(fail.items())]
    # Source and dependency proof for the current scheduled portion, not a promise about the entire month.
    c=basis_check(p['basis']);bad=[]
    for k in scheduled:
        x=acts[k]['placement']
        if slot(c,x) not in permitted(rules[k],c,x):bad.append(k)
    for a,z in edges:
        if z in scheduled:
            if a in acts:
                if a not in scheduled or clock(acts[a]['placement']['end'])>clock(acts[z]['placement']['start']) or work_exists(s,z):bad.append(z)
            elif state_of(s,a)!='COMPLETE':bad.append(z)
    r['future_commitments']=[dict(task=pair(k),account=acts[k]['placement']['account'],minor=acts[k]['placement']['minor'],minutes=acts[k]['placement']['minutes'],release=amended_source(s,k,stored_sources(s)[acts[k]['bundle']])['window']['release']) for k in sorted(future)]
    r['unresolved_current']=[pair(k) for k in sorted(unresolved|set(bad)|set(fail))]
    r['reserved']=dict(cash=sum(v['placement']['minor'] for v in acts.values()),time=sum(v['placement']['minutes'] for v in acts.values()))
    r['uncommitted_cap']=dict(cash=r['caps']['cash_remaining']-r['reserved']['cash'],time=r['caps']['time_remaining']-r['reserved']['time'])
    r['calendar_window']=dict(as_of=p['basis']['as_of'],through=p['basis']['through'])
    r['whole_month_schedule_proven']=False
    # Prior remaining17 cash margin is explicit per account. No external pending credits.
    enough=not any(r['gaps'].values()) and not r['calendar_conflicts'] and all(v>=0 for v in r['account_margin'].values())
    if r['unresolved_current']:r['status']='REPLAN_REQUIRED'
    elif not enough:r['status']='OVERCOMMITTED'
    else:r['status']='CONSISTENT_WITH_FUTURE_COMMITMENTS' if future else 'CONSISTENT'
    return norm(r)

def carry20(s,carry,basis,snaps):
    p=port(s);acts=active(s);need(isinstance(carry,list) and len(carry)==len(acts)<=MAX_TASKS,'exact_active_carry_coverage')
    rules,_=edge_set20(s,snaps);seen=set();changes=[];now=clock(basis['as_of'])
    for e in carry:
        exact(e,'task scope account minor minutes window');k=ref_key(e['task'])
        need(k in acts and k not in seen and e['scope']==CARRY_SCOPE,'explicit_unique_carry_identity');seen.add(k)
        x=acts[k]['placement'];need(type(e['minor'])is int and type(e['minutes'])is int and all(e[f]==x[f] for f in ('account','minor','minutes')),'carry_amount_or_time_changed')
        snap=snaps[acts[k]['bundle']];need(k in rules,'source_coverage')
        w=e['window']
        if w is not None:
            exact(w,'release deadline scope evidence');need(w['scope']==LONG_SCOPE,'explicit_revisable_long_window_required');label(w['evidence'])
            a,z=clock(w['release']),clock(w['deadline'])
            need(now<=a<z<=now+timedelta(days=366) and (a-now).total_seconds()%900==0 and (z-now).total_seconds()%900==0,'long_window_outside_bound_or_grid')
            hist=p.setdefault('period_windows',{}).setdefault(k,[])
            body=dict(task=e['task'],prior=hist[-1]['digest'] if hist else 'GENESIS',source_digest=snap['digest'],period_basis=basis['id'],evidence=w['evidence'],scope=w['scope'],calendar_policy=LONG_POLICY,window=dict(release=utcstamp(a),deadline=utcstamp(z),available=[],occupied=[]))
            row=dict(body=body,digest=hashval(body));hist.append(row);changes.append(row)
            # Explicit new window may invalidate prior placement. Invalidation follows shared postcheck.
        p['bundles'][acts[k]['bundle']].setdefault('source_snapshot',deepcopy(snap))
    need(seen==set(acts),'unreported_active_remainder')
    return changes

def run20(s,req,now,*,closing=False,retain_future=False,external=None):
    w,orig=envelopes(s);prepare20(w,req)
    fn=None if external is None else lambda st,b,a,z,cash,settled:external_apply(st,b,a,z,cash,settled,external)
    f,r=segment20(w,req,now,closing=closing,retain_future=retain_future,external_fn=fn);restore(f,orig)
    a,c=audit_actual(s,f)
    if closing:
        r.update(caps20(f,now.replace(second=0,microsecond=0)));return f,dict(r,actual_dependency_alerts=a,actual_calendar_alerts=c)
    p=port(f)
    if external is not None:
        h=hashval(dict(core=req,external=external));p['segment_log']['windows'][-1].update(external=deepcopy(external),combined_request_hash=h)
        registry(p)['windows'][-1].update(combined_request_hash=h,kind='SEGMENTS20_EXTERNAL')
    invalid=invalidate_kernel(f,now,edge_resolver=edge_set20);status=remaining20(f)
    return norm(f),norm(dict(r,**status,invalidated_schedules=invalid,actual_dependency_alerts=a,actual_calendar_alerts=c))

def verify_new_external(p,remaining,b):
    ids=historical_external(p)|set(ext_rows(p)['receipts'])|set(registry(p)['receipts'])
    for cat,vals in remaining.items():
        old={x['id']:x for x in vals};n={x['id']:x for x in b[cat]}
        need(set(old)<=set(n) and all(norm(n[k])==norm(v) for k,v in old.items()),'unsettled_external_obligation_or_receipt_dropped_or_changed')
        need(not (set(n)-set(old))&ids,'historical_external_identity_reuse')

def shift20(s,req,now,snaps,*,month_close=False):
    exact(req,'scope closing external next_window carry next_budget' if month_close else 'scope closing external next_window carry')
    need(req['scope']==(MONTH_CLOSE_SCOPE if month_close else SHIFT_SCOPE),'explicit_shift_scope_required')
    p=port(s);prior,prior_roll=check20(p);old=p['basis'];anchor=anchor20(p);a,end=calendar_month(anchor['budget']);cut=clock(req['closing']['as_of'])
    need(cut==now.replace(second=0,microsecond=0) and clock(old['as_of'])<cut<=clock(old['through']),'rolling_cutoff_must_be_observed_without_gap')
    need((cut==end==clock(old['through'])) if month_close else cut<end,'only_calendar_boundary_can_reset_month_caps')
    nb=req.get('next_budget')
    if month_close:
        new_start,new_end=calendar_month(nb);need(new_start==end and nb['offset_minutes']==anchor['budget']['offset_minutes'],'adjacent_month_same_offset_required')
        ids={anchor['budget']['id']}|{r['body']['anchor']['budget']['id'] for r in p.get('budget_closures20',[])}
        need(nb['id'] not in ids,'budget_identity_reuse')
    else:new_end=end
    f,r=run20(s,req['closing'],now,closing=True,retain_future=not month_close,external=req['external']);fp=port(f);reg=registry(fp)
    b=new_basis(req['next_window'],budget_nominal(nb) if month_close else r['caps'])
    need(clock(b['as_of'])==cut and cut<clock(b['through'])<=new_end and (month_close or clock(b['through'])>=clock(old['through'])),'next_horizon_must_cover_remaining_and_not_cross_budget')
    need(b['id']!=req['closing']['id'] and b['id'] not in used20(p),'basis_identity_reused')
    need(b['accounts']==req['closing']['accounts'] and set(b['accounts'])==set(old['accounts']) and b['currency']==old['currency'] and b['calendar']==old['calendar'] and all(b['accounts'][k]['reserve']==old['accounts'][k]['reserve'] for k in old['accounts']),'same_reported_cash_and_resource_identity')
    c=basis_check(b);need(blocked_set(old['occupied'],c['begin'],c['step'],c['n'])<=blocked_set(b['occupied'],c['begin'],c['step'],c['n']),'fixed_external_calendar_obligation_dropped')
    verify_new_external(fp,r['remaining_external']['remaining'],b)
    snaps={k:v for k,v in snaps.items() if fp['bundles'][k]['status']=='HELD'}
    need(set(snaps)=={v['bundle'] for v in active(f).values()},'carry_source_coverage')
    amendments=carry20(f,req['carry'],b,snaps)
    fp['basis']=b;fp['basis_history'].append(deepcopy(b))
    if month_close:
        lifetime=r['lifetime'];new_a=dict(budget=deepcopy(nb),opening_basis_hash=hashval(b),lifetime_cash_at_start=lifetime['cash'],lifetime_minutes_at_start=lifetime['minutes'])
        body=dict(closing_id=req['closing']['id'],prior_close=prior,anchor=deepcopy(anchor),anchor_hash=hashval(anchor),next_anchor_hash=hashval(new_a),boundary=utcstamp(cut),caps=r['caps'],lifetime=lifetime,prior_payment_refunds=r['prior_payment_refunds'],old_basis_hash=hashval(old),new_basis_hash=hashval(b),closing_accounts=deepcopy(b['accounts']),remaining_external=r['remaining_external']['remaining'],remaining_tasks=deepcopy(req['carry']),request_hash=hashval(req),new_window_digests=[x['digest'] for x in amendments])
        row=dict(body=body,digest=hashval(body));fp.setdefault('budget_closures20',[]).append(row);install_anchor(fp,nb,b,lifetime,row['digest'])
    else:
        # Keep full-month nominal cap and lifetime offset; only the operational horizon changes.
        reg['epoch']['through']=b['through'];row=None
    invalid=invalidate_kernel(f,now,edge_resolver=edge_set20)
    status=remaining20(f)
    # Record exact horizon transition; same-budget rolls are not month closures.
    if not month_close:
        body=dict(closing_id=req['closing']['id'],prior_roll=prior_roll,anchor_hash=hashval(anchor),cutoff=utcstamp(cut),old_basis_hash=hashval(old),new_basis_hash=hashval(b),monthly_caps=r['caps'],lifetime=r['lifetime'],carry=deepcopy(req['carry']),invalidated=invalid,request_hash=hashval(req),new_window_digests=[x['digest'] for x in amendments])
        row=dict(body=body,digest=hashval(body));fp.setdefault('window_rolls20',[]).append(row)
    kind='MONTH_CLOSE20' if month_close else 'WINDOW_SHIFT20';h=hashval(req)
    fp['segment_log']['windows'].append(dict(kind=kind,request_hash=h,request=deepcopy(req['closing']),external=deepcopy(req['external']),old_basis_hash=hashval(old),basis_hash=hashval(b),transition_digest=row['digest']))
    reg['windows'].append(dict(kind=kind,request_hash=h,basis_hash=hashval(b),transition_digest=row['digest'],caps=r['caps']))
    check20(fp)
    return norm(f),norm(dict(transition=row,kind=kind,closing_actual=r,new_basis=b,resources=status,window_revisions=amendments,invalidated_schedules=invalid,qualification='SYNTHETIC_SCOPE_ONLY_NO_FUTURE_AVAILABILITY_ASSUMED'))

def replan20(s,req,now,snaps,*,limit=NODE_LIMIT):
    p=port(s);b=p['basis'];check20(p);need(clock(b['as_of'])==now.replace(second=0,microsecond=0),'fresh_basis_required')
    exact(req,'id scope movable links source');label(req['id']);need(req['scope']==FLEX,'explicit_time_flexibility_required')
    need(req['id'] not in {v['id'] for v in p.get('replans',[])},'replan_identity_already_used')
    need(isinstance(req['movable'],list) and isinstance(req['links'],list) and len(req['links'])<=12,'replan_fields')
    acts,rules,edges,scheduled,future,unresolved=split_tasks(s,snaps);current=set(acts)-future
    need(1<=len(acts)<=MAX_TASKS,'active_task_limit')
    move=[ref_key(x) for x in req['movable']];need(move and len(move)==len(set(move)) and set(move)<=current,'explicit_current_window_movable_tasks')
    added=[]
    for e in req['links']:
        need(isinstance(e,list) and len(e)==2,'dependency_pair');a,z=map(ref_key,e)
        need(a!=z and z in acts and state_of(s,a) in ('ACTIVE','COMPLETE'),'new_link_requires_known_predecessor_active_successor');added.append((a,z))
    need(len(set(added))==len(added),'duplicate_links');edges|=set(added);need(len(edges)<=32,'dependency_limit')
    active_edges=[]
    for a,z in sorted(edges):
        if z not in acts:continue
        if a in acts:
            need(not work_exists(s,z),'successor_already_worked_with_unfinished_predecessor')
            active_edges.append((a,z))
        else:need(state_of(s,a)=='COMPLETE','predecessor_not_reported_complete')
    # Check the full live graph even when part of it lies beyond this calendar.
    left=set(acts)
    while left:
        heads={k for k in left if not any(z==k and a in left for a,z in active_edges)}
        if not heads:return None,dict(status='INFEASIBLE',reason='dependency_cycle',optimal=True)
        left-=heads
    need(not any(a in future and z in current for a,z in active_edges),'predecessor_outside_current_window')
    for k in current:
        x=acts[k]['placement'];need(x['minutes']>0 and x['minutes']%15==0,'non_grid_remainder')
        if k in unresolved:need(k in move,'unscheduled_current_task_not_selected')
        else:need(clock(x['start'])>=now,'elapsed_task_requires_reconciliation')
    c=basis_check(b);caps=caps20(s)['caps'];cash=cash_prefix(c,c['fixed']+[(0,v['placement']['account'],-v['placement']['minor'],'replan:'+k,'hold') for k,v in acts.items()])
    gaps=dict(cash=max(0,sum(v['placement']['minor'] for v in acts.values())-caps['cash_remaining']),time=max(0,sum(v['placement']['minutes'] for v in acts.values())-caps['time_remaining']))
    base=dict(caps=caps,gaps=gaps,account_margin=cash['minimum_margin'],parked=[pair(k) for k in sorted(future)])
    if any(gaps.values()) or not cash['pass_']:return None,dict(status='INFEASIBLE',reason='all_monthly_commitments_shortfall',**base)
    dom={};lens={};old={}
    for k in current:
        x=acts[k]['placement'];allowed=permitted(rules[k],c,x);lens[k]=x['minutes']//15;prior=None if x.get('schedule_status')=='UNSCHEDULED' else slot(c,x);old[k]=prior
        dom[k]=allowed if k in move else [prior] if prior in allowed else []
    solved=solve_domains(dom,lens,old,set(move),[(a,z) for a,z in active_edges if a in current and z in current],limit)
    if solved['status']!='FEASIBLE':return None,norm(dict(**solved,**base))
    f=deepcopy(s);fp=port(f);placements=[];changes=[]
    for k in sorted(current):
        bid,tid=pair(k);row=fp['bundles'][bid];x=acts[k]['placement'];i=solved['placements'][k];y=dict(x,start=utcstamp(c['begin']+timedelta(minutes=i*15)),end=utcstamp(c['begin']+timedelta(minutes=(i+lens[k])*15)),schedule_status='SCHEDULED')
        row.setdefault('original_placements',deepcopy(row['placements']))
        if k in move:
            row.setdefault('replan_witness',{})[tid]=deepcopy(y);row['placements']=[y if v['task']==tid else v for v in row['placements']]
        placements.append(dict(bundle=bid,**y))
        if old[k]!=i:changes.append(dict(task=pair(k),before=None if old[k] is None else [x['start'],x['end']],after=[y['start'],y['end']]))
    fp['replan_links']=[list(e) for e in sorted(set(tuple(v) for v in p.get('replan_links',[]))|set(added))]
    fp.setdefault('replans',[]).append(dict(id=req['id'],request_hash=hashval(req),basis_hash=hashval(b),changes=changes,links=deepcopy(fp['replan_links']),objective=solved['objective'],optimal=solved['optimal']))
    check=remaining20(f);need(check['status'] in ('CONSISTENT','CONSISTENT_WITH_FUTURE_COMMITMENTS'),'rolling_joint_witness_postcheck')
    return norm(f),norm(dict(**{k:v for k,v in solved.items() if k!='placements'},**base,placements=placements,changes=changes,whole_month_schedule_proven=False))

def admission_names20(s,selection):
    mapped={v for e in selection for v in e['tasks'].values()}
    need(not mapped&{x['task'] for x in held(s)},'active_shared_task_requires_reconciliation')
    need(len(active(s))+len(mapped)<=MAX_TASKS,'rolling_active_task_limit')
    return mapped

def local_projection(s):
    """Separate future-only amounts/capacity from calendar. Existing real source IDs stay in real state."""
    p=port(s);r=remaining20(s);need(r['status'] in ('CONSISTENT','CONSISTENT_WITH_FUTURE_COMMITMENTS'),'current_obligations_unresolved')
    acts,_,_,scheduled,future,_=split_tasks(s);virtual=deepcopy(p['basis']);reserved_cash=reserved_time=0
    for k in sorted(future):
        x=acts[k]['placement'];reserved_cash+=x['minor'];reserved_time+=x['minutes'];virtual['holds'].append(dict(id='pf20future:'+hashval(k)[:24],account=x['account'],minor=x['minor'],scope='UNREFLECTED_EXISTING_HOLD'))
    virtual.update(cash_cap=max(0,r['caps']['cash_remaining']-reserved_cash),time_cap=min(LEGACY_TIME_LIMIT,max(0,r['caps']['time_remaining']-reserved_time)))
    basis_check(virtual)
    return virtual,[acts[k]['placement'] for k in sorted(scheduled)],future,r

class MonthlyHistory(PeriodHistory):
    def guard(self,s):
        if not month_active(port(s)):return super().guard(s)
        r=remaining20(s);need(r['status'] in ('CONSISTENT','CONSISTENT_WITH_FUTURE_COMMITMENTS'),'current_or_monthly_obligation_unresolved')
    def portfolio_body(self,s,g,owner,bundle,selection,replace=None):
        if not month_active(port(s)):return super().portfolio_body(s,g,owner,bundle,selection,replace)
        label(bundle);p=port(s);need(clock(p['basis']['as_of'])==self.hub._clock().replace(second=0,microsecond=0),'fresh_basis_required');need(bundle not in p['bundles'],'bundle_identity_already_used')
        need(replace in (None,[]),'monthly_replacement_requires_separate_reconciliation')
        need(isinstance(selection,list) and 1<=len(selection)<=MAX_GROUP,'bounded_selection_required')
        names=[e['record'] for e in selection];need(len(set(names))==len(names) and not set(names)&active_records(s),'duplicate_or_active_record')
        virtual,scheduled,future,r=local_projection(s);ds=[self.source_descriptor(s,owner,e) for e in selection]
        admission_names20(s,selection)
        result=solve_group(virtual,ds,scheduled)
        # Keep actual monthly allowance visible; temporary cap is local capacity after future reserves.
        pc=result.get('caps')
        if pc:
            result['local_caps']=deepcopy(pc);fut_cash=sum(x['minor'] for x in r['future_commitments']);fut_time=sum(x['minutes'] for x in r['future_commitments'])
            cash_req=pc['cash_required']+fut_cash;time_req=pc['time_required']+fut_time
            result['caps']=dict(cash_required=cash_req,time_required=time_req,cash_cap=r['caps']['cash_remaining'],time_cap=r['caps']['time_remaining'],cash_shortfall=max(0,cash_req-r['caps']['cash_remaining']),time_shortfall=max(0,time_req-r['caps']['time_remaining']))
        if result['status']=='FEASIBLE':
            # Independent full monthly amount/cap and account-prefix postcheck including all future holds.
            new=result['placements'];total=held(s)+new;cap=r['caps'];need(sum(x['minor'] for x in total)<=cap['cash_remaining'] and sum(x['minutes'] for x in total)<=cap['time_remaining'],'monthly_selection_postcheck')
            c=basis_check(p['basis']);cash=cash_prefix(c,c['fixed']+[(0,x['account'],-x['minor'],'combined:'+str(i),'hold') for i,x in enumerate(total)])
            if not cash['pass_']:result=dict(status='INFEASIBLE',reason='all_monthly_cash_reserves_at_cutoff',placements=[],cash=cash,caps=result['caps'])
        result['future_commitments']=r['future_commitments'];result['whole_month_schedule_proven']=False
        return norm(dict(owner=owner,generation=g,bundle=bundle,selection=selection,basis_hash=hashval(p['basis']),source_hashes=[d['forecast_hash'] for d in ds],action=RESERVE,replace=[],old_hashes={},result=result,alternatives=None))
    def portfolio_review(self,owner,token,bundle,selection,replace=None):
        try:
            with self.lock,self.hub._lock,self.j.tx() as db:
                s,g,h=self.j.read(db,owner,token)
                if month_active(port(s)):
                    b=self.portfolio_body(s,g,owner,bundle,selection,replace);r=b['result']
                    if r['status']!='FEASIBLE':return safe(r['status'],preview=r,alternatives=b['alternatives'],record_write=False)
                    status=remaining20(s)
                    return self.issue('portfolio15',b,dict(action=b['action'],selection=selection,replace=b['replace'],placements=r['placements'],caps=r['caps'],resource_basis=port(s)['basis'],monthly_budget=status['budget'],calendar_window=status['calendar_window'],existing=status['held'],future_commitments=status['future_commitments'],qualification='仅本地研究预留；远期承诺已占资金工时，未证明整月日程可行，未到账不计入可用资金'))
            return super().portfolio_review(owner,token,bundle,selection,replace)
        except (ValueError,TypeError,KeyError,AttributeError,IndexError,OverflowError,sqlite3.Error) as e:return safe('UNKNOWN',reason=str(e),record_write=False)
    def preflight(self,owner,token,selection):
        try:
            with self.lock,self.hub._lock,self.j.tx() as db:
                s,g,h=self.j.read(db,owner,token)
                if month_active(port(s)):
                    bid='preflight20:'+hashval(selection)[:20];b=self.portfolio_body(s,g,owner,bid,selection);return safe(b['result']['status'],preview=b['result'],record_write=False)
            return super().preflight(owner,token,selection)
        except (ValueError,TypeError,KeyError,AttributeError,IndexError,OverflowError,sqlite3.Error) as e:return safe('UNKNOWN',reason=str(e),record_write=False)
    def cancel_body(self,s,g,owner,bundle):
        if month_active(port(s)):
            acts,_,_,_,future,unresolved=split_tasks(s);need(not any(pair(k)[0]==bundle for k in future|unresolved),'deferred_or_unresolved_requires_explicit_actual_stop')
        return super().cancel_body(s,g,owner,bundle)
    def advance_body(self,s,g,owner,req):
        if not month_active(port(s)):return super().advance_body(s,g,owner,req)
        core=req;external=None
        if isinstance(req,dict) and 'external' in req:
            exact(req,'id prior as_of scope accounts cash work updates external');need(req['scope']==EXTERNAL_SCOPE,'explicit_external_window_scope_required')
            core={k:v for k,v in req.items() if k!='external'};core['scope']=WINDOW;external=req['external']
        f,r=run20(s,core,self.hub._clock(),external=external)
        return norm(dict(owner=owner,generation=g,request=req,action=ADVANCE,state_hash=hashval(f),result=r)),f
    def report_body(self,s,g,owner,text,confirm):
        if not month_active(port(s)):return super().report_body(s,g,owner,text,confirm)
        req,e=compile_report(s,g,text,confirm,self.hub._clock());f,r=run20(s,req,self.hub._clock())
        clean={**e,'target':{k:v for k,v in e['target'].items() if k!='text'},'fields':[{k:v for k,v in x.items() if k!='text'} for x in e['fields']]}
        port(f).setdefault('report_bindings',[]).append(dict(request_id=req['id'],evidence=clean))
        return norm(dict(owner=owner,generation=g,text=text,confirmation=confirm,request=req,evidence=e,action=REPORT18,state_hash=hashval(f),result=r)),f
    def replan_body(self,s,g,owner,req):
        if not month_active(port(s)):return super().replan_body(s,g,owner,req)
        f,r=replan20(s,req,self.hub._clock(),self.snapshots(s,owner))
        return norm(dict(owner=owner,generation=g,request=req,action=REPLAN,state_hash=hashval(f) if f else None,result=r)),f
    def rollover_body(self,s,g,owner,req):
        need(not month_active(port(s)),'use_month_boundary_protocol_not_short_horizon_rollover')
        return super().rollover_body(s,g,owner,req)
    def progress(self,owner,token):
        try:
            with self.lock,self.j.tx(True) as db:
                s,g,h=self.j.read(db,owner,token)
                if month_active(port(s)):
                    r=remaining20(s);p=port(s);out=SegmentHistory.progress(self,owner,token)
                    need(out['status']=='PROGRESS_ONLY','legacy_feedback_projection_not_available')
                    out['progress'].update(resources=r,budget_closures=deepcopy(p.get('budget_closures20',[])),window_roll_count=len(p.get('window_rolls20',[])),actual_dependency_alerts=deepcopy(p.get('actual_dependency_alerts',[])),actual_calendar_alerts=deepcopy(p.get('actual_calendar_alerts19',[])),basis_current=clock(p['basis']['as_of'])==self.hub._clock().replace(second=0,microsecond=0))
                    # Legacy recovery assumes every remaining task has a current-grid slot.
                    out['progress']['recovery']=dict(status='REPLAN_OR_CONFIRM_MONTHLY_COMMITMENTS',options=[]) if r['status'] not in ('CONSISTENT','CONSISTENT_WITH_FUTURE_COMMITMENTS') else dict(status='NO_CURRENT_CONFLICT',options=[])
                    return out
            return super().progress(owner,token)
        except (ValueError,TypeError,KeyError,AttributeError,IndexError,OverflowError,sqlite3.Error) as e:return safe('UNKNOWN',reason=str(e),record_write=False)
    def window_draft(self,owner,token):
        try:
            with self.lock,self.j.tx() as db:
                s,g,h=self.j.read(db,owner,token);r=remaining20(s);p=port(s)
                now=self.hub._clock().replace(second=0,microsecond=0);end=clock(anchor20(p)['budget']['end']);horizon=clock(p['basis']['through'])
                mode='MONTH_CLOSE_DUE' if now==end==horizon else 'MISSED_OBSERVATION_WINDOW' if now>horizon else 'SAME_MONTH_WINDOW_SHIFT'
                question={'MONTH_CLOSE_DUE':'请确认本月期末实际、未完承诺，以及下月独立预算和近期可用时间。','MISSED_OBSERVATION_WINDOW':'已超过上一段观察视窗，请补齐中间实际和日程；不能跳过未核对的时段。','SAME_MONTH_WINDOW_SHIFT':'请核对新增的实际收支和工时，确认下一段可用时间；本月上限沿用原记录。'}[mode]
                return safe('DRAFT_ONLY',record_write=False,mode=mode,generation=g,basis_hash=hashval(p['basis']),resources=r,last_confirmed_accounts=p['basis']['accounts'],external={k:p['basis'][k] for k in ('holds','due','receipts','transfers')},question=question)
        except (ValueError,TypeError,KeyError,AttributeError,IndexError,OverflowError,sqlite3.Error) as e:return safe('UNKNOWN',reason=str(e),record_write=False)
    def month_body(self,s,g,owner,kind,req):
        if kind=='open20':f,r=initialize_month(s,req,self.hub._clock());action=MONTH_OPEN
        elif kind=='shift20':f,r=shift20(s,req,self.hub._clock(),self.snapshots(s,owner));action=WINDOW_SHIFT
        elif kind=='close20':f,r=shift20(s,req,self.hub._clock(),self.snapshots(s,owner),month_close=True);action=MONTH_CLOSE
        else:raise ValueError('unknown_month_action')
        return norm(dict(owner=owner,generation=g,kind=kind,request=req,action=action,state_hash=hashval(f),result=r)),f
    def month_review(self,owner,token,kind,req):
        try:
            with self.lock,self.hub._lock,self.j.tx() as db:
                s,g,h=self.j.read(db,owner,token);b,f=self.month_body(s,g,owner,kind,req)
                return self.issue('monthly20',b,dict(action=b['action'],**b['result']))
        except (ValueError,TypeError,KeyError,AttributeError,IndexError,OverflowError,sqlite3.Error) as e:return safe('UNKNOWN',reason=str(e),record_write=False)
    def month_accept(self,owner,token,nonce,digest,action):
        try:
            with self.lock,self.hub._lock,self.j.tx(True) as db:
                b=self.take('monthly20',nonce,digest,owner,action);s,g,h=self.j.read(db,owner,token);fresh,f=self.month_body(s,g,owner,b['kind'],b['request']);need(fresh==b,'monthly_source_or_generation_changed')
                n=self.j.write(db,owner,f,g,h,dict(kind=b['kind'],review_hash=hashval(b),state_hash=b['state_hash']))
            self.items.pop(nonce,None);return safe({'open20':'MONTH_OPENED_RESEARCH_ONLY','shift20':'WINDOW_SHIFTED_RESEARCH_ONLY','close20':'MONTH_CLOSED_RESEARCH_ONLY'}[b['kind']],record_write=True,local_reservation_write=True,generation=n,result=b['result'])
        except (ValueError,TypeError,KeyError,AttributeError,IndexError,OverflowError,sqlite3.Error) as e:return safe('UNKNOWN',reason=str(e),record_write=False)
