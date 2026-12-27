"""PF19: actual closing window, explicit carry, external cash events and new caps.
Original forecast / lifetime event identities remain intact; local synthetic only.
"""
from kernel19 import *
ROLLOVER='确认旧周期完整实际、未完承诺和新周期独立资源；仅更新本地研究记录'
CLOSE_SCOPE='COMPLETE_BOUNDARY_WINDOW_AND_NEW_INDEPENDENT_CAPS_NO_UNREPORTED_MOVEMENT'
EXTERNAL_SCOPE='COMPLETE_WINDOW_INCLUDING_EXPLICIT_EXTERNAL_MOVEMENTS'
CARRY_SCOPE='CONFIRMED_REMAINDER_NO_UNREPORTED_USE_OR_UNDECLARED_CLAIM'
EXTEND_SCOPE='USER_REVISABLE_WINDOW_NO_EXTERNAL_HARD_DEADLINE_OR_FIXED_APPOINTMENT'
EXT_SCOPE='REPORTED_EXTERNAL_NOT_TASK_OR_ALREADY_REFLECTED'
MAX_EXTERNAL=24

def ext_rows(p):return p.setdefault('external19',dict(receipts={},events=[]))
def historical_external(p):return {x['id'] for b in p['basis_history'] for cat in ('holds','due','receipts','transfers') for x in b[cat]}
def used_basis_ids(p):return {b['id'] for b in p['basis_history']}|{v['body']['closing_id'] for v in p.get('period_closures',[])}
def external_apply(s,old,before,after,cash_events,settled,events):
    """Declared exact external movements; no future income promotion, no unbound transfer credit.
    All actual debits and credits share the same prefix with task movements in the caller.
    """
    need(isinstance(events,list) and len(events)<=MAX_EXTERNAL,'external_event_limit')
    p=port(s);log=ext_rows(p);l=log_init(p)
    rows={cat:{v['id']:deepcopy(v) for v in old[cat]} for cat in ('holds','due','receipts','transfers')}
    used=set(log['receipts'])|set(l['payments'])|set(l['refunds'])|historical_external(p)|set(registry(p)['receipts'])
    touched=set();new=[]
    def ident(v):
        k=econ(v);need(k not in used,'external_receipt_identity_reused');used.add(k);return k
    def timestamp(v):
        t=clock(v);need(before<t<=after,'external_event_outside_window');return t
    for e in events:
        need(isinstance(e,dict) and e.get('scope')==EXT_SCOPE,'explicit_external_scope_required')
        kind=e.get('kind');label(e['evidence'])
        if kind in ('PAY_DUE','PAY_HOLD','RECEIVE_PENDING'):
            exact(e,'kind ref receipt account minor at scope evidence')
            cat={'PAY_DUE':'due','PAY_HOLD':'holds','RECEIVE_PENDING':'receipts'}[kind]
            ref=label(e['ref']);x=rows[cat].get(ref);need(x and ref not in touched and ref not in settled,'external_source_already_used_or_unknown')
            integer(e['minor'],1);need(e['account']==x['account'] and e['minor']==x['minor'],'external_source_amount_account_mismatch')
            rid=ident(e['receipt']);t=timestamp(e['at']);delta=e['minor'] if kind=='RECEIVE_PENDING' else -e['minor']
            cash_events.append((t,e['account'],delta,rid));touched.add(ref);rows[cat].pop(ref);log['receipts'][rid]=deepcopy(e)
            if kind=='RECEIVE_PENDING':settled.add(ref)
        elif kind in ('DEPOSIT','OTHER_DEBIT'):
            exact(e,'kind receipt account minor at scope evidence')
            need(e['account'] in old['accounts'],'external_account_unbound');integer(e['minor'],1)
            rid=ident(e['receipt']);t=timestamp(e['at']);cash_events.append((t,e['account'],e['minor'] if kind=='DEPOSIT' else -e['minor'],rid));log['receipts'][rid]=deepcopy(e)
        elif kind=='TRANSFER_SETTLED':
            exact(e,'kind ref debit_receipt credit_receipt from to minor dispatch arrival scope evidence')
            ref=label(e['ref']);x=rows['transfers'].get(ref);need(x and ref not in touched,'unknown_transfer')
            integer(e['minor'],1);need(all(e[k]==x[k] for k in ('from','to','minor')),'transfer_source_mismatch')
            a,b=timestamp(e['dispatch']),timestamp(e['arrival']);need(a<b,'actual_arrival_after_dispatch_required')
            r1,r2=ident(e['debit_receipt']),ident(e['credit_receipt'])
            cash_events.extend([(a,e['from'],-e['minor'],r1),(b,e['to'],e['minor'],r2)])
            log['receipts'][r1]=deepcopy(e);log['receipts'][r2]=deepcopy(e);touched.add(ref);rows['transfers'].pop(ref)
        elif kind=='DISMISS_PROPOSED':
            exact(e,'kind ref scope evidence')
            ref=label(e['ref']);x=rows['transfers'].get(ref);need(x and x['kind']=='PROPOSED_TRANSFER' and ref not in touched,'committed_transfer_cannot_dismiss')
            touched.add(ref);rows['transfers'].pop(ref)
        else:raise ValueError('unsupported_external_event_type')
        new.append(deepcopy(e))
    need(all(clock(x['at'])>after for x in rows['due'].values()),'unsettled_elapsed_mandatory_debit')
    need(all(clock(x['dispatch'])>after for x in rows['transfers'].values()),'unsettled_or_in_transit_transfer_requires_reconciliation')
    for k in settled:rows['receipts'].pop(k,None)
    for x in rows['receipts'].values():
        if x['at'] is not None and clock(x['at'])<after:x['at']=None
    log['events'].extend(new)
    return dict(remaining={k:list(v.values()) for k,v in rows.items()},events=new)

