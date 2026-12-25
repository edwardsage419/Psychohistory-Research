"""PF17: explicit, scoped partial-task settlement, installments and realized refunds.
Synthetic research records only; compatible with PF16 frozen forecasts and Journal.
"""
from settlement import *
ADVANCE='确认所列分段实际、退款到账及剩余承诺，以新报告余额重算本地研究计划'
WINDOW='COMPLETE_DECLARED_WINDOW_SAME_PERIOD_NET_CASH_NO_OTHER_MOVEMENTS'
PART='CONFIRMED_UNFINISHED_REMAINING_UPPER_BOUND'
DONE='CONFIRMED_COMPLETE_NO_UNPAID_NO_FURTHER_WORK'
STOP='CONFIRMED_STOPPED_NO_UNPAID_NO_FURTHER_WORK'
WORK='EXCLUSIVE_CONTIGUOUS_ACTIVE_LABOR'
PAID='REPORTED_SETTLED_DEBIT'
REFUND='REPORTED_SETTLED_REFUND'
CORRECT_PAY='CORRECT_PREVIOUS_REPORTED_PAYMENT_NOT_NEW_CREDIT'
MAX_EVENTS17=24
def exact(o,fields,reason='event_fields'):need(isinstance(o,dict) and set(o)==set(fields.split()),reason)
def econ(v):v=label(v);need(':' in v and all(v.split(':',1)),'explicit_economic_id');return v
def key_for(e):return taskkey(label(e['bundle']),label(e['task']))
def status_item(v):
    k=v['versions'][-1]['kind']
    return 'PARTIAL' if k=='PARTIAL' else 'STOPPED' if k in ('UNUSED','STOPPED') else 'COMPLETE'
def log_init(p):
    """Import effective prior PF16 report versions, keep their actual history untouched."""
    if 'segment_log' in p:return p['segment_log']
    l=dict(payments={},refunds={},work={},windows=[],imported_pf16=True)
    for k,item in registry(p)['items'].items():
        hist=item['versions'];v=hist[-1]
        if v['kind']=='UNUSED':continue
        receipt=v['receipt'];need(receipt not in l['payments'],'legacy_receipt_collision')
        l['payments'][receipt]=dict(task_key=k,account=v['account'],paid_at=v['paid_at'],
            versions=[dict(minor=x['minor'],evidence=x['evidence'],reported_at=x['reported_at']) for x in hist],legacy=True)
        wid='legacy-work:'+hashval(k)
        l['work'][wid]=dict(task_key=k,start=v['start'],end=v['end'],minutes=v['minutes'],evidence=v['evidence'],legacy=True)
    p['segment_log']=l;return l
def bytask(l,k):
    gross=sum(v['versions'][-1]['minor'] for v in l['payments'].values() if v['task_key']==k)
    refund=sum(v['minor'] for v in l['refunds'].values() if v['task_key']==k)
    mins=sum(v['minutes'] for v in l['work'].values() if v['task_key']==k)
    return dict(gross_paid=gross,refunded=refund,minor=gross-refund,minutes=mins)
def refund_total(l,receipt):return sum(v['minor'] for v in l['refunds'].values() if v['ref_payment']==receipt)
def resolve(s,e):
    p=port(s);bid,tid=label(e['bundle']),label(e['task']);k=taskkey(bid,tid)
    row=p['bundles'].get(bid);need(row is not None,'unknown_bundle')
    item=registry(p)['items'].get(k)
    current=next((x for x in row['placements'] if x['task']==tid),None) if row['status']=='HELD' else None
    orig=next((x for x in row.get('original_placements',row['placements']) if x['task']==tid),None)
    need(orig is not None and (current is not None or item is not None),'unknown_or_inactive_task')
    for ent,h in zip(row['selection'],row['source_hashes'],strict=True):
        ver=s['records'][ent['record']]['versions'][ent['revision']-1]
        need(ver['forecast_hash']==h==hashval(ver['forecast']),'frozen_forecast_integrity')
    return row,item,current,orig,k
def task_active(item,current):return current is not None and (item is None or status_item(item)=='PARTIAL')
def unscheduled(s):return [x for x in held(s) if x.get('schedule_status')=='UNSCHEDULED']
def remaining17(s):
    p=port(s);b=p['basis'];cap=cap_result(registry(p));rest=held(s);blocked=unscheduled(s)
    # Unscheduled amounts still consume cash and all remaining effort capacity. Do not invent a calendar slot.
    scheduled=[x for x in rest if x.get('schedule_status')!='UNSCHEDULED']
    r=remaining_status(b,scheduled,cap)
    c=basis_check(b);cash=cash_prefix(c,c['fixed']+[(0,x['account'],-x['minor'],'sandbox:'+x['task'],'hold') for x in rest])
    r['held']=[{**x,'start':None,'end':None} if x.get('schedule_status')=='UNSCHEDULED' else x for x in rest];r['account_margin']=cash['minimum_margin']
    r['gaps']=dict(cash=max(0,sum(x['minor'] for x in rest)-cap['cash_remaining']),time=max(0,sum(x['minutes'] for x in rest)-cap['time_remaining']))
    r['unscheduled']=[x['task'] for x in blocked]
    ok=cash['pass_'] and not r['calendar_conflicts'] and not any(r['gaps'].values())
    # Retain hard shortage information even if schedule unresolved.
    r['status']='REPLAN_REQUIRED' if blocked else 'CONSISTENT' if ok else 'OVERCOMMITTED'
    return r
