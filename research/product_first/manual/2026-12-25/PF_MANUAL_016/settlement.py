"""PF16: bounded, explicitly confirmed synthetic settlement of PF15 task holds.
Original forecasts and original held witness retained, no actual bank/time authority.
"""
from portfolio import *
from collections import Counter
RECONCILE='确认本次完成或未使用及资金时间实际报告；以新报告余额重算本地研究预留'
EXACT_SCOPE='COMPLETE_DECLARED_WINDOW_ONLY_REMAINING_UNSTARTED_UNPAID'
WORK_SCOPE='EXCLUSIVE_CONTIGUOUS_ACTIVE_LABOR'
NO_USE='CONFIRMED_NO_PAYMENT_NO_LABOR_NO_REMAINING_CLAIM'
CORRECTION='CORRECT_PRIOR_REPORTED_DEBIT_NOT_NEW_CREDIT'
MAX_EVENTS=12
MAX_RECOVERY_GROUPS=6

def interval_overlap(a,b,c,d):
    return a<d and c<b

def clip_intervals(rows,new):
    return [[utcstamp(max(clock(a),new)),utcstamp(clock(b))] for a,b in rows if clock(b)>new]

def registry(p):
    return p.get('reconciliation',dict(epoch=None,items={},receipts={},windows=[]))

def taskkey(bundle,task):
    return canon([bundle,task])

def terminal_tasks(p):
    return {row['task'] for row in registry(p)['items'].values()}

def totals(reg):
    items=[x['versions'][-1] for x in reg['items'].values() if x['versions'][-1]['kind']!='UNUSED']
    return sum(x['minor'] for x in items),sum(x['minutes'] for x in items)

def cap_result(reg):
    spent,mins=totals(reg);epoch=reg['epoch']
    return dict(cash_spent=spent,time_spent=mins,cash_remaining=epoch['cash_cap']-spent,time_remaining=epoch['time_cap']-mins)

def remaining_status(b,remaining,cap):
    c=basis_check(b);occupied=set();calendar_conflicts=[]
    for x in remaining:
        if clock(x['start'])<c['begin'] or clock(x['end'])>clock(b['through']):
            calendar_conflicts.append(x['task']);continue
        slot=(clock(x['start'])-c['begin']).total_seconds()/900
        if not slot.is_integer():calendar_conflicts.append(x['task']);continue
        a=int(slot);z=a+x['minutes']//15;ts=set(range(a,z))
        if not ts<=c['free'] or ts&occupied:calendar_conflicts.append(x['task'])
        occupied.update(ts)
    fixed=c['fixed']+[(0,x['account'],-x['minor'],'sandbox:'+x['task'],'hold') for x in remaining]
    cash=cash_prefix(c,fixed)
    gaps=dict(cash=max(0,sum(x['minor'] for x in remaining)-cap['cash_remaining']),
              time=max(0,sum(x['minutes'] for x in remaining)-cap['time_remaining']))
    ok=cash['pass_'] and not calendar_conflicts and not any(gaps.values())
    return dict(status='CONSISTENT' if ok else 'OVERCOMMITTED',caps=cap,gaps=gaps,account_margin=cash['minimum_margin'],
                calendar_conflicts=calendar_conflicts,held=remaining)