def verify_periods(p):
    prior='GENESIS'
    for row in p.get('period_closures',[]):
        need(row['body']['prior_closure']==prior and hashval(row['body'])==row['digest'],'period_closure_integrity');prior=row['digest']
    cur=p.get('current_period19')
    need(not p.get('period_closures') or cur is not None,'closed_period_requires_current_anchor')
    if cur:
        need(cur['prior_closure']==prior and hashval(cur['anchor'])==cur['anchor_hash'],'period_anchor_integrity')
        a=cur['anchor'];need(clock(a['through'])==clock(p['basis']['through']) and clock(a['start'])<=clock(p['basis']['as_of']),'period_horizon_mismatch')
        need(p.get('period_closures') and p['period_closures'][-1]['body']['new_basis_hash']==a['opening_basis_hash'] and any(b['id']==a['id'] and hashval(b)==a['opening_basis_hash'] for b in p['basis_history']),'period_opening_anchor_mismatch')
    return prior

def period_caps(s,cutoff=None):
    p=port(s);verify_periods(p);reg=registry(p);cur=p.get('current_period19')
    raw=cap_result(reg)
    if not cur:return dict(caps=raw,lifetime=dict(cash=raw['cash_spent'],minutes=raw['time_spent']),prior_payment_refunds=0)
    a=cur['anchor'];start=clock(a['start']);end=cutoff or clock(p['basis']['as_of'])
    l=p.get('segment_log',{});gross=own_ref=old_ref=mins=0
    for v in l.get('payments',{}).values():
        t=clock(v['paid_at'])
        if start<t<=end:gross+=v['versions'][-1]['minor']
    for r in l.get('refunds',{}).values():
        if start<clock(r['at'])<=end:
            root=l['payments'][r['ref_payment']]
            if clock(root['paid_at'])<=start:old_ref+=r['minor']
            else:own_ref+=r['minor']
    for v in l.get('work',{}).values():
        x,z=clock(v['start']),clock(v['end'])
        if start<=x<z<=end:mins+=v['minutes']
    spent=gross-own_ref
    caps=dict(cash_spent=spent,time_spent=mins,cash_remaining=a['cash_cap']-spent,time_remaining=a['time_cap']-mins)
    need(spent>=0 and raw['cash_spent']==a['lifetime_cash_at_start']+spent-old_ref and raw['time_spent']==a['lifetime_minutes_at_start']+mins,'period_event_lifetime_mismatch')
    need(raw['cash_remaining']==caps['cash_remaining'] and raw['time_remaining']==caps['time_remaining'],'period_effective_cap_mismatch')
    return dict(caps=caps,lifetime=dict(cash=raw['cash_spent'],minutes=raw['time_spent']),prior_payment_refunds=old_ref,current_period=a['id'])