def recovery17(s,now):
    p=port(s);r=remaining17(s);reg=registry(p)
    if clock(p['basis']['as_of'])!=now.replace(second=0,microsecond=0):return dict(status='UNKNOWN',reason='stale_basis',options=[])
    if r['unscheduled']:return dict(status='REPLAN_REQUIRED',options=[])
    if r['status']=='CONSISTENT':return dict(status='NO_CONFLICT',options=[])
    fixed={v['bundle'] for v in reg['items'].values() if status_item(v)=='PARTIAL'}
    # A partly executed task may still have a real payment obligation. Never offer its hold as freeable.
    names=sorted(b for b,x in p['bundles'].items() if x['status']=='HELD' and b not in fixed)
    if len(names)>6 or any(clock(x['start'])<now for x in held(s)):return dict(status='UNKNOWN',options=[],reason='recovery_scope')
    opts=[]
    for n in range(1,len(names)+1):
        for drop in combinations(names,n):
            if any(set(o['defer'])<set(drop) for o in opts):continue
            rest=[x for bid,b in p['bundles'].items() if bid not in drop and b['status']=='HELD' for x in b['placements']]
            check=remaining_status(p['basis'],rest,r['caps'])
            if check['status']=='CONSISTENT':opts.append(dict(defer=list(drop),qualification='仅条件试算，需确认整组未使用且无索取'))
    return dict(status='OPTIONS_ONLY' if opts else 'NO_RECOVERY_BY_DEFERRAL',options=opts,protected_partial_bundles=sorted(fixed))
def advance(state,req,now):
    s=deepcopy(state);p=port(s);old=p['basis'];need(old is not None,'basis_required');basis_check(old)
    exact(req,'id prior as_of scope accounts cash work updates','full_segment_request_required')
    label(req['id']);need(req['scope']==WINDOW,'explicit_complete_net_cash_scope_required')
    need(type(req['prior']) is int and req['prior']==len(p['basis_history']),'stale_basis_version')
    need(req['id'] not in {b['id'] for b in p['basis_history']},'duplicate_window_id')
    before,after=clock(old['as_of']),clock(req['as_of'])
    need(after==now.replace(second=0,microsecond=0) and before<=after<clock(old['through']) and (after-before).total_seconds()%900==0,'fresh_grid_cutoff_required')
    need(all(clock(x['at'])>after for x in old['due']) and all(clock(x['dispatch'])>after for x in old['transfers']),'elapsed_external_obligation_requires_reconciliation')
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
    # A known unfinished task with elapsed schedule must explicitly report a new remainder or block.
    for x in held(s):
        if x.get('schedule_status')!='UNSCHEDULED':need(clock(x['start'])>=after,'elapsed_unresolved_task_retains_hold')
    b=deepcopy(old);b.update(id=req['id'],as_of=utcstamp(after),accounts=deepcopy(sup),available=clip_intervals(old['available'],after),occupied=clip_intervals(old['occupied'],after))
    b['receipts']=[x for x in b['receipts'] if x['id'] not in settled]
    for x in b['receipts']:
        if x['at'] is not None and clock(x['at'])<after:x['at']=None
    cap=cap_result(rg);b.update(cash_cap=max(0,cap['cash_remaining']),time_cap=max(0,cap['time_remaining']))
    basis_check(b);p['basis']=b;p['basis_history'].append(deepcopy(b))
    l['windows'].append(dict(request_hash=hashval(req),request=deepcopy(req),basis_hash=hashval(b),old_basis_hash=hashval(old),settled_pending_ids=sorted(settled)))
    rg['windows'].append(dict(request_hash=hashval(req),basis_hash=hashval(b),kind='SEGMENTS17',caps=cap))
    status=remaining17(s);return norm(s),norm(dict(**status,new_basis=b,changed=sorted(changed),cash_delta={a:balance[a]-opening[a] for a in balance},settled_pending_ids=sorted(settled),recovery=recovery17(s,now),qualification='SYNTHETIC_DECLARED_ONLY_NO_BANK_OR_EXECUTION_VERIFICATION'))
