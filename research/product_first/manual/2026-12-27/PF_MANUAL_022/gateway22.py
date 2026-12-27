"""PF21 retrospective recovery: one confirmed batch, exact month boundaries, no inferred outcomes.
Synthetic local research only. Historical PF20/other journal modes remain untouched.
"""
from kernel22 import *
from flows import overdue_status22 as overdue_status
GAP_SCOPE='CONFIRMED_COMPLETE_RETROSPECTIVE_CASH_WORK_STATUS_COVERAGE_NO_UNREPORTED_USE'
GAP_ACTION='确认补录期间全部实际与未完承诺，按原月份核算并刷新当前日程'
RECON_CAP='RETROSPECTIVE_USER_DECLARED_CAP_NOT_EX_ANTE'
CURRENT_CAP='CURRENT_BOUNDARY_CAP'
NO_CAP='NO_NEW_CAP'
MAX_STEPS=5
MAX_GAP_DAYS=120

def recovery_boundaries(budget,now):
    """Exact month ends before/equal now, followed by now iff it is not a boundary."""
    a,end=calendar_month(budget);need(now>=a,'now_before_month')
    ends=[];offset=timezone(timedelta(minutes=budget['offset_minutes']))
    while end<=now:
        ends.append(end)
        need(len(ends)<=MAX_STEPS,'recovery_step_limit')
        local=end.astimezone(offset);y,m=(local.year+1,1) if local.month==12 else (local.year,local.month+1)
        end=datetime(y,m,1,tzinfo=offset).astimezone(timezone.utc)
    if not ends or ends[-1]!=now:ends.append(now)
    need(len(ends)<=MAX_STEPS,'recovery_step_limit')
    return ends

def check_recovery(p):
    """Bind recovery receipts to existing PF20 transition digests, basis adjacency and exact coverage."""
    check20(p)
    hist={hashval(x):i for i,x in enumerate(p['basis_history'])}
    transitions={x['digest']:x['body'] for x in p.get('window_rolls20',[])+p.get('budget_closures20',[])}
    previous='GENESIS';ids=set();prior_idx=-1;linked=set();prior_recorded=None
    for row in p.get('recoveries21',[]):
        b=row['body'];need(row['digest']==hashval(b) and b['prior']==previous and b['id'] not in ids,'recovery_chain_integrity')
        ids.add(b['id']);previous=row['digest'];recorded=clock(b['recorded_at'])
        need(prior_recorded is None or recorded>=prior_recorded,'recovery_recording_order')
        prior_recorded=recorded
        need(b['scope']==GAP_SCOPE and b['steps'] and len(b['steps'])<=MAX_STEPS,'recovery_receipt_scope')
        begin=hist.get(b['start_basis_hash'],-1);need(begin>=0 and begin>=prior_idx,'recovery_basis_order')
        need(clock(p['basis_history'][begin]['as_of'])==clock(b['from']) and clock(p['basis_history'][begin]['through'])==clock(b['missed_through']) and recorded>clock(b['missed_through']),'recovery_start_anchor')
        ix=begin
        for step in b['steps']:
            tr=transitions.get(step['transition_digest']);need(tr and step['transition_digest'] not in linked,'recovery_transition_identity')
            linked.add(step['transition_digest'])
            need(tr['old_basis_hash']==step['old_basis_hash'] and tr['new_basis_hash']==step['new_basis_hash'] and tr['request_hash']==step['transition_request_hash'],'recovery_transition_binding')
            need(hist[step['old_basis_hash']]==ix and hist[step['new_basis_hash']]==ix+1,'recovery_transition_adjacent')
            ix+=1;nb=p['basis_history'][ix];old=p['basis_history'][ix-1]
            need(clock(step['effective_cutoff'])==clock(nb['as_of']) and clock(step['from'])==clock(old['as_of'])<clock(nb['as_of'])<=recorded,'recovery_step_coverage')
            need((step['budget_provenance'] == NO_CAP and 'anchor' not in tr) or (step['budget_provenance']==(CURRENT_CAP if clock(nb['as_of'])==recorded else RECON_CAP) and 'anchor' in tr),'recovery_cap_provenance')
            need(clock(nb['as_of'])==recorded or (not nb['available'] and step['historical_checkpoint'] is True),'no_backdated_schedule_capacity')
        need(clock(p['basis_history'][ix]['as_of'])==recorded==clock(b['through']) and b['end_basis_hash']==hashval(p['basis_history'][ix]),'recovery_final_observed_cutoff')
        prior_idx=ix
    # Each recovery window log must reference exactly one recorded step. Prevent orphaned historical entries.
    tagged=[x for x in p['segment_log']['windows'] if 'recovery21' in x]
    need(len(tagged)==len(linked) and {x['transition_digest'] for x in tagged}==linked,'recovery_log_coverage')
    bydig={step['transition_digest']:(r['body'],step) for r in p.get('recoveries21',[]) for step in r['body']['steps']}
    for e in tagged:
        row,st=bydig[e['transition_digest']]
        need(e['recovery21']==row['id'] and e['actual_recorded_at']==row['recorded_at'] and e['historical_cutoff']==st['effective_cutoff'] and hashval(e['request'])==st['core_hash'] and hashval(e['external'])==st['external_hash'],'recovery_log_provenance')
    overdue_status(p)
    return previous