def prep_period(s,req):
    """Translate lifetime cap into current cap without rewriting any item or historical observation.
    Prior-period refund affects current reported bank balance, not the fresh spending allowance.
    """
    p=port(s);verify_periods(p);need(req['id'] not in used_basis_ids(p),'historical_window_identity_reused')
    cur=p.get('current_period19')
    if cur:
        period_caps(s);anchor=cur['anchor'];start=clock(anchor['start']);l=p['segment_log']
        prior_refund=0
        for e in req['cash']:
            if e.get('kind')=='CORRECT_PAYMENT':
                root=l['payments'].get(e['receipt']);need(root and clock(root['paid_at'])>start,'closed_period_correction_requires_separate_restatement')
            if e.get('kind')=='REFUND':
                root=l['payments'].get(e['ref_payment'])
                if root and clock(root['paid_at'])<=start:integer(e['minor'],1);prior_refund+=e['minor']
        registry(p)['epoch']['cash_cap']-=prior_refund
    return s

def amended_source(s,k,snap):
    chain=port(s).get('period_windows',{}).get(k,[]);old='GENESIS';last=None
    for row in chain:
        body=row['body'];need(row['digest']==hashval(body) and body['prior']==old and body['task']==pair(k) and body['source_digest']==snap['digest'],'window_revision_integrity')
        old=row['digest'];last=body
    return last

def edge_set19(s,snaps):
    rules,edges=edge_set(s,snaps)
    for k,rule in rules.items():
        v=amended_source(s,k,snaps[pair(k)[0]])
        if v is not None:rule['windows']=[deepcopy(v['window'])]
    return rules,edges

def validate_carry(s,carry,new_basis,snaps):
    p=port(s);acts=active(s);need(isinstance(carry,list) and len(carry)==len(acts)<=MAX_TASKS,'exact_active_carry_coverage')
    rules,_=edge_set19(s,snaps);seen=set();changes=[]
    for e in carry:
        exact(e,'task scope account minor minutes window');k=ref_key(e['task'])
        need(k in acts and k not in seen and e['scope']==CARRY_SCOPE,'explicit_unique_carry_identity')
        seen.add(k);x=acts[k]['placement']
        need(type(e['minor'])is int and type(e['minutes'])is int and all(e[f]==x[f] for f in ('account','minor','minutes')),'carry_amount_or_time_changed')
        snap=snaps[pair(k)[0]];need(k in rules,'carry_original_source_required')
        w=e['window']
        if w is not None:
            exact(w,'release deadline scope evidence');need(w['scope']==EXTEND_SCOPE,'explicit_user_revisable_window_required');label(w['evidence'])
            a,z=clock(w['release']),clock(w['deadline']);begin,end=clock(new_basis['as_of']),clock(new_basis['through'])
            need(begin<=a<z<=end and (a-begin).total_seconds()%900==0 and (z-begin).total_seconds()%900==0,'new_window_outside_period_or_grid')
            hist=p.setdefault('period_windows',{}).setdefault(k,[])
            body=dict(task=e['task'],prior=hist[-1]['digest'] if hist else 'GENESIS',source_digest=snap['digest'],period_basis=new_basis['id'],
                    evidence=w['evidence'],scope=w['scope'],window=dict(release=utcstamp(a),deadline=utcstamp(z),available=deepcopy(new_basis['available']),occupied=deepcopy(new_basis['occupied'])))
            row=dict(body=body,digest=hashval(body));hist.append(row);changes.append(row)
        p['bundles'][pair(k)[0]].setdefault('source_snapshot',deepcopy(snap))
    need(seen==set(acts),'unreported_active_remainder')
    return changes

