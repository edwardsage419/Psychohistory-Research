"""PF20 derivative; see build_kernel.py and kernel.diff."""
from periods import *

def segment20(state,req,now,*,closing=False,retain_future=False,external_fn=None):
    s=deepcopy(state);p=port(s);old=p['basis'];need(old is not None,'basis_required');basis_check(old)
    exact(req,'id prior as_of scope accounts cash work updates','full_segment_request_required')
    label(req['id']);need(req['scope']==WINDOW,'explicit_complete_net_cash_scope_required')
    need(type(req['prior']) is int and req['prior']==len(p['basis_history']),'stale_basis_version')
    need(req['id'] not in {b['id'] for b in p['basis_history']},'duplicate_window_id')
    before,after=clock(old['as_of']),clock(req['as_of'])
    need(after==now.replace(second=0,microsecond=0) and before<=after and (before<after<=clock(old['through']) if closing else after<clock(old['through'])) and (after-before).total_seconds()%900==0,'fresh_grid_cutoff_required')
    if external_fn is None:need(all(clock(x['at'])>after for x in old['due']) and all(clock(x['dispatch'])>after for x in old['transfers']),'elapsed_external_obligation_requires_reconciliation')
    rg=p.setdefault('reconciliation',registry(p))
    if rg['epoch'] is None:rg['epoch']=dict(basis=old['id'],cash_cap=old['cash_cap'],time_cap=old['time_cap'],through=old['through'])
    need(clock(rg['epoch']['through'])==clock(old['through']),'new_period_not_supported')
    l=log_init(p);sup=req['accounts'];opening={a:v['opening'] for a,v in old['accounts'].items()}
    need(isinstance(sup,dict) and set(sup)==set(opening),'exact_account_coverage_required')
    sources={v['basis'] for b in p['basis_history'] for v in b['accounts'].values()}
    for a,v in sup.items():
        exact(v,'opening reserve basis currency');integer(v['opening']);label(v['basis'])
        need(v['reserve']==old['accounts'][a]['reserve'] and v['currency']==old['currency'],'account_reserve_currency_unchanged')
        need(v['basis'] not in sources,'fresh_report_source_identity');sources.add(v['basis'])
    need(all(isinstance(req[k],list) for k in ('cash','work','updates')) and sum(len(req[k]) for k in ('cash','work','updates'))<=MAX_EVENTS17,'bounded_event_set')
    external={x['id'] for h in p['basis_history'] for z in ('holds','due','receipts','transfers') for x in h[z]}
    external|=set(p.get('external19',{}).get('receipts',{}))
    old_pay=set(l['payments']);pending={x['id']:x for x in old['receipts']};settled=set()
    changed=set();actual_active=set();update_by={};correction_delta={a:0 for a in opening};cash_events=[];corrected=set()
    for e in req['updates']:
        exact(e,'bundle task status scope remaining evidence');k=key_for(e);need(k not in update_by,'duplicate_task_update');label(e['evidence'])
        r,it,cur,orig,k=resolve(s,e);need(task_active(it,cur),'terminal_task_cannot_reactivate')
        need((e['status'],e['scope']) in (('PARTIAL',PART),('COMPLETE',DONE),('STOPPED',STOP)),'explicit_status_scope_required')
        update_by[k]=e
    # First apply explicitly identified historical corrections. They revise the old reported opening, not new credit events.
    for e in req['cash']:
        need(isinstance(e,dict),'cash_event_fields')
        if e.get('kind')!='CORRECT_PAYMENT':continue
        exact(e,'kind bundle task receipt prior minor scope evidence')
        k=key_for(e);r,it,cur,orig,k=resolve(s,e);rid=econ(e['receipt']);label(e['evidence'])
        need(e['scope']==CORRECT_PAY and rid in old_pay and rid not in corrected,'historical_payment_correction_required')
        pay=l['payments'][rid];v=pay['versions'][-1]
        need(pay['task_key']==k and type(e['prior'])is int and e['prior']==len(pay['versions']),'payment_revision_identity')
        integer(e['minor']);need(e['minor']>=refund_total(l,rid) and e['minor']!=v['minor'],'correction_below_refund_or_no_change')
        correction_delta[pay['account']]+=e['minor']-v['minor']
        pay['versions'].append(dict(minor=e['minor'],evidence=e['evidence'],reported_at=utcstamp(after),previous_hash=hashval(v)))
        corrected.add(rid);changed.add(k)
    # Time order determines settled debit/credit prefixes, independent of serialization order.
    ordinary=[e for e in req['cash'] if e.get('kind')!='CORRECT_PAYMENT']
    for e in ordinary:need(e.get('kind') in ('PAY','REFUND'),'unsupported_cash_event')
    for e in sorted(ordinary,key=lambda v:(clock(v['at']),v['kind']!='PAY',v['receipt'])):
        k=key_for(e);row,it,cur,orig,k=resolve(s,e);rid=econ(e['receipt']);label(e['evidence'])
        need(rid not in external and rid not in l['payments'] and rid not in l['refunds'] and rid not in rg['receipts'],'duplicate_or_external_economic_identity')
        at=clock(e['at']);need(before<at<=after,'cash_outside_window');integer(e['minor'],1)
        need(e['account']==orig['account'],'account_mismatch')
        if e['kind']=='PAY':
            exact(e,'kind bundle task receipt account minor at scope evidence');need(e['scope']==PAID and task_active(it,cur),'settled_debit_active_task_required')
            l['payments'][rid]=dict(task_key=k,account=e['account'],paid_at=utcstamp(at),versions=[dict(minor=e['minor'],evidence=e['evidence'],reported_at=utcstamp(after))],legacy=False)
            cash_events.append((at,e['account'],-e['minor'],rid));actual_active.add(k)
        else:
            exact(e,'kind bundle task receipt account minor at scope evidence ref_payment pending_id')
            need(e['scope']==REFUND,'refund_not_confirmed_received')
            root=l['payments'].get(e['ref_payment']);need(root and root['task_key']==k and root['account']==e['account'] and clock(root['paid_at'])<at,'refund_original_payment_mismatch')
            need(e['minor']+refund_total(l,e['ref_payment'])<=root['versions'][-1]['minor'],'refund_exceeds_payment')
            pid=e['pending_id']
            if pid is not None:
                need(pid in pending and pid not in settled and pending[pid]['account']==e['account'] and pending[pid]['minor']==e['minor'],'pending_receipt_binding_mismatch')
                settled.add(pid)
            l['refunds'][rid]=dict(task_key=k,account=e['account'],ref_payment=e['ref_payment'],minor=e['minor'],at=utcstamp(at),pending_id=pid,evidence=e['evidence'])
            cash_events.append((at,e['account'],e['minor'],rid))
        rg['receipts'][rid]=k;changed.add(k)
    ext=external_fn(s,old,before,after,cash_events,settled) if external_fn else None
    # A linked refund can only restore net spending after it arrives and the closing report reconciles.
    balance={a:v-correction_delta[a] for a,v in opening.items()}
    need(all(v>=0 for v in balance.values()),'corrected_opening_negative')
    for at,a,delta,rid in sorted(cash_events,key=lambda x:(x[0],x[2]>=0,x[1],x[3])):
        balance[a]+=delta;need(balance[a]>=0,'cash_prefix_negative')
    need(all(sup[a]['opening']==v for a,v in balance.items()),'reported_opening_does_not_reconcile')
    intervals=[(clock(v['start']),clock(v['end'])) for v in l['work'].values()]
    for e in req['work']:
        exact(e,'bundle task segment start end scope evidence');r,it,cur,orig,k=resolve(s,e);wid=label(e['segment']);label(e['evidence'])
        need(e['scope']==WORK and task_active(it,cur) and wid not in l['work'],'active_work_identity_or_scope')
        a,z=clock(e['start']),clock(e['end'])
        need(before<=a<z<=after and a>=clock(orig['start']),'work_outside_window_or_early')
        need(not any(interval_overlap(a,z,c,d) for c,d in intervals),'overlapping_actual_labor')
        need(not any(interval_overlap(a,z,clock(c),clock(d)) for c,d in old['occupied']),'work_overlaps_external_commitment')
        mins=int((z-a).total_seconds()/60);integer(mins,1,10080)
        l['work'][wid]=dict(task_key=k,start=utcstamp(a),end=utcstamp(z),minutes=mins,evidence=e['evidence'],legacy=False)
        intervals.append((a,z));actual_active.add(k);changed.add(k)
    need(actual_active<=set(update_by),'activity_requires_explicit_remaining_or_completion')
    changed|=set(update_by);stopped=set()
    for k in sorted(changed):
        e=update_by.get(k);item=rg['items'].get(k)
        if e is None:
            need(item is not None,'new_activity_requires_explicit_task_status')
            st=status_item(item);bid,tid=item['bundle'],item['task'];row=p['bundles'][bid];orig=item['forecast_placement']
        else:
            row,item,cur,orig,k2=resolve(s,e);need(k2==k,'task_key_mismatch')
            bid,tid=e['bundle'],e['task'];st=e['status']
        aggregate=bytask(l,k);need(aggregate['minor']>=0,'negative_task_net_cost')
        if e is not None:
            row.setdefault('original_placements',deepcopy(row['placements']))
            row['placements']=[x for x in row['placements'] if x['task']!=tid]
            if st=='PARTIAL':
                need(item is not None or k in actual_active,'partial_without_reported_activity')
                rem=e['remaining'];exact(rem,'minor minutes schedule start end');integer(rem['minor']);integer(rem['minutes'],0,10080)
                need(rem['minor']>0 or rem['minutes']>0,'no_remaining_requires_explicit_terminal')
                if rem['schedule']=='SCHEDULED':
                    need(rem['minutes']>0 and rem['minutes']%15==0,'residual_grid_duration')
                    a,z=clock(rem['start']),clock(rem['end'])
                    need(after<=a<z<=clock(orig['end']) and a>=clock(orig['start']) and (a-after).total_seconds()%900==0 and (z-a).total_seconds()==rem['minutes']*60,'residual_must_fit_original_witness_or_unscheduled')
                    placement=dict(task=tid,account=orig['account'],minor=rem['minor'],minutes=rem['minutes'],start=utcstamp(a),end=utcstamp(z),schedule_status='SCHEDULED')
                else:
                    need(rem['schedule']=='UNSCHEDULED' and rem['start'] is None and rem['end'] is None,'explicit_unscheduled_remainder')
                    placement=dict(task=tid,account=orig['account'],minor=rem['minor'],minutes=rem['minutes'],start=orig['start'],end=orig['end'],schedule_status='UNSCHEDULED')
                row['placements'].append(placement);row['placements'].sort(key=lambda x:x['task'])
            else:
                need(e['remaining'] is None,'terminal_no_remainder_required')
                if st=='STOPPED':stopped.add(bid)
            if not row['placements']:row['status']='RECONCILED'
        if item is None:
            item=dict(bundle=bid,task=tid,forecast_placement=deepcopy(orig),versions=[]);rg['items'][k]=item
        prev=item['versions'][-1] if item['versions'] else None
        item['versions'].append(dict(kind=st,**aggregate,reported_at=utcstamp(after),evidence=e['evidence'] if e else 'reported_cash_revision',previous_hash=hashval(prev) if prev else None,window=req['id']))
    need(all(not p['bundles'][bid]['placements'] for bid in stopped),'stop_all_remaining_in_bundle_or_reconcile_dependency')
    if closing:
        # Carry coverage and explicit confirmation are validated by the atomic rollover caller.
        for row in p['bundles'].values():
            if row['status']=='HELD':
                row.setdefault('original_placements',deepcopy(row['placements']))
                for x in row['placements']:
                    if not retain_future or clock(x['start'])<after:x['schedule_status']='UNSCHEDULED'
        cap=cap_result(rg)
        base=dict(caps=cap,closing_accounts=deepcopy(sup),changed=sorted(changed),cash_delta={a:balance[a]-opening[a] for a in balance},settled_pending_ids=sorted(settled),remaining_external=ext,request_hash=hashval(req),prior_basis_hash=hashval(old))
        return norm(s),norm(base)
    # A known unfinished task with elapsed schedule must explicitly report a new remainder or block.
    for x in held(s):
        if x.get('schedule_status')!='UNSCHEDULED':need(clock(x['start'])>=after,'elapsed_unresolved_task_retains_hold')
    b=deepcopy(old);b.update(id=req['id'],as_of=utcstamp(after),accounts=deepcopy(sup),available=clip_intervals(old['available'],after),occupied=clip_intervals(old['occupied'],after))
    if ext is not None:b.update({k:deepcopy(v) for k,v in ext['remaining'].items()})
    b['receipts']=[x for x in b['receipts'] if x['id'] not in settled]
    for x in b['receipts']:
        if x['at'] is not None and clock(x['at'])<after:x['at']=None
    cap=cap_result(rg);b.update(cash_cap=max(0,cap['cash_remaining']),time_cap=min(10080,max(0,cap['time_remaining'])))
    basis_check(b);p['basis']=b;p['basis_history'].append(deepcopy(b))
    l['windows'].append(dict(request_hash=hashval(req),request=deepcopy(req),basis_hash=hashval(b),old_basis_hash=hashval(old),settled_pending_ids=sorted(settled)))
    rg['windows'].append(dict(request_hash=hashval(req),basis_hash=hashval(b),kind='SEGMENTS17',caps=cap))
    status=remaining17(s);return norm(s),norm(dict(**status,new_basis=b,changed=sorted(changed),cash_delta={a:balance[a]-opening[a] for a in balance},settled_pending_ids=sorted(settled),recovery=recovery17(s,now),qualification='SYNTHETIC_DECLARED_ONLY_NO_BANK_OR_EXECUTION_VERIFICATION'))