def recovery_options(s,now):
    """Inclusion-minimal whole-remainder deferral sets, read-only. No action ranking."""
    p=port(s);b=p['basis'];reg=registry(p)
    if b is None or reg['epoch'] is None:return dict(status='UNKNOWN',reason='settlement_basis_required',options=[])
    if clock(b['as_of'])!=now.replace(second=0,microsecond=0):return dict(status='UNKNOWN',reason='stale_basis',options=[])
    cap=cap_result(reg);rows={k:v['placements'] for k,v in p['bundles'].items() if v['status']=='HELD'}
    current=remaining_status(b,held(s),cap)
    if current['status']=='CONSISTENT':return dict(status='NO_CONFLICT',options=[])
    if any(clock(x['start'])<now for xs in rows.values() for x in xs):return dict(status='UNKNOWN',reason='elapsed_commitment',options=[])
    names=sorted(rows)
    if len(names)>MAX_RECOVERY_GROUPS:return dict(status='UNKNOWN',reason='recovery_group_limit',options=[])
    options=[];tested=0
    for n in range(1,len(names)+1):
        for removed in combinations(names,n):
            removed=set(removed)
            if any(set(o['defer'])<removed for o in options):continue
            other=[x for k,xs in rows.items() if k not in removed for x in xs]
            tested+=1
            r=remaining_status(b,other,cap)
            if r['status']=='CONSISTENT':
                freed=[x for k,xs in rows.items() if k in removed for x in xs]
                per={}
                for x in freed:per[x['account']]=per.get(x['account'],0)+x['minor']
                options.append(dict(defer=sorted(removed),release_minor_by_account=per,release_minutes=sum(x['minutes'] for x in freed),
                  remaining_cash_margin=r['account_margin'],qualification='仅假设剩余任务全未使用且无真实承诺；须单独确认并核销'))
    return dict(status='OPTIONS_ONLY' if options else 'NO_RECOVERY_BY_DEFERRAL',options=options,tested=tested)