def envelopes(s):
    w=deepcopy(s);originals={}
    for bid,b in port(w)['bundles'].items():
        if b.get('replan_witness'):
            true=deepcopy(b['original_placements']);originals[bid]=true
            for q in b['original_placements']:
                v=b['replan_witness'].get(q['task'])
                if v:q.update(start=utcstamp(min(clock(q['start']),clock(v['start']))),end=utcstamp(max(clock(q['end']),clock(v['end']))))
    return w,originals
def restore(s,originals):
    p=port(s)
    for bid,orig in originals.items():
        p['bundles'][bid]['original_placements']=orig
        for x in orig:
            v=registry(p)['items'].get(uid(bid,x['task']))
            if v:v['forecast_placement']=deepcopy(x)

def audit_actual(before,after):
    p=port(after);old=port(before).get('segment_log',{}).get('work',{});acts=active(before)
    new=p.get('segment_log',{}).get('work',{})
    snaps={bid:row['source_snapshot'] for bid,row in p['bundles'].items() if 'source_snapshot' in row and row['status'] in ('HELD','RECONCILED')}
    _,edges=edge_set19(after,snaps);alerts=[];calendar=[]
    for wid,v in sorted(new.items()):
        if wid in old or v.get('legacy'):continue
        for a,z in sorted(edges):
            if z==v['task_key'] and state_of(before,a)!='COMPLETE':
                alerts.append(dict(work_segment=wid,predecessor=pair(a),successor=pair(z),status='PREDECESSOR_COMPLETION_UNPROVEN_AT_WORK_START'))
        x=acts.get(v['task_key'],{}).get('placement')
        if not x or x.get('schedule_status')=='UNSCHEDULED' or not (clock(x['start'])<=clock(v['start'])<clock(v['end'])<=clock(x['end'])):
            calendar.append(dict(work_segment=wid,task=pair(v['task_key']),status='REPORTED_WORK_OUTSIDE_CURRENT_WITNESS'))
    if alerts:p.setdefault('actual_dependency_alerts',[]).extend(alerts)
    if calendar:p.setdefault('actual_calendar_alerts19',[]).extend(calendar)
    return alerts,calendar

def remaining19(s):
    r=remaining17(s);r.update(period_caps(s));return r

def run_advance(s,req,now,*,closing=False,external=None):
    work,orig=envelopes(s);prep_period(work,req)
    fn=None if external is None else lambda st,b,a,z,cash,settled:external_apply(st,b,a,z,cash,settled,external)
    fresh,result=segment_kernel(work,req,now,closing=closing,external_fn=fn);restore(fresh,orig)
    a,c=audit_actual(s,fresh)
    if closing:return fresh,dict(result,**period_caps(fresh,now.replace(second=0,microsecond=0)),actual_dependency_alerts=a,actual_calendar_alerts=c)
    p=port(fresh)
    if external is not None:
        combined=hashval(dict(core=req,external=external))
        p['segment_log']['windows'][-1].update(external=deepcopy(external),combined_request_hash=combined)
        registry(p)['windows'][-1].update(combined_request_hash=combined,kind='SEGMENTS19_EXTERNAL')
    invalid=invalidate_kernel(fresh,now,edge_resolver=edge_set19)
    status=remaining19(fresh)
    return norm(fresh),norm(dict(result,**status,recovery=recovery18(fresh,now),invalidated_schedules=invalid,actual_dependency_alerts=a,actual_calendar_alerts=c))