def gap_info(s,now):
    p=port(s);check_recovery(p);b=p['basis'];now=now.replace(second=0,microsecond=0)
    previous=clock(b['as_of']);through=clock(b['through']);missed=now>through
    target={'from':b['as_of'],'last_window_through':b['through'],'requested_as_of':utcstamp(now)}
    if not missed:return dict(mode='NO_MISSED_HORIZON',**target)
    elapsed=int((now-previous).total_seconds()/60);within=now-previous<=timedelta(days=MAX_GAP_DAYS)
    grid=(now-previous).total_seconds()%900==0
    cuts=recovery_boundaries(anchor20(p)['budget'],now) if within else []
    tz=timezone(timedelta(minutes=anchor20(p)['budget']['offset_minutes']))
    local_cuts=[t.astimezone(tz) for t in cuts]
    return dict(mode='RECOVERY_REQUIRED' if within and grid else 'RECOVERY_OUT_OF_SCOPE',**target,elapsed_minutes=elapsed,
        required_cutoffs=[utcstamp(t) for t in cuts],budget_boundary_count=sum(t.day==1 and t.hour==0 and t.minute==0 for t in local_cuts),
        last_confirmed_accounts=deepcopy(b['accounts']),last_confirmed_caps=caps20(s)['caps'],overdue_obligations=overdue_status(p),cash_flows22=flow_view22(p),active_tasks=deepcopy(remaining20(s)['held']),external={k:deepcopy(b[k]) for k in ('holds','due','receipts','transfers')},
        current_balance=None,current_task_completion=None,current_free_capacity=None,can_reserve_new=False,
        question='请一次确认缺失期间各月实际收支、工时、任务状态及未完承诺，并提供今天可用时间。若有不清楚的记录，保留未知，先不释放资源。')