def transition(state,request,now):
    """Pure transition; raises -> no change. Receipts are user declared, not verified.
    No external inflow, arbitrary cash movement, part-task settlement, or new limit period.
    """
    s=deepcopy(state);p=port(s);old=p['basis'];need(old is not None,'basis_required')
    basis_check(old)
    need(isinstance(request,dict) and set(request)=={'id','prior','as_of','scope','accounts','events'},'full_settlement_request_required')
    label(request['id']);need(request['scope']==EXACT_SCOPE,'explicit_complete_window_and_unstarted_remainder_required')
    need(type(request['prior'])is int and request['prior']==len(p['basis_history']),'stale_basis_version')
    need(request['id'] not in {x['id'] for x in p['basis_history']},'duplicate_basis_identity')
    before,after=clock(old['as_of']),clock(request['as_of'])
    need(after==now.replace(second=0,microsecond=0) and before<=after<clock(old['through']),'fresh_cutoff_inside_same_period_required')
    need((after-before).total_seconds()%900==0,'cutoff_grid_required')
    # External obligations are deliberately excluded from this closed-world roll-forward.
    # Do not silently delete elapsed due entries or unsettled dispatches.
    need(all(clock(x['at'])>after for x in old['due']),'elapsed_external_due_requires_reconciliation')
    need(all(clock(x['dispatch'])>after for x in old['transfers']),'elapsed_external_transfer_requires_reconciliation')
    reg=p.setdefault('reconciliation',registry(p))
    if reg['epoch'] is None:
        reg['epoch']=dict(basis=old['id'],cash_cap=old['cash_cap'],time_cap=old['time_cap'],through=old['through'])
    need(clock(reg['epoch']['through'])==clock(old['through']),'period_change_requires_separate_protocol')
    opening={a:x['opening'] for a,x in old['accounts'].items()}
    supplied=request['accounts'];need(isinstance(supplied,dict) and set(supplied)==set(opening),'exact_account_coverage_required')
    all_basis_sources={v['basis'] for b in p['basis_history'] for v in b['accounts'].values()}
    sources=set()
    for a,v in supplied.items():
        need(isinstance(v,dict) and set(v)=={'opening','reserve','basis','currency'},'account_fields')
        need(v['currency']==old['currency'] and v['reserve']==old['accounts'][a]['reserve'],'account_currency_reserve_unchanged')
        integer(v['opening']);label(v['basis']);need(v['basis'] not in all_basis_sources|sources,'fresh_independent_report_identity_required');sources.add(v['basis'])
    events=request['events'];need(isinstance(events,list) and len(events)<=MAX_EVENTS,'bounded_event_set')
    changed=set();unused_bundles=set();debits={a:0 for a in opening}
    intervals=[(clock(v['versions'][-1]['start']),clock(v['versions'][-1]['end'])) for v in reg['items'].values() if v['versions'][-1]['kind']!='UNUSED']
    all_external={x['id'] for hist in p['basis_history'] for k in ('holds','due','receipts','transfers') for x in hist[k]}
    # An exact same economic ID may only be revised through its original task and revision.
    for e in events:
        need(isinstance(e,dict),'event_fields')
        bundle,task=label(e['bundle']),label(e['task']);k=taskkey(bundle,task)
        need(k not in changed,'duplicate_task_in_window');changed.add(k)
        row=p['bundles'].get(bundle);need(row is not None,'unknown_bundle')
        kind=e['kind'];olditem=reg['items'].get(k)
        if kind=='CORRECT_DEBIT':
            need(set(e)=={'kind','bundle','task','prior','receipt','minor','evidence','scope'},'correction_fields')
            need(e['scope']==CORRECTION and olditem is not None,'correction_scope')
            prior=olditem['versions'][-1];need(prior['kind']!='UNUSED' and type(e['prior'])is int and e['prior']==len(olditem['versions']),'stale_or_invalid_correction')
            need(e['receipt']==prior['receipt'] and reg['receipts'].get(e['receipt'])==k,'correction_identity')
            integer(e['minor']);label(e['evidence']);need(e['minor']!=prior['minor'],'no_change')
            fresh={**prior,'kind':kind,'minor':e['minor'],'evidence':e['evidence'],'previous_hash':hashval(prior),'reported_at':utcstamp(after)}
            debits[prior['account']]+=fresh['minor']-prior['minor'];olditem['versions'].append(fresh);continue
        need(row['status']=='HELD' and olditem is None,'terminal_or_inactive_task')
        placement=next((q for q in row['placements'] if q['task']==task),None);need(placement is not None,'task_not_held')
        # Bind all frozen source forecasts still stored; no live session required to record history.
        for entry,hash_ in zip(row['selection'],row['source_hashes'],strict=True):
            v=s['records'][entry['record']]['versions'][entry['revision']-1]
            need(v['forecast_hash']==hash_==hashval(v['forecast']),'frozen_forecast_integrity')
        if kind=='UNUSED':
            need(set(e)=={'kind','bundle','task','scope','evidence'} and e['scope']==NO_USE,'explicit_unused_no_claim_required')
            label(e['evidence']);unused_bundles.add(bundle)
            v=dict(kind=kind,minor=0,minutes=0,evidence=e['evidence'],reported_at=utcstamp(after))
        else:
            need(kind=='COMPLETE' and set(e)=={'kind','bundle','task','account','minor','receipt','paid_at','start','end','scope','evidence'},'complete_task_fields_required')
            need(e['scope']==WORK_SCOPE,'explicit_active_labor_scope_required')
            need(e['account']==placement['account'],'account_mismatch')
            integer(e['minor']);receipt=label(e['receipt']);label(e['evidence'])
            need(':' in receipt and all(receipt.split(':',1)) and receipt not in reg['receipts'] and receipt not in all_external,'duplicate_or_unscoped_economic_identity')
            a,z,t=clock(e['start']),clock(e['end']),clock(e['paid_at'])
            need(before<=a<z<=after and before<t<=after,'actual_outside_new_window')
            need(a>=clock(placement['start']),'early_execution_requires_dependency_reconciliation')
            need(not any(interval_overlap(a,z,c,d) for c,d in intervals),'overlapping_actual_labor')
            # Calendar commitment might be real competing work; explicit separate reconciliation is needed.
            need(not any(interval_overlap(a,z,clock(c),clock(d)) for c,d in old['occupied']),'actual_labor_overlaps_external_commitment')
            minutes=int((z-a).total_seconds()/60);integer(minutes,1,10080)
            v=dict(kind=kind,account=e['account'],minor=e['minor'],receipt=receipt,paid_at=utcstamp(t),start=utcstamp(a),end=utcstamp(z),minutes=minutes,evidence=e['evidence'],reported_at=utcstamp(after))
            reg['receipts'][receipt]=k;intervals.append((a,z));debits[e['account']]+=v['minor']
        # Retain immutable original schedule and actual history separately from active placement list.
        row.setdefault('original_placements',deepcopy(row['placements']))
        row['placements']=[x for x in row['placements'] if x['task']!=task]
        reg['items'][k]=dict(bundle=bundle,task=task,forecast_placement=deepcopy(placement),versions=[v])
        if not row['placements']:row['status']='RECONCILED'
    # No selective cancellation if a remaining task could depend on a canceled predecessor.
    need(all(not p['bundles'][bid]['placements'] for bid in unused_bundles),'cancel_all_remaining_in_bundle_or_reconcile_dependency')
    remain=held(s);need(all(clock(x['start'])>=after and clock(x['end'])<=clock(old['through']) for x in remain),'elapsed_unresolved_task_retains_hold')
    for a,w in supplied.items():
        need(w['opening']==opening[a]-debits[a],'reported_opening_does_not_reconcile')
    # Do not add time on rebase, or treat expected receipts as received.
    b=deepcopy(old);b.update(id=request['id'],as_of=utcstamp(after),accounts=deepcopy(supplied),
        available=clip_intervals(old['available'],after),occupied=clip_intervals(old['occupied'],after))
    for x in b['receipts']:
        if x['at'] is not None and clock(x['at'])<after:x['at']=None
    cap=cap_result(reg);b.update(cash_cap=max(0,cap['cash_remaining']),time_cap=max(0,cap['time_remaining']))
    basis_check(b);status=remaining_status(b,remain,cap)
    p['basis']=b;p['basis_history'].append(deepcopy(b))
    reg['windows'].append(dict(request_hash=hashval(request),basis_hash=hashval(b),debits=debits,events=deepcopy(events),caps=cap,prior_basis_hash=hashval(old)))
    return norm(s),norm(dict(**status,new_basis=b,debits=debits,changed=sorted(changed),recovery=recovery_options(s,now),qualification='DECLARED_SYNTHETIC_ONLY_NO_BANK_OR_ACTUAL_EXECUTION_VERIFICATION'))

