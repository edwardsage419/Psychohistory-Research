from recovery import *
import probe20 as p20
from probe20 import ts,feb,budget,win,ctask,HOLD,DUE,PENDING,OCC
from probe19 import account,request,pay,labor,refund,update,rem,ext,READ,WRITE
from pathlib import Path
from tempfile import TemporaryDirectory
ROOT=Path(__file__).resolve().parent
p20.MonthlyHistory=RecoveryHistory
def setup(d,**kw):
    x=p20.setup(d,**kw);g=x['g'];o=x['o'];tok=x['tok']
    x['draft']=lambda:g.recovery_draft(o,tok)
    x['review']=lambda r:g.recovery_review(o,tok,r)
    def accept(q,**kw):
        return x['act'](q,'recovery_accept',kw.pop('action',GAP_ACTION),**kw)
    x['accept']=accept
    return x
def st(x):return x['status']
def march(day,h=0,m=0):return ts(day,h,m,3)
def other_events():
    return [ext('PAY_DUE',ref=DUE['id'],receipt='bank:bill',account='wallet',minor=20000,at=ts(2,11)),
            ext('RECEIVE_PENDING',ref=PENDING['id'],receipt='bank:income',account='wallet',minor=20000,at=ts(4,10))]
def step(id,prior,cut,z,bal,*,cash=(),work=(),updates=(),external=(),carry=(),due=(),receipts=(),holds=(HOLD,),transfers=(),avail=(),occupied=(),nb=None,provenance=NO_CAP):
    ac=account(bal,10000,id+'-report')
    q=dict(scope=MONTH_CLOSE_SCOPE if nb else SHIFT_SCOPE,closing=request(id+'-close',prior,cut,ac,cash,work,updates),external=list(external),
           next_window=win(id+'-new',cut,z,ac,avail,holds,due,receipts,transfers,occupied),carry=list(carry))
    if nb:q['next_budget']=nb
    return dict(transition=q,budget_provenance=provenance)
def wrap(x,steps,id='recovery-a'):
    return dict(id=id,scope=GAP_SCOPE,basis_hash=hashval(port(x['ss']())['basis']),steps=steps)
def jan_complete(x):
    n=len(port(x['ss']())['basis_history'])
    j=step('janrecover',n,ts(10,12,30),ts(13,12,30),110000,
        cash=[pay(WRITE,50000,ts(1,13,15),'bank:write-late'),pay(READ,5000,ts(10,9,15),'bank:read-late')],
        work=[labor(WRITE,ts(1,13),ts(1,14),'work:write-late'),labor(READ,ts(10,9),ts(10,10),'work:read-late')],
        updates=[update(WRITE,'COMPLETE'),update(READ,'COMPLETE')],external=other_events(),avail=[[ts(11,9),ts(11,12)]])
    return wrap(x,[j])
def jan_no_reports(x,*,revise=False):
    n=len(port(x['ss']())['basis_history'])
    return wrap(x,[step('jan-none',n,ts(10,12,30),ts(13,12,30),165000,external=other_events(),
        carry=[ctask(READ,5000,60,ts(11,9),ts(12,12)) if revise else ctask(READ,5000,60),
               ctask(WRITE,50000,60,ts(11,9),ts(12,12)) if revise else ctask(WRITE,50000,60)],
        avail=[[ts(11,9),ts(11,12)]])])
def multi(x,*,end=march(5,12,30)):
    n=len(port(x['ss']())['basis_history'])
    a=step('recover-jan',n,feb(1),feb(4),115000,
        cash=[pay(WRITE,50000,ts(1,13,15),'bank:late-write')],
        work=[labor(WRITE,ts(1,13),ts(1,14),'work:late-write')],updates=[update(WRITE,'COMPLETE')],
        external=other_events(),carry=[ctask(READ,5000,60)],nb=budget('2027-02',10000,120,feb(1),march(1)),provenance=RECON_CAP)
    b=step('recover-feb',n+1,march(1),march(4),120000,
        cash=[pay(READ,5000,feb(10,9,15),'bank:late-read'),refund(READ,10000,feb(11,10),'bank:late-refund','bank:read-first')],
        work=[labor(READ,feb(10,9),feb(10,10),'work:late-read')],updates=[update(READ,'COMPLETE')],
        nb=budget('2027-03',80000,300,march(1),ts(1,month=4)),provenance=RECON_CAP if end!=march(1) else CURRENT_CAP)
    if end==march(1):return wrap(x,[a,b])
    c=step('recover-march',n+2,end,march(8,12,30),120000,avail=[[march(6,9),march(6,12)]])
    return wrap(x,[a,b,c])