def rollover_transition(s,req,now,snaps):
    """All-or-nothing old-window closure + fresh independent cap + all remaining obligations."""
    exact(req,'scope closing external next_basis carry');need(req['scope']==CLOSE_SCOPE,'explicit_complete_boundary_scope_required')
    old=port(s)['basis'];need(old is not None and clock(old['through'])==now.replace(second=0,microsecond=0),'exact_boundary_required')
    bs=deepcopy(req['next_basis']);basis_check(bs);close=req['closing'];need(clock(bs['as_of'])==clock(old['through']) and clock(close['as_of'])==clock(bs['as_of']),'adjacent_period_required')
    need(bs['id']!=close['id'] and bs['id'] not in used_basis_ids(port(s)),'basis_identity_reused')
    need(bs['accounts']==close['accounts'] and set(bs['accounts'])==set(old['accounts']) and bs['calendar']==old['calendar'] and bs['currency']==old['currency'],'same_boundary_cash_and_resources_required')
    need(all(bs['accounts'][a]['reserve']==old['accounts'][a]['reserve'] for a in old['accounts']),'reserve_floor_change_requires_separate_protocol')
    fresh,res=run_advance(s,close,now,closing=True,external=req['external']);p=port(fresh);reg=registry(p)
    # External holds / pending receipts not evidenced as settled must remain exactly.
    remaining=res['remaining_external']['remaining'];ids=historical_external(p)|set(ext_rows(p)['receipts'])|set(reg['receipts'])
    for cat in ('holds','due','receipts','transfers'):
        retained={x['id']:x for x in remaining[cat]};proposed={x['id']:x for x in bs[cat]}
        need(set(retained)<=set(proposed) and all(norm(proposed[k])==norm(v) for k,v in retained.items()),'unsettled_external_obligation_or_receipt_dropped_or_changed')
        need(not (set(proposed)-set(retained))&ids,'historical_external_identity_reuse')
    # Snapshots from pre-close contain every potentially carried original; filter completed bundles.
    snaps={k:v for k,v in snaps.items() if p['bundles'][k]['status']=='HELD'}
    need(set(snaps)=={v['bundle'] for v in active(fresh).values()},'carry_source_coverage')
    amended=validate_carry(fresh,req['carry'],bs,snaps)
    previous=verify_periods(p);lifetime=res['lifetime'];body=dict(closing_id=close['id'],prior_closure=previous,old_basis_hash=hashval(old),
      old_epoch=deepcopy(reg['epoch']),period_anchor=deepcopy(p.get('current_period19')),boundary=utcstamp(now.replace(second=0,microsecond=0)),
      caps=deepcopy(res['caps']),lifetime=deepcopy(lifetime),prior_payment_refunds=res['prior_payment_refunds'],
      closing_accounts=deepcopy(close['accounts']),remaining_external=remaining,remaining_tasks=deepcopy(req['carry']),closing_request_hash=hashval(close),
      request_hash=hashval(req),new_basis_hash=hashval(bs),new_window_digests=[v['digest'] for v in amended])
    row=dict(body=body,digest=hashval(body));p.setdefault('period_closures',[]).append(row)
    # Raw PF16 totals are lifetime. Explicit effective caps yield exact remaining current-period capacity.
    anchor=dict(id=bs['id'],start=bs['as_of'],through=bs['through'],cash_cap=bs['cash_cap'],time_cap=bs['time_cap'],
        lifetime_cash_at_start=lifetime['cash'],lifetime_minutes_at_start=lifetime['minutes'],opening_basis_hash=hashval(bs))
    p['current_period19']=dict(anchor=anchor,anchor_hash=hashval(anchor),prior_closure=row['digest'])
    reg['epoch']=dict(basis=bs['id'],cash_cap=bs['cash_cap']+lifetime['cash'],time_cap=bs['time_cap']+lifetime['minutes'],through=bs['through'])
    p['basis']=bs;p['basis_history'].append(deepcopy(bs))
    combined=hashval(req);p['segment_log']['windows'].append(dict(kind='PERIOD_CLOSE19',request_hash=combined,request=close,external=deepcopy(req['external']),basis_hash=hashval(bs),old_basis_hash=hashval(old),closed_digest=row['digest'],settled_pending_ids=res['settled_pending_ids']))
    reg['windows'].append(dict(kind='PERIOD_CLOSE19',request_hash=combined,basis_hash=hashval(bs),closed_digest=row['digest'],caps=deepcopy(res['caps'])))
    status=remaining19(fresh)
    return norm(fresh),norm(dict(closed=row,closing_actual=res,new_basis=bs,new_period=status,window_revisions=amended,qualification='SYNTHETIC_BOUNDARY_ONLY_NO_BANK_OR_REAL_EXECUTION'))