class SegmentHistory(SettlementHistory):
    # One gateway only; old whole-task settlement would misinterpret partial aggregate versions.
    def settle_body(self,*a,**k):raise ValueError('use_segment_advance_protocol')
    def guard(self,s):
        super().guard(s);need(not unscheduled(s),'unfinished_task_unscheduled_needs_replanning')
    def advance_body(self,s,g,owner,req):
        fresh,result=advance(s,req,self.hub._clock())
        return norm(dict(owner=owner,generation=g,request=req,action=ADVANCE,state_hash=hashval(fresh),result=result)),fresh
    def advance_review(self,owner,token,req):
        try:
            with self.lock,self.j.tx() as db:
                s,g,h=self.j.read(db,owner,token);b,f=self.advance_body(s,g,owner,req)
                return self.issue('advance17',b,dict(action=ADVANCE,**b['result']))
        except (ValueError,TypeError,KeyError,AttributeError,IndexError,OverflowError,sqlite3.Error) as e:return safe('UNKNOWN',reason=str(e),record_write=False)
    def advance_accept(self,owner,token,nonce,digest,action):
        try:
            with self.lock,self.j.tx(True) as db:
                b=self.take('advance17',nonce,digest,owner,action);s,g,h=self.j.read(db,owner,token)
                f,fresh=self.advance_body(s,g,owner,b['request']);need(f==b,'segment_or_journal_changed')
                n=self.j.write(db,owner,fresh,g,h,dict(kind='synthetic_segments17',review_hash=hashval(b),state_hash=b['state_hash']))
            self.items.pop(nonce,None)
            return safe('SEGMENTS_RECONCILED_REPORTED_ONLY',record_write=True,local_reservation_write=True,generation=n,remaining=b['result'])
        except (ValueError,TypeError,KeyError,AttributeError,IndexError,OverflowError,sqlite3.Error) as e:return safe('UNKNOWN',reason=str(e),record_write=False)
    def draft_report(self,owner,token,text):
        from intake import draft
        try:
            with self.lock,self.j.tx() as db:
                s,g,h=self.j.read(db,owner,token)
                v=draft(s,text);v['journal_generation']=g;v['basis_hash']=hashval(port(s)['basis']) if port(s)['basis'] else None
                v['source_hash']=hashval(text) if isinstance(text,str) else None;return v
        except (ValueError,TypeError,KeyError,AttributeError,IndexError,OverflowError,sqlite3.Error) as e:return safe('UNKNOWN',reason=str(e),record_write=False)
    def progress(self,owner,token):
        try:
            with self.lock,self.j.tx() as db:
                s,g,h=self.j.read(db,owner,token);p=port(s);rg=registry(p)
                if rg['epoch'] is None:return safe('PROGRESS_ONLY',record_write=False,progress=project_progress(s,self.hub._clock()))
                l=log_init(p);rows=[];record_rows=[]
                for bid,b in sorted(p['bundles'].items()):
                    for x in b.get('original_placements',b['placements']):
                        k=taskkey(bid,x['task']);item=rg['items'].get(k);current=next((z for z in b['placements'] if z['task']==x['task']),None) if b['status']=='HELD' else None
                        rows.append(dict(bundle=bid,task=x['task'],status=status_item(item) if item else b['status'],forecast=deepcopy(x),reported=bytask(l,k) if item else None,remaining=({**current,'start':None,'end':None} if current and current.get('schedule_status')=='UNSCHEDULED' else current)))
                    for e in b['selection']:
                        v=s['records'][e['record']]['versions'][e['revision']-1];keylist=[taskkey(bid,t) for t in e['tasks'].values()]
                        coverage=all(k in rg['items'] and status_item(rg['items'][k])!='PARTIAL' for k in keylist)
                        observations=v.get('observations',[]);last=observations[-1] if observations and observations[-1]['kind']!='withdraw' else None
                        sums=None;differences=None
                        if coverage:
                            sums={field:sum(bytask(l,k)[field] for k in keylist) for field in ('gross_paid','minor','minutes')}
                            if last:
                                reported=last['values'];differences=dict(
                                    gross_paid_delta=None if reported['minor'] is None else sums['gross_paid']-reported['minor'],
                                    net_paid_delta=None if reported['minor'] is None else sums['minor']-reported['minor'],
                                    labor_delta=None if reported['minutes'] is None else sums['minutes']-reported['minutes'])
                        record_rows.append(dict(bundle=bid,record=e['record'],terminal_coverage=coverage,reported_feedback_present=last is not None,
                            totals=sums,possible_report_differences=differences,qualification='金额口径及真实性待核对，不覆盖原报告'))
                return safe('PROGRESS_ONLY',record_write=False,progress=dict(tasks=rows,records=record_rows,resources=remaining17(s),recovery=recovery17(s,self.hub._clock()),basis_current=clock(p['basis']['as_of'])==self.hub._clock().replace(second=0,microsecond=0)))
        except (ValueError,TypeError,KeyError,AttributeError,IndexError,OverflowError,sqlite3.Error) as e:return safe('UNKNOWN',reason=str(e),record_write=False)