def main():
    cases=json.loads((ROOT/'contract_cases.json').read_text())['cases'];rows=[]
    def ck(k,actual,detail=None):
        assert k not in {v['id'] for v in rows},k
        rows.append(dict(id=k,expected=cases[k],actual=actual,pass_=actual==cases[k],detail=detail))
    def mt(k,ok,detail=None):ck(k,'MATCH' if ok else 'BAD',detail)
    def bad(x,r,k,mutate):
        v=deepcopy(r);mutate(v);q=x['review'](v);ck(k,st(q),q.get('reason'))
    T=lambda r:r['steps'][0]['transition']
    with TemporaryDirectory() as d:
        x=setup(d);g=x['g'];o=x['o'];tok=x['tok'];ss=x['ss'];before=x['state']();p=port(ss());oldhash=hashval(p['basis']);anchor=deepcopy(p['current_budget20'])
        mt('not_missed_yet',x['draft']()['mode']=='NO_MISSED_HORIZON')
        r=jan_complete(x);ck('early_recovery_denied',st(x['review'](r)))
        x['t'][0]=clock(ts(10,12,30));draft=x['draft']()
        mt('draft_unknown_fresh_amounts',st(draft)=='DRAFT_ONLY' and draft['mode']=='RECOVERY_REQUIRED' and draft['current_balance'] is None and draft['current_task_completion'] is None and draft['current_free_capacity'] is None and not draft['can_reserve_new'] and draft['last_confirmed_accounts']==p['basis']['accounts'] and draft['required_cutoffs']==[utcstamp(x['t'][0])],draft)
        mt('old_window_entry_routes_to_gap_draft',g.window_draft(o,tok)['mode']=='RECOVERY_REQUIRED' and g.window_draft(o,tok)['current_balance'] is None)
        mt('stale_progress_no_current_balance',st(g.progress(o,tok))=='RECOVERY_REQUIRED' and g.progress(o,tok)['last_confirmed_only'])
        ck('legacy_shift_cannot_jump',st(x['mr']('shift20',T(r))))
        ck('ordinary_report_cannot_jump',st(g.advance_review(o,tok,T(r)['closing'])))
        ck('stale_cancel_blocked',st(g.cancel_review(o,tok,'writing')))
        bad(x,r,'explicit_complete_gap_scope',lambda v:v.update(scope='some'))
        bad(x,r,'basis_hash_bound',lambda v:v.update(basis_hash='0'*64))
        bad(x,r,'missing_month_or_final_step',lambda v:v.update(steps=[]))
        bad(x,r,'future_cutoff_rejected',lambda v:T(v)['closing'].update(as_of=ts(11,12,30)))
        bad(x,r,'next_window_as_of_must_match',lambda v:T(v)['next_window'].update(as_of=ts(10,13)))
        bad(x,r,'next_window_bound',lambda v:T(v)['next_window'].update(through=ts(15,12,30)))
        bad(x,r,'prior_version_bound',lambda v:T(v)['closing'].update(prior=1))
        bad(x,r,'missing_due_blocked',lambda v:T(v)['external'].pop(0))
        bad(x,r,'unreported_missing_income_blocked',lambda v:T(v)['external'].pop(1))
        bad(x,r,'double_payment_id_rejected',lambda v:T(v)['closing']['cash'][1].update(receipt='bank:write-late'))
        bad(x,r,'existing_economic_id_rejected',lambda v:T(v)['closing']['cash'][1].update(receipt='bank:read-first'))
        bad(x,r,'duplicate_work_id_rejected',lambda v:T(v)['closing']['work'][1].update(segment='work:write-late'))
        bad(x,r,'overlapping_actual_work_rejected',lambda v:T(v)['closing']['work'][1].update(start=ts(1,13),end=ts(1,14)))
        bad(x,r,'work_before_old_cutoff_rejected',lambda v:T(v)['closing']['work'][1].update(start=ts(1,10),end=ts(1,11)))
        bad(x,r,'known_fixed_calendar_conflict',lambda v:T(v)['closing']['work'][1].update(start=ts(2,10),end=ts(2,10,30)))
        bad(x,r,'cash_after_actual_now_rejected',lambda v:T(v)['closing']['cash'][1].update(at=ts(11,9)))
        bad(x,r,'task_activity_requires_status',lambda v:T(v)['closing']['updates'].pop())
        bad(x,r,'pending_credit_cannot_be_invented',lambda v:T(v)['closing']['accounts']['wallet'].update(opening=130000))
        bad(x,r,'external_hold_cannot_disappear',lambda v:T(v)['next_window'].update(holds=[]))
        bad(x,r,'old_source_identity_reuse',lambda v:T(v)['closing']['accounts']['wallet'].update(basis=port(ss())['basis']['accounts']['wallet']['basis']))
        bad(x,r,'negative_prefix_despite_matching_end',lambda v:T(v)['external'].extend([ext('OTHER_DEBIT',receipt='bank:bad-out',account='wallet',minor=300000,at=ts(2,8)),ext('DEPOSIT',receipt='bank:bad-in',account='wallet',minor=300000,at=ts(3,8))]))
        mt('all_refusals_no_write',x['state']()==before)
        q=x['review'](r);mt('same_month_preview',st(q)=='REVIEW_REQUIRED' and x['state']()==before,q.get('reason'));assert st(q)=='REVIEW_REQUIRED',q
        z=q['review'];mt('late_actual_month_totals',z['resources']['caps']==dict(cash_spent=90000,time_spent=270,cash_remaining=0,time_remaining=11730),z['resources']['caps'])
        mt('actual_after_old_window_preserved',z['checkpoints'][0]['calendar_alerts'] and any(v['work_segment']=='work:read-late' for v in z['checkpoints'][0]['calendar_alerts']))
        mt('no_new_month_cap_or_fake_capacity',z['resources']['budget']['id']=='2027-01' and not z['resources']['reserved']['cash'] and not z['resources']['whole_month_schedule_proven'])
        ck('wrong_action_denied',st(x['accept'](q,action=WINDOW_SHIFT)))
        ck('wrong_digest_denied',st(x['accept'](q,digest='0'*64)))
        ck('wrong_owner_denied',st(x['accept'](q,who='other',token=x['other'])))
        gg=RecoveryHistory(x['h'],Journal(x['path']),owns_session=x['owns'],mono=lambda:x['mono'][0])
        q2=gg.recovery_review(o,tok,r);assert st(q2)=='REVIEW_REQUIRED'
        with x['j'].tx(True) as db:db.execute("CREATE TRIGGER fail_recovery BEFORE INSERT ON events BEGIN SELECT RAISE(ABORT,'fault'); END")
        mt('atomic_failure_rolls_back',st(x['accept'](q))=='UNKNOWN' and x['state']()==before)
        with x['j'].tx(True) as db:db.execute('DROP TRIGGER fail_recovery')
        a=x['accept'](q);ck('same_month_commit',st(a),a.get('reason'));assert st(a)=='RECOVERED_REPORTED_ONLY',a
        ck('same_challenge_replay_denied',st(x['accept'](q)))
        ck('concurrent_stale_challenge_denied',st(x['accept'](q2,gg=gg)))
        p=port(ss());rc=p['recoveries21'][0];l=p['segment_log'];t=utcstamp(x['t'][0])
        mt('real_ingestion_time_not_backdated',l['payments']['bank:write-late']['versions'][0]['reported_at']==t and l['payments']['bank:write-late']['paid_at']==utcstamp(clock(ts(1,13,15))) and l['payments']['bank:write-late']['versions'][0]['effective_cutoff']==t)
        mt('saved_budget_and_one_journal_write',p['current_budget20']==anchor and len(p['recoveries21'])==1 and x['state']()['generation']==before['generation']+1 and rc['body']['start_basis_hash']==oldhash)
        mt('restart_integrity',Journal(x['path']).view(o,tok)==x['state']() and check_recovery(p)==rc['digest'])
        mt('fresh_progress_available_after_recovery',st(g.progress(o,tok))=='PROGRESS_ONLY' and g.progress(o,tok)['progress']['basis_current'])
        badp=deepcopy(p);badp['recoveries21'][0]['body']['recorded_at']=ts(9,12,30)
        try:check_recovery(badp);v='BAD'
        except ValueError:v='UNKNOWN'
        ck('recovery_receipt_tamper',v)
        badp=deepcopy(p);badp['segment_log']['windows'][-1].pop('recovery21')
        try:check_recovery(badp);v='BAD'
        except ValueError:v='UNKNOWN'
        ck('recovery_provenance_missing',v)
        # Normal subsequent reconciliation still works.
        x['t'][0]=clock(ts(11,9));a=x['adv'](request('post-gap',len(p['basis_history']),ts(11,9),account(110000,10000,'post-gap')))
        mt('normal_reconcile_after_recovery',st(a)=='SEGMENTS_RECONCILED_REPORTED_ONLY' and check_recovery(port(ss()))==rc['digest'])
    with TemporaryDirectory() as d:
        x=setup(d);x['t'][0]=clock(ts(10,12,30));r=jan_no_reports(x);before=x['state']()
        bad(x,r,'missing_active_remainder_cannot_release',lambda v:T(v)['carry'].pop())
        bad(x,r,'active_remainder_amount_cannot_change',lambda v:T(v)['carry'][0].update(minor=0))
        bad(x,r,'active_remainder_time_cannot_change',lambda v:T(v)['carry'][0].update(minutes=0))
        bad(x,r,'scope_cannot_mean_unknown_activity',lambda v:T(v)['carry'][0].update(scope='UNKNOWN'))
        mt('incomplete_recovery_no_write',x['state']()==before)
        q=x['review'](r);assert st(q)=='REVIEW_REQUIRED',q
        out=q['review']['resources'];mt('elapsed_task_never_auto_complete',out['reserved']==dict(cash=55000,time=120) and out['status']=='REPLAN_REQUIRED' and all(v['start'] is None for v in out['held']))
        a=x['accept'](q);assert st(a)=='RECOVERED_REPORTED_ONLY',a
        mt('obsolete_dates_do_not_release_obligations',len(active(x['ss']()))==2 and remaining20(x['ss']())['caps']['cash_spent']==35000)
        ck('new_plan_blocked_unresolved_recovery',st(x['g'].portfolio_review(x['o'],x['tok'],'fresh',[x['ent']('a')])))
    with TemporaryDirectory() as d:
        x=setup(d);x['t'][0]=clock(ts(10,12,30));r=jan_no_reports(x,revise=True)
        q=x['review'](r);assert st(q)=='REVIEW_REQUIRED',q
        a=x['accept'](q);assert st(a)=='RECOVERED_REPORTED_ONLY',a
        q=x['rp']('after-gap-replan',[READ,WRITE]);mt('explicit_current_rescheduling_preview',st(q)=='REVIEW_REQUIRED',q.get('reason'))
        a=x['act'](q,'replan_accept',REPLAN);mt('recovered_tasks_can_replan',st(a)=='RESEARCH_REPLANNED_ONLY' and remaining20(x['ss']())['status']=='CONSISTENT')
    with TemporaryDirectory() as d:
        x=setup(d);x['t'][0]=clock(march(5,12,30));before=x['state']();r=multi(x)
        mt('multi_month_draft_boundaries',x['draft']()['required_cutoffs']==[utcstamp(clock(feb(1))),utcstamp(clock(march(1))),utcstamp(x['t'][0])])
        partial=deepcopy(r);partial['steps']=partial['steps'][:1]
        v=x['g'].recovery_partial(x['o'],x['tok'],partial)
        mt('partial_prefix_useful_without_write',st(v)=='PARTIAL_RECOVERY_PREVIEW_ONLY' and v['checkpoints'][0]['closed_or_current_usage']['cash_spent']==85000 and v['missing_cutoffs']==[utcstamp(clock(march(1))),utcstamp(x['t'][0])] and v['current_balance'] is None and not v['can_reserve_new'] and 'challenge' not in v and x['state']()==before,v)
        ck('partial_prefix_never_commit_eligible',st(x['review'](partial)))
        ck('full_request_not_partial_prefix',st(x['g'].recovery_partial(x['o'],x['tok'],r)))
        broken=deepcopy(partial);broken['steps'][0]['transition']['external'].pop(0)
        ck('partial_prefix_invalid_rejected',st(x['g'].recovery_partial(x['o'],x['tok'],broken)))
        mt('partial_attempts_unchanged',x['state']()==before)
        bad(x,r,'missing_middle_month_rejected',lambda v:v['steps'].pop(1))
        bad(x,r,'historical_cap_not_ex_ante',lambda v:v['steps'][0].update(budget_provenance=CURRENT_CAP))
        bad(x,r,'historical_availability_cannot_be_invented',lambda v:T(v)['next_window'].update(available=[[feb(1,9),feb(1,10)]]))
        bad(x,r,'historical_deadline_cannot_be_backdated',lambda v:T(v)['carry'][0].update(window=dict(release=feb(10),deadline=feb(11),scope=LONG_SCOPE,evidence='fiction')))
        bad(x,r,'month_budget_cannot_be_missing',lambda v:T(v).pop('next_budget'))
        bad(x,r,'non_adjacent_month_denied',lambda v:T(v)['next_budget'].update(start=march(1),end=ts(1,month=4)))
        bad(x,r,'last_step_bad_preserves_old_state',lambda v:v['steps'][-1]['transition']['closing']['accounts']['wallet'].update(opening=99999))
        bad(x,r,'historical_future_event_cannot_cross_month',lambda v:v['steps'][1]['transition']['closing']['cash'][0].update(at=march(2,9)))
        bad(x,r,'middle_checkpoint_balance_matches',lambda v:v['steps'][1]['transition']['closing']['accounts']['wallet'].update(opening=130000))
        mt('multi_month_all_refusals_no_write',x['state']()==before)
        q=x['review'](r);mt('multi_month_single_preview',st(q)=='REVIEW_REQUIRED' and x['state']()==before,q.get('reason'));assert st(q)=='REVIEW_REQUIRED',q
        z=q['review'];mt('monthly_spend_partition',[(v['closed_or_current_usage']['cash_spent'],v['closed_or_current_usage']['time_spent']) for v in z['checkpoints']]==[(85000,210),(5000,60),(0,0)],z['checkpoints'])
        mt('old_payment_refund_not_new_cap',z['resources']['lifetime']==dict(cash=80000,minutes=270) and z['resources']['caps']==dict(cash_spent=0,time_spent=0,cash_remaining=80000,time_remaining=300))
        mt('historical_budget_provenance_recorded', [v['budget_provenance'] for v in z['checkpoints']]==[RECON_CAP,RECON_CAP,NO_CAP])
        a=x['accept'](q);ck('multi_month_atomic_commit',st(a));assert st(a)=='RECOVERED_REPORTED_ONLY',a
        p=port(x['ss']());t=utcstamp(x['t'][0]);v=p['segment_log']['payments']['bank:late-read']['versions'][0]
        mt('multi_month_actual_ingestion_vs_effective_cutoff',v['reported_at']==t and v['effective_cutoff']==utcstamp(clock(march(1))) and p['segment_log']['payments']['bank:late-read']['paid_at']==utcstamp(clock(feb(10,9,15))))
        mt('all_months_one_journal_generation',x['state']()['generation']==before['generation']+1 and len(p['budget_closures20'])==2 and len(p['recoveries21'][0]['body']['steps'])==3)
        mt('original_forecast_unchanged',x['ss']()['records']==before['state']['records'])
        mt('month_close_chain_current_budget',check_recovery(p)==p['recoveries21'][0]['digest'] and anchor20(p)['budget']['id']=='2027-03')
        mt('past_calendar_no_fabricated_available',all(not b['available'] for b in p['basis_history'][-3:-1]) and p['basis']['available']!=[])
        # A second separated recovery must append, not overwrite, the first recovery. 
        x['t'][0]=clock(march(15,12,30));n=len(p['basis_history']);second=wrap(x,[step('second',n,march(15,12,30),march(18,12,30),120000)],id='recovery-b')
        a=x['accept'](x['review'](second));mt('second_recovery_chain_appends',st(a)=='RECOVERED_REPORTED_ONLY' and len(port(x['ss']())['recoveries21'])==2 and port(x['ss']())['recoveries21'][1]['body']['prior']==p['recoveries21'][0]['digest'])
        ck('recovery_id_reuse_rejected',st(x['review'](second)))
    with TemporaryDirectory() as d:
        x=setup(d);x['t'][0]=clock(march(1));r=multi(x,end=march(1))
        q=x['review'](r);mt('exact_month_boundary_final_current_cap',st(q)=='REVIEW_REQUIRED' and q['review']['checkpoints'][-1]['budget_provenance']==CURRENT_CAP,q.get('reason'))
        a=x['accept'](q);mt('exact_boundary_no_empty_extra_step',st(a)=='RECOVERED_REPORTED_ONLY' and len(port(x['ss']())['recoveries21'][0]['body']['steps'])==2)
    # Overdue bill is explicitly unpaid, reserved in full and does not create a cash debit.
    with TemporaryDirectory() as d:
        x=setup(d,cash=150000);x['t'][0]=clock(ts(10,12,30));r=jan_complete(x);tq=T(r)
        unpaid=dict(kind=OVERDUE_KIND,ref=DUE['id'],account='wallet',minor=DUE['minor'],as_of=ts(10,12,30),scope=OVERDUE_SCOPE,evidence='fiction-confirmed-unpaid')
        debt=dict(id=DUE['id'],account='wallet',minor=DUE['minor'],scope='UNREFLECTED_EXISTING_HOLD')
        tq['external'][0]=unpaid;tq['closing']['accounts']['wallet']['opening']=130000;tq['next_window']['accounts']['wallet']['opening']=130000
        tq['next_window']['holds'].append(debt);tq['next_window']['available'].append([ts(10,13),ts(10,15)])
        before=x['state']()
        bad(x,r,'overdue_explicit_scope',lambda v:T(v)['external'][0].update(scope='UNKNOWN'))
        bad(x,r,'overdue_full_amount_unchanged',lambda v:T(v)['external'][0].update(minor=1))
        bad(x,r,'overdue_account_unchanged',lambda v:T(v)['external'][0].update(account='spare'))
        bad(x,r,'overdue_cutoff_matches',lambda v:T(v)['external'][0].update(as_of=ts(9,12,30)))
        bad(x,r,'overdue_cannot_also_be_paid',lambda v:T(v)['external'].append(other_events()[0]))
        bad(x,r,'overdue_hold_must_be_carried',lambda v:T(v)['next_window']['holds'].pop())
        mt('overdue_refusals_no_write',x['state']()==before)
        q=x['review'](r);assert st(q)=='REVIEW_REQUIRED',q
        zz=q['review']['resources'];mt('overdue_unpaid_visible_no_new_actual',zz['overdue_obligations']['active'][0]['id']==DUE['id'] and zz['overdue_obligations']['new_commitments_blocked'] and zz['caps']['cash_spent']==90000 and q['review']['checkpoints'][0]['closing_balances']['wallet']['opening']==130000,q['review']['resources'])
        a=x['accept'](q);mt('overdue_hold_preserved_commit',st(a)=='RECOVERED_REPORTED_ONLY' and overdue_status(port(x['ss']()))['active'][0]['minor']==20000 and debt in port(x['ss']())['basis']['holds'])
        q=x['g'].portfolio_review(x['o'],x['tok'],'blocked-new',[x['ent']('a')]);mt('overdue_blocks_new_commitments',st(q)=='UNKNOWN' and q['reason']=='known_overdue_mandatory_payment_blocks_new_commitments',q)
        x['t'][0]=clock(ts(10,12,45));p=port(x['ss']());q=request('pay-overdue-now',len(p['basis_history']),ts(10,12,45),account(110000,10000,'pay-overdue-now'),external=[ext('PAY_HOLD',ref=DUE['id'],receipt='bank:late-bill',account='wallet',minor=20000,at=ts(10,12,40))])
        a=x['adv'](q);mt('overdue_actual_payment_drops_hold_once',st(a)=='SEGMENTS_RECONCILED_REPORTED_ONLY' and overdue_status(port(x['ss']()))['active']==[] and overdue_status(port(x['ss']()))['resolved'][0]['receipt']=='bank:late-bill' and remaining20(x['ss']())['caps']['cash_spent']==90000)
        prog=x['g'].progress(x['o'],x['tok']);mt('overdue_resolved_visible_in_progress',st(prog)=='PROGRESS_ONLY' and not prog['progress']['resources']['overdue_obligations']['new_commitments_blocked'])
        free=p20.B.replace('培训要600人民币和4小时','培训要0人民币和15分钟').replace('今天10点到15点','今天14点45分到15点')+p20.Q
        # New-day source gateway reinitialized; old date-relative source remains frozen.
        gg=RecoveryHistory(x['h'],Journal(x['path']),owns_session=x['owns'],mono=lambda:x['mono'][0])
        v=p20.start(x['h'],free);bind=p20.binding(v);x['owners'][(bind['session_id'],bind['session_instance'])]=x['o']
        q=gg.select_review(x['o'],x['tok'],'after-overdue',0,bind,'丙',SAVE);assert st(q)=='REVIEW_REQUIRED',q
        a=x['act'](q,'select_accept',SAVE,gg=gg);assert st(a)=='SAVED_FORECAST_ONLY',a
        q=gg.portfolio_review(x['o'],x['tok'],'now-allowed',[x['ent']('after-overdue','培训','new-training')])
        mt('overdue_payment_restores_new_local_plan',st(q)=='REVIEW_REQUIRED',q.get('reason'))
        p=deepcopy(port(x['ss']()));p['external19']['overdue21'][0]['body']['hold']['minor']=1
        try:overdue_status(p);v='BAD'
        except ValueError:v='UNKNOWN'
        ck('overdue_history_tamper_denied',v)
    with TemporaryDirectory() as d:
        x=setup(d);x['t'][0]=clock(march(5,12,30));r=multi(x);a,b,c=[v['transition'] for v in r['steps']]
        debt=dict(id=DUE['id'],account='wallet',minor=DUE['minor'],scope='UNREFLECTED_EXISTING_HOLD')
        a['external'][0]=dict(kind=OVERDUE_KIND,ref=DUE['id'],account='wallet',minor=DUE['minor'],as_of=feb(1),scope=OVERDUE_SCOPE,evidence='fiction')
        a['closing']['accounts']['wallet']['opening']=135000;a['next_window']['accounts']['wallet']['opening']=135000;a['next_window']['holds'].append(debt)
        b['external'].append(ext('PAY_HOLD',ref=DUE['id'],receipt='bank:late-cross-month',account='wallet',minor=20000,at=feb(2,12)))
        q=x['review'](r);mt('overdue_cross_month_settlement_preview',st(q)=='REVIEW_REQUIRED' and q['review']['resources']['overdue_obligations']['resolved'][0]['receipt']=='bank:late-cross-month',q.get('reason'))
        z=x['accept'](q);mt('overdue_cross_month_atomic_actual',st(z)=='RECOVERED_REPORTED_ONLY' and len(port(x['ss']())['budget_closures20'])==2 and overdue_status(port(x['ss']()))['active']==[] and check_recovery(port(x['ss']()))==z['result']['recovery']['digest'])
    with TemporaryDirectory() as d:
        x=setup(d);x['t'][0]=clock(ts(10,12,30));r=jan_complete(x);q=x['review'](r);before=x['state']()
        x['t'][0]=clock(ts(10,12,45));mt('confirmation_clock_change_invalidates',st(x['accept'](q))=='UNKNOWN' and x['state']()==before)
    with TemporaryDirectory() as d:
        x=setup(d);x['t'][0]=clock(ts(10,12,30));q=x['review'](jan_complete(x));x['j'].revoke(x['o'],x['tok'],True);ck('revoked_owner_denied',st(x['accept'](q)))
    with TemporaryDirectory() as d:
        x=setup(d);x['t'][0]=clock(ts(10,12,31));mt('off_grid_draft_scope',x['draft']()['mode']=='RECOVERY_OUT_OF_SCOPE');ck('off_grid_recovery_denied',st(x['review'](jan_complete(x))))
        x['t'][0]=clock(ts(15,month=6));mt('overlong_gap_draft_scope',x['draft']()['mode']=='RECOVERY_OUT_OF_SCOPE');ck('overlong_gap_denied',st(x['review'](jan_complete(x))))
    assert set(cases)=={v['id'] for v in rows},(set(cases)-{v['id'] for v in rows},{v['id'] for v in rows}-set(cases))
    result=dict(evidence_class='PUBLIC_SYNTHETIC_DEVELOPMENT',passed=sum(r['pass_'] for r in rows),count=len(rows),rows=rows)
    (ROOT/'integration_results.json').write_text(json.dumps(result,indent=2,ensure_ascii=False))
    print(result['passed'], '/',result['count'])
    for r in rows:
        if not r['pass_']:print(r['id'],r['expected'],r['actual'],r['detail'])
    assert result['passed']==result['count']
if __name__=='__main__':main()