def recovery_transition(s,req,now,snaps,*,partial=False):
    p=port(s);prior=check_recovery(p)
    exact(req,'id scope basis_hash steps')
    label(req['id']);need(req['scope']==GAP_SCOPE,'complete_retrospective_coverage_required')
    need(req['id'] not in {r['body']['id'] for r in p.get('recoveries21',[])},'recovery_id_reused')
    now=now.replace(second=0,microsecond=0);old=p['basis'];start=clock(old['as_of'])
    need(req['basis_hash']==hashval(old),'stale_recovery_basis')
    need(now>clock(old['through']) and now-start<=timedelta(days=MAX_GAP_DAYS),'missed_window_or_gap_bound_required')
    ends=recovery_boundaries(anchor20(p)['budget'],now)
    need((now-start).total_seconds()%900==0,'recovery_cutoff_grid')
    need(isinstance(req['steps'],list) and (0<len(req['steps'])<len(ends) if partial else len(req['steps'])==len(ends)),'exact_month_cutoff_coverage')
    f=deepcopy(s);receipts=[];summaries=[]
    for i,(step,cut) in enumerate(zip(req['steps'],ends)):
        exact(step,'transition budget_provenance')
        q=step['transition'];fp=port(f);b=fp['basis'];_,month_end=calendar_month(anchor20(fp)['budget'])
        close=cut==month_end;historical=cut<now
        need(step['budget_provenance']==(RECON_CAP if historical else CURRENT_CAP) if close else step['budget_provenance']==NO_CAP,'explicit_retrospective_budget_provenance')
        need(clock(q['closing']['as_of'])==cut,'exact_recovery_cutoff')
        # Recovered actuals may have occurred outside an old witness; new schedule decisions cannot be backdated.
        need(all(e['status']!='PARTIAL' or e['remaining']['schedule']=='UNSCHEDULED' for e in q['closing']['updates']),'retrospective_remainder_must_be_unscheduled')
        if historical:
            need(q['next_window']['available']==[],'historical_availability_not_inferred')
            need(all(v['window'] is None for v in q['carry']),'no_backdated_deadline_revision')
        # One closing request has exact event and remainder coverage; underlying checks retain all unknown obligations.
        f,r=shift22_gap(f,q,cut,snaps,month_close=close,recorded_at=now);fp=port(f)
        snaps={k:v for k,v in snaps.items() if fp['bundles'][k]['status']=='HELD'}
        tr=r['transition'];log=fp['segment_log']['windows'][-1]
        log.update(recovery21=req['id'],actual_recorded_at=utcstamp(now),historical_cutoff=utcstamp(cut))
        receipts.append(dict(from_=b['as_of'],effective_cutoff=utcstamp(cut),historical_checkpoint=historical,budget_provenance=step['budget_provenance'],
            old_basis_hash=hashval(b),new_basis_hash=hashval(fp['basis']),transition_digest=tr['digest'],transition_request_hash=hashval(q),core_hash=hashval(q['closing']),external_hash=hashval(q['external'])))
        receipts[-1]['from']=receipts[-1].pop('from_')
        summaries.append(dict(effective_cutoff=utcstamp(cut),budget_provenance=step['budget_provenance'],month_closed=close,
            closed_or_current_usage=r['closing_actual']['caps'],closing_balances=r['closing_actual']['closing_accounts'],lifetime=r['closing_actual']['lifetime'],cash_flows22=r['resources']['cash_flows22'],
            dependency_alerts=r['closing_actual']['actual_dependency_alerts'],calendar_alerts=r['closing_actual']['actual_calendar_alerts']))
    if partial:
        # Validated historical prefix for user review only. No proposed state, current balance,
        # suggested release, nonce, or commit path is returned; unknown later periods remain unknown.
        return None,norm(dict(checkpoints=summaries,covered_through=receipts[-1]['effective_cutoff'],
            missing_cutoffs=[utcstamp(t) for t in ends[len(receipts):]],current_balance=None,current_task_completion=None,
            current_free_capacity=None,can_reserve_new=False,qualification='PROVISIONAL_PREFIX_ONLY_NOT_SAVED'))
    fp=port(f)
    body=dict(id=req['id'],prior=prior,scope=GAP_SCOPE,recorded_at=utcstamp(now),through=utcstamp(now),missed_through=old['through'],
        start_basis_hash=hashval(old),end_basis_hash=hashval(fp['basis']),request_hash=hashval(req),steps=receipts)
    body['from']=old['as_of']
    row=dict(body=body,digest=hashval(body));fp.setdefault('recoveries21',[]).append(row)
    check_recovery(fp)
    status=remaining20(f);status['overdue_obligations']=overdue_status(fp);status['cash_flows22']=flow_view22(fp);return norm(f),norm(dict(recovery=row,checkpoints=summaries,resources=status,qualification='USER_DECLARED_RETROSPECTIVE_ONLY_NOT_CONTEMPORANEOUS_OR_BANK_VERIFIED'))