def boundary_draft(s,g,text,now):
    """Only a typed next-cap draft, reusing PF17 exact units. No guessed future cash or time."""
    from intake import clauses,exact_clause
    p=port(s);b=p['basis'];verify_periods(p);need(b is not None,'basis_required')
    need(isinstance(text,str) and 1<=len(text)<=400,'boundary_text_length')
    fields=[];unknown=[]
    prefixes={'下期预算不超过':('cash_cap','剩余费用不超过'),'下期工时不超过':('time_cap','剩余工时不超过')}
    for clause,a,z in clauses(text):
        match=None
        for prefix,(role,old_prefix) in prefixes.items():
            if clause.startswith(prefix):
                try:v=exact_clause(old_prefix+clause[len(prefix):])
                except ValueError:v=None
                if v:
                    q=v['quantity_span'];offset=len(prefix)-len(old_prefix)
                    match=dict(role=role,value=v['value'],unit=v['unit'],span=[a,z],quantity_span=[a+q[0]+offset,a+q[1]+offset])
                break
        if match:fields.append(match)
        elif clause!='结转下个周期':unknown.append(dict(span=[a,z],text=clause))
    counts={k:sum(v['role']==k for v in fields) for k in ('cash_cap','time_cap')}
    caps={v['role']:v['value'] for v in fields if counts[v['role']]==1}
    valid=not unknown and counts==dict(cash_cap=1,time_cap=1) and caps.get('time_cap',10081)<=10080
    acts=active(s);cash=sum(v['placement']['minor'] for v in acts.values());mins=sum(v['placement']['minutes'] for v in acts.values())
    return safe('DRAFT_ONLY' if valid else 'NEEDS_CLARIFICATION',source_hash=hashval(text),generation=g,basis_hash=hashval(b),fields=fields,unknown=unknown,
        last_confirmed=dict(as_of=b['as_of'],accounts=b['accounts']),boundary=b['through'],at_boundary=clock(b['through'])==now.replace(second=0,microsecond=0),
        current_remaining=[dict(task=pair(k),account=v['placement']['account'],minor=v['placement']['minor'],minutes=v['placement']['minutes']) for k,v in sorted(acts.items())],
        external_to_reconcile={k:deepcopy(b[k]) for k in ('holds','due','receipts','transfers')},
        conditional_only=dict(proposed_caps=caps,existing_remaining_if_unchanged=dict(cash=cash,time=mins),pending_not_available=True),
        question='请核对期末实际收支和工时，以及下期可用日期和仍需保留的任务。' if valid else '请明确下期预算上限与工时上限；未识别内容需核对。',record_write=False)