class SettlementHistory(PortfolioHistory):
    """Single research entry point; inherited PF14 feedback remains non-authoritative."""
    def basis_body(self,s,g,owner,basis,prior):
        need(registry(port(s))['epoch'] is None,'settlement_period_requires_roll_forward_not_free_cap_reset')
        return super().basis_body(s,g,owner,basis,prior)
    def cancel_body(self,s,g,owner,bundle):
        need(not any(x['bundle']==bundle for x in registry(port(s))['items'].values()),'partially_executed_bundle_requires_explicit_settlement')
        return super().cancel_body(s,g,owner,bundle)
    def select_body(self,s,g,owner,record,prior,binding,chosen,action):
        p=port(s);terminal={x['bundle'] for x in registry(p)['items'].values()}
        need(not any(e['record']==record for bid in terminal for e in p['bundles'][bid]['selection']),'reconciled_forecast_is_immutable')
        return super().select_body(s,g,owner,record,prior,binding,chosen,action)
    def source_descriptor(self,s,owner,entry):
        need(isinstance(entry,dict) and isinstance(entry.get('tasks'),dict),'explicit_source_mapping_required')
        need(not set(entry['tasks'].values())&terminal_tasks(port(s)),'terminal_task_identity_cannot_reactivate')
        return super().source_descriptor(s,owner,entry)
    def guard(self,s):
        reg=registry(port(s))
        if reg['epoch'] is not None:
            cap=cap_result(reg)
            need(cap['cash_remaining']>=0 and cap['time_remaining']>=0,'actual_usage_exceeded_period_cap')
    def portfolio_body(self,s,g,owner,bundle,selection,replace=None):
        self.guard(s);return super().portfolio_body(s,g,owner,bundle,selection,replace)
    def preflight(self,owner,token,selection):
        try:
            # Hold a shared read snapshot to avoid a racing guard and superclass read.
            with self.lock,self.hub._lock,self.j.tx(True) as db:
                s,g,h=self.j.read(db,owner,token);self.guard(s)
                return super().preflight(owner,token,selection)
        except (ValueError,TypeError,KeyError,AttributeError,IndexError,OverflowError,sqlite3.Error) as e:return safe('UNKNOWN',reason=str(e),record_write=False)
    def settle_body(self,s,g,owner,request):
        fresh,result=transition(s,request,self.hub._clock())
        return norm(dict(owner=owner,generation=g,request=request,action=RECONCILE,state_hash=hashval(fresh),result=result)),fresh
    def settle_review(self,owner,token,request):
        try:
            with self.lock,self.j.tx() as db:
                s,g,h=self.j.read(db,owner,token);b,fresh=self.settle_body(s,g,owner,request)
                return self.issue('reconcile16',b,dict(action=RECONCILE,**b['result']))
        except (ValueError,TypeError,KeyError,AttributeError,IndexError,OverflowError,sqlite3.Error) as e:return safe('UNKNOWN',reason=str(e),record_write=False)
    def settle_accept(self,owner,token,nonce,digest,action):
        try:
            with self.lock,self.j.tx(True) as db:
                b=self.take('reconcile16',nonce,digest,owner,action);s,g,h=self.j.read(db,owner,token)
                f,fresh=self.settle_body(s,g,owner,b['request']);need(f==b,'settlement_or_journal_changed')
                n=self.j.write(db,owner,fresh,g,h,dict(kind='synthetic_settlement',review_hash=hashval(b),state_hash=b['state_hash']))
            self.items.pop(nonce,None)
            return safe('RECONCILED_REPORTED_ONLY',record_write=True,local_reservation_write=True,generation=n,remaining=b['result'])
        except (ValueError,TypeError,KeyError,AttributeError,IndexError,OverflowError,sqlite3.Error) as e:return safe('UNKNOWN',reason=str(e),record_write=False)

    def progress(self,owner,token):
        try:
            with self.lock,self.j.tx() as db:
                s,g,h=self.j.read(db,owner,token)
                return safe("PROGRESS_ONLY",record_write=False,progress=project_progress(s,self.hub._clock()))
        except (ValueError,TypeError,KeyError,AttributeError,IndexError,OverflowError,sqlite3.Error) as e:return safe("UNKNOWN",reason=str(e),record_write=False)