class FlowHistory(MonthlyHistory):
    """All writes are gated by owner/generation/nonce/action and a single actual-time replay."""
    def flow_draft(self,owner,token):
        try:
            with self.lock,self.j.tx() as db:
                s,g,h=self.j.read(db,owner,token);p=port(s);check_recovery(p)
                return safe('DRAFT_ONLY',record_write=False,generation=g,basis_hash=hashval(p['basis']),**flow_actions22(p,self.hub._clock()))
        except (ValueError,TypeError,KeyError,AttributeError,IndexError,OverflowError,sqlite3.Error) as e:return safe('UNKNOWN',reason=str(e),record_write=False)
    def recovery_draft(self,owner,token):
        try:
            with self.lock,self.j.tx() as db:
                s,g,h=self.j.read(db,owner,token)
                return safe('DRAFT_ONLY',record_write=False,generation=g,basis_hash=hashval(port(s)['basis']),**gap_info(s,self.hub._clock()))
        except (ValueError,TypeError,KeyError,AttributeError,IndexError,OverflowError,sqlite3.Error) as e:return safe('UNKNOWN',reason=str(e),record_write=False)
    def recovery_partial(self,owner,token,req):
        try:
            with self.lock,self.hub._lock,self.j.tx() as db:
                s,g,h=self.j.read(db,owner,token)
                f,r=recovery_transition(s,req,self.hub._clock(),self.snapshots(s,owner),partial=True)
                need(f is None,'partial_has_no_commit_state')
                return safe('PARTIAL_RECOVERY_PREVIEW_ONLY',record_write=False,generation=g,**r)
        except (ValueError,TypeError,KeyError,AttributeError,IndexError,OverflowError,sqlite3.Error) as e:return safe('UNKNOWN',reason=str(e),record_write=False)
    def window_draft(self,owner,token):
        try:
            with self.lock,self.j.tx() as db:
                s,g,h=self.j.read(db,owner,token)
                if month_active(port(s)) and self.hub._clock().replace(second=0,microsecond=0)>clock(port(s)['basis']['through']):
                    return safe('DRAFT_ONLY',record_write=False,generation=g,basis_hash=hashval(port(s)['basis']),**gap_info(s,self.hub._clock()))
            return super().window_draft(owner,token)
        except (ValueError,TypeError,KeyError,AttributeError,IndexError,OverflowError,sqlite3.Error) as e:return safe('UNKNOWN',reason=str(e),record_write=False)
    def verify_recovery_if_month(self,s):
        if month_active(port(s)):check_recovery(port(s))
    def month_body(self,s,g,owner,kind,req):
        self.verify_recovery_if_month(s)
        if kind=='open20':f,r=initialize_month(s,req,self.hub._clock());action=MONTH_OPEN
        elif kind=='shift20':f,r=shift22(s,req,self.hub._clock(),self.snapshots(s,owner));action=WINDOW_SHIFT
        elif kind=='close20':f,r=shift22(s,req,self.hub._clock(),self.snapshots(s,owner),month_close=True);action=MONTH_CLOSE
        else:raise ValueError('unknown_month_action')
        return norm(dict(owner=owner,generation=g,kind=kind,request=req,action=action,state_hash=hashval(f),result=r)),f
    def advance_body(self,s,g,owner,req):
        self.verify_recovery_if_month(s)
        if not month_active(port(s)):return super().advance_body(s,g,owner,req)
        core=req;external=None
        if isinstance(req,dict) and 'external' in req:
            exact(req,'id prior as_of scope accounts cash work updates external');need(req['scope']==EXTERNAL_SCOPE,'explicit_external_window_scope_required')
            core={k:v for k,v in req.items() if k!='external'};core['scope']=WINDOW;external=req['external']
        f,r=run22(s,core,self.hub._clock(),external=external)
        return norm(dict(owner=owner,generation=g,request=req,action=ADVANCE,state_hash=hashval(f),result=r)),f
    def report_body(self,s,g,owner,text,confirm):
        self.verify_recovery_if_month(s)
        if not month_active(port(s)):return super().report_body(s,g,owner,text,confirm)
        req,e=compile_report(s,g,text,confirm,self.hub._clock());f,r=run22(s,req,self.hub._clock())
        clean={**e,'target':{k:v for k,v in e['target'].items() if k!='text'},'fields':[{k:v for k,v in x.items() if k!='text'} for x in e['fields']]}
        port(f).setdefault('report_bindings',[]).append(dict(request_id=req['id'],evidence=clean))
        return norm(dict(owner=owner,generation=g,text=text,confirmation=confirm,request=req,evidence=e,action=REPORT18,state_hash=hashval(f),result=r)),f
    def replan_body(self,s,g,owner,req):
        self.verify_recovery_if_month(s)
        return super().replan_body(s,g,owner,req)
    def portfolio_body(self,s,g,owner,bundle,selection,replace=None):
        self.verify_recovery_if_month(s)
        if month_active(port(s)):need(not overdue_status(port(s))['active'],'known_overdue_mandatory_payment_blocks_new_commitments')
        return super().portfolio_body(s,g,owner,bundle,selection,replace)
    def recovery_body(self,s,g,owner,req):
        f,r=recovery_transition(s,req,self.hub._clock(),self.snapshots(s,owner))
        return norm(dict(owner=owner,generation=g,request=req,action=GAP_ACTION,state_hash=hashval(f),result=r)),f
    def recovery_review(self,owner,token,req):
        try:
            with self.lock,self.hub._lock,self.j.tx() as db:
                s,g,h=self.j.read(db,owner,token);b,f=self.recovery_body(s,g,owner,req)
                return self.issue('recovery21',b,dict(action=GAP_ACTION,**b['result']))
        except (ValueError,TypeError,KeyError,AttributeError,IndexError,OverflowError,sqlite3.Error) as e:return safe('UNKNOWN',reason=str(e),record_write=False)
    def recovery_accept(self,owner,token,nonce,digest,action):
        try:
            with self.lock,self.hub._lock,self.j.tx(True) as db:
                b=self.take('recovery21',nonce,digest,owner,action);s,g,h=self.j.read(db,owner,token)
                fresh,f=self.recovery_body(s,g,owner,b['request']);need(fresh==b,'recovery_source_generation_or_clock_changed')
                n=self.j.write(db,owner,f,g,h,dict(kind='retrospective_recovery21',review_hash=hashval(b),state_hash=b['state_hash'],recovery_digest=b['result']['recovery']['digest']))
            self.items.pop(nonce,None)
            return safe('RECOVERED_REPORTED_ONLY',record_write=True,local_reservation_write=True,generation=n,result=b['result'])
        except (ValueError,TypeError,KeyError,AttributeError,IndexError,OverflowError,sqlite3.Error) as e:return safe('UNKNOWN',reason=str(e),record_write=False)
    def cancel_body(self,s,g,owner,bundle):
        if month_active(port(s)):
            check_recovery(port(s));need(clock(port(s)['basis']['through'])>=self.hub._clock().replace(second=0,microsecond=0),'missed_window_no_release_without_recovery')
        return super().cancel_body(s,g,owner,bundle)
    def guard(self,s):
        if month_active(port(s)):
            check_recovery(port(s));need(clock(port(s)['basis']['through'])>=self.hub._clock().replace(second=0,microsecond=0),'missed_window_no_release_without_recovery')
        return super().guard(s)
    def progress(self,owner,token):
        # A read-only snapshot never calls stale reported balances current.
        try:
            with self.lock,self.j.tx() as db:
                s,g,h=self.j.read(db,owner,token);p=port(s)
                if month_active(p):
                    last=gap_info(s,self.hub._clock())
                    if last['mode']!='NO_MISSED_HORIZON':
                        return safe('RECOVERY_REQUIRED',record_write=False,generation=g,gap=last,last_confirmed_only=True)
            out=super().progress(owner,token)
            if month_active(p) and out['status']=='PROGRESS_ONLY':
                with self.lock,self.j.tx() as db:
                    again,gen,head=self.j.read(db,owner,token);need(gen==g and head==h,'progress_snapshot_changed')
                out['progress']['resources']['overdue_obligations']=overdue_status(p)
                out['progress']['resources']['cash_flows22']=flow_view22(p)
            return out
        except (ValueError,TypeError,KeyError,AttributeError,IndexError,OverflowError,sqlite3.Error) as e:return safe('UNKNOWN',reason=str(e),record_write=False)
