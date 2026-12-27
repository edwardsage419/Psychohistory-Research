from kernel21 import *
from flows import *

def run22(s,req,now,*,closing=False,retain_future=False,external=None):
    w,orig=envelopes(s);prepare20(w,req)
    fn=None if external is None else lambda st,b,a,z,cash,settled:external_apply22(st,b,a,z,cash,settled,external,now.replace(second=0,microsecond=0))
    f,r=segment20(w,req,now,closing=closing,retain_future=retain_future,external_fn=fn);restore(f,orig)
    a,c=audit_actual(s,f)
    if closing:
        r.update(caps20(f,now.replace(second=0,microsecond=0)));return f,dict(r,actual_dependency_alerts=a,actual_calendar_alerts=c)
    p=port(f)
    if external is not None:
        h=hashval(dict(core=req,external=external));p['segment_log']['windows'][-1].update(external=deepcopy(external),combined_request_hash=h)
        registry(p)['windows'][-1].update(combined_request_hash=h,kind='SEGMENTS20_EXTERNAL')
    invalid=invalidate_kernel(f,now,edge_resolver=edge_set20);status=remaining20(f);status["cash_flows22"]=flow_view22(port(f));status["overdue_obligations"]=overdue_status22(port(f))
    return norm(f),norm(dict(r,**status,invalidated_schedules=invalid,actual_dependency_alerts=a,actual_calendar_alerts=c))

def shift22(s,req,now,snaps,*,month_close=False):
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
    f,r=run22(s,req['closing'],now,closing=True,retain_future=not month_close,external=req['external']);fp=port(f);reg=registry(fp)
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
    check20(fp);status["cash_flows22"]=flow_view22(fp);status["overdue_obligations"]=overdue_status22(fp)
    return norm(f),norm(dict(transition=row,kind=kind,closing_actual=r,new_basis=b,resources=status,window_revisions=amendments,invalidated_schedules=invalid,qualification='SYNTHETIC_SCOPE_ONLY_NO_FUTURE_AVAILABILITY_ASSUMED'))

def run22_gap(s,req,now,*,closing=False,retain_future=False,external=None,recorded_at):
    w,orig=envelopes(s);prepare20(w,req)
    fn=None if external is None else lambda st,b,a,z,cash,settled:external_apply22(st,b,a,z,cash,settled,external,recorded_at)
    f,r=segment21(w,req,now,closing=closing,retain_future=retain_future,external_fn=fn,recorded_at=recorded_at);restore(f,orig)
    a,c=audit_actual(s,f)
    if closing:
        r.update(caps20(f,now.replace(second=0,microsecond=0)));return f,dict(r,actual_dependency_alerts=a,actual_calendar_alerts=c)
    p=port(f)
    if external is not None:
        h=hashval(dict(core=req,external=external));p['segment_log']['windows'][-1].update(external=deepcopy(external),combined_request_hash=h)
        registry(p)['windows'][-1].update(combined_request_hash=h,kind='SEGMENTS20_EXTERNAL')
    invalid=invalidate_kernel(f,now,edge_resolver=edge_set20);status=remaining20(f)
    return norm(f),norm(dict(r,**status,invalidated_schedules=invalid,actual_dependency_alerts=a,actual_calendar_alerts=c))

def shift22_gap(s,req,now,snaps,*,month_close=False,recorded_at):
    exact(req,'scope closing external next_window carry next_budget' if month_close else 'scope closing external next_window carry')
    need(req['scope']==(MONTH_CLOSE_SCOPE if month_close else SHIFT_SCOPE),'explicit_shift_scope_required')
    p=port(s);prior,prior_roll=check20(p);old=p['basis'];anchor=anchor20(p);a,end=calendar_month(anchor['budget']);cut=clock(req['closing']['as_of'])
    need(cut==now.replace(second=0,microsecond=0) and clock(old['as_of'])<cut<=recorded_at,'retrospective_cutoff_cannot_be_future_or_backward')
    need((cut==end) if month_close else cut<end,'only_calendar_boundary_can_reset_month_caps')
    nb=req.get('next_budget')
    if month_close:
        new_start,new_end=calendar_month(nb);need(new_start==end and nb['offset_minutes']==anchor['budget']['offset_minutes'],'adjacent_month_same_offset_required')
        ids={anchor['budget']['id']}|{r['body']['anchor']['budget']['id'] for r in p.get('budget_closures20',[])}
        need(nb['id'] not in ids,'budget_identity_reuse')
    else:new_end=end
    f,r=run22_gap(s,req['closing'],now,closing=True,retain_future=not month_close,external=req['external'],recorded_at=recorded_at);fp=port(f);reg=registry(fp)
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
    check20(fp);status["cash_flows22"]=flow_view22(fp);status["overdue_obligations"]=overdue_status22(fp)
    return norm(f),norm(dict(transition=row,kind=kind,closing_actual=r,new_basis=b,resources=status,window_revisions=amendments,invalidated_schedules=invalid,qualification='SYNTHETIC_SCOPE_ONLY_NO_FUTURE_AVAILABILITY_ASSUMED'))