class PeriodHistory(UnifiedHistory):
    def guard(self,s):
        verify_periods(port(s))
        if registry(port(s))['epoch'] is not None:period_caps(s)
        return super().guard(s)
    def basis_body(self,s,g,owner,basis,prior):
        need(port(s)['basis'] is None,'existing_basis_requires_advance_or_rollover')
        return super().basis_body(s,g,owner,basis,prior)
    def advance_body(self,s,g,owner,req):
        verify_periods(port(s));core=req;external=None
        if isinstance(req,dict) and 'external' in req:
            exact(req,'id prior as_of scope accounts cash work updates external');need(req['scope']==EXTERNAL_SCOPE,'explicit_external_window_scope_required')
            core={k:v for k,v in req.items() if k!='external'};core['scope']=WINDOW;external=req['external']
        f,r=run_advance(s,core,self.hub._clock(),external=external)
        return norm(dict(owner=owner,generation=g,request=req,action=ADVANCE,state_hash=hashval(f),result=r)),f
    def report_body(self,s,g,owner,text,confirm):
        req,evidence=compile_report(s,g,text,confirm,self.hub._clock());f,r=run_advance(s,req,self.hub._clock())
        clean={**evidence,'target':{k:v for k,v in evidence['target'].items() if k!='text'},'fields':[{k:v for k,v in x.items() if k!='text'} for x in evidence['fields']]}
        port(f).setdefault('report_bindings',[]).append(dict(request_id=req['id'],evidence=clean))
        return norm(dict(owner=owner,generation=g,text=text,confirmation=confirm,request=req,evidence=evidence,action=REPORT18,state_hash=hashval(f),result=r)),f
    def replan_body(self,s,g,owner,req):
        verify_periods(port(s))
        f,r=replan_kernel(s,req,self.hub._clock(),self.snapshots(s,owner),edge_resolver=edge_set19)
        if registry(port(s))['epoch'] is not None:r.update(period_caps(s))
        return norm(dict(owner=owner,generation=g,request=req,action=REPLAN,state_hash=hashval(f) if f else None,result=r)),f
    def progress(self,owner,token):
        try:
            with self.lock,self.j.tx(True) as db:
                s,g,h=self.j.read(db,owner,token);verify_periods(port(s));result=SegmentHistory.progress(self,owner,token)
                if result['status']=='PROGRESS_ONLY' and registry(port(s))['epoch'] is not None:
                    result['progress']['resources']=remaining19(s);result['progress']['recovery']=recovery18(s,self.hub._clock());result['progress']['actual_dependency_alerts']=deepcopy(port(s).get('actual_dependency_alerts',[]));result['progress']['closed_periods']=deepcopy(port(s).get('period_closures',[]));result['progress']['actual_calendar_alerts']=deepcopy(port(s).get('actual_calendar_alerts19',[]))
                return result
        except (ValueError,TypeError,KeyError,AttributeError,IndexError,OverflowError,sqlite3.Error) as e:return safe('UNKNOWN',reason=str(e),record_write=False)
    def rollover_draft(self,owner,token,text):
        try:
            with self.lock,self.j.tx() as db:
                s,g,h=self.j.read(db,owner,token);return boundary_draft(s,g,text,self.hub._clock())
        except (ValueError,TypeError,KeyError,AttributeError,IndexError,OverflowError,sqlite3.Error) as e:return safe('UNKNOWN',reason=str(e),record_write=False)
    def rollover_body(self,s,g,owner,req):
        core=req;binding=None
        if isinstance(req,dict) and 'source' in req:
            exact(req,'scope closing external next_basis carry source')
            src=req['source'];exact(src,'text source_hash generation basis_hash');d=boundary_draft(s,g,src['text'],self.hub._clock())
            need(d['status']=='DRAFT_ONLY' and all(src[k]==d[k] for k in ('source_hash','generation','basis_hash')) and type(src['generation'])is int,'stale_or_ambiguous_boundary_source')
            need(all(req['next_basis'][v['role']]==v['value'] for v in d['fields']),'boundary_caps_differ_from_source')
            binding={k:d[k] for k in ('source_hash','generation','basis_hash','fields')}
            core={k:v for k,v in req.items() if k!='source'}
        f,r=rollover_transition(s,core,self.hub._clock(),self.snapshots(s,owner))
        if binding:
            port(f).setdefault('period_text_bindings',[]).append(dict(closed_digest=r['closed']['digest'],**binding))
            r['source_binding']=binding
        return norm(dict(owner=owner,generation=g,request=req,action=ROLLOVER,state_hash=hashval(f),result=r)),f
    def rollover_review(self,owner,token,req):
        try:
            with self.lock,self.hub._lock,self.j.tx() as db:
                s,g,h=self.j.read(db,owner,token);b,f=self.rollover_body(s,g,owner,req)
                return self.issue('rollover19',b,dict(action=ROLLOVER,**b['result']))
        except (ValueError,TypeError,KeyError,AttributeError,IndexError,OverflowError,sqlite3.Error) as e:return safe('UNKNOWN',reason=str(e),record_write=False)
    def rollover_accept(self,owner,token,nonce,digest,action):
        try:
            with self.lock,self.hub._lock,self.j.tx(True) as db:
                b=self.take('rollover19',nonce,digest,owner,action);s,g,h=self.j.read(db,owner,token)
                fresh,f=self.rollover_body(s,g,owner,b['request']);need(fresh==b,'boundary_or_journal_changed')
                n=self.j.write(db,owner,f,g,h,dict(kind='synthetic_period_rollover19',review_hash=hashval(b),state_hash=b['state_hash'],closure=b['result']['closed']['digest']))
            self.items.pop(nonce,None);return safe('PERIOD_RECORDED_RESEARCH_ONLY',record_write=True,local_reservation_write=True,generation=n,result=b['result'])
        except (ValueError,TypeError,KeyError,AttributeError,IndexError,OverflowError,sqlite3.Error) as e:return safe('UNKNOWN',reason=str(e),record_write=False)