def project_progress(s,now):
    """Read-only progress derived by canonical task, not an inferred actual ledger."""
    p=port(s);reg=registry(p);rows=[]
    for bid,b in sorted(p['bundles'].items()):
        current={x['task']:x for x in b['placements']} if b['status']=='HELD' else {}
        items={v['task']:v for v in reg['items'].values() if v['bundle']==bid}
        tasks=[]
        for x in b.get('original_placements',b['placements']):
            key=x['task'];v=items.get(key)
            actual=v['versions'][-1] if v else None
            tasks.append(dict(task=key,forecast_minor=x['minor'],forecast_minutes=x['minutes'],
                actual_minor=actual['minor'] if actual else None,actual_minutes=actual['minutes'] if actual else None,
                state=('REPORTED_UNUSED' if actual['kind']=='UNUSED' else 'RECONCILED_DECLARED') if actual else
                    ('HELD_ELAPSED_NEEDS_CONFIRMATION' if clock(x['start'])<now else 'HELD') if key in current else b['status']))
        record_rows=[]
        for e in b['selection']:
            v=s['records'][e['record']]['versions'][e['revision']-1];obs=v['observations']
            last=obs[-1] if obs and obs[-1]['kind']!='withdraw' else None
            subset=[items.get(k) for k in e['tasks'].values()]
            conflict=[]
            # Compare only full terminal task coverage of this frozen record and matching aggregate scope.
            if last and all(subset):
                actuals=[x['versions'][-1] for x in subset]
                for field in ('minor','minutes'):
                    if last['values'][field] is not None and last['values'][field]!=sum(x[field] for x in actuals):conflict.append(field)
            record_rows.append(dict(record=e['record'],revision=e['revision'],aggregate_report_conflict_fields=conflict,
                full_task_coverage=all(subset),reported_feedback_present=last is not None))
        rows.append(dict(bundle=bid,status=b['status'],tasks=tasks,records=record_rows))
    return dict(basis_current=p['basis'] is not None and clock(p['basis']['as_of'])==now.replace(second=0,microsecond=0),
                caps=cap_result(reg) if reg['epoch'] is not None else None,bundles=rows,recovery=recovery_options(s,now),
                qualification='仅比较声明的任务实际与原预测；反馈差异待确认，不能证实真实支出或因果')
