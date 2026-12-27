from gateway22 import *
import probe20 as p20
import probe21 as p21
from probe20 import ts,feb,budget,win,ctask,HOLD,DUE,PENDING
from probe19 import account,request,pay,labor,update,ext,READ,WRITE
from probe21 import march,step,wrap,jan_complete
from pathlib import Path
from tempfile import TemporaryDirectory
ROOT=Path(__file__).resolve().parent
TR=dict(id='transfer:split',minor=30000,dispatch=ts(2,12),arrival=ts(3,12),kind='COMMITTED_UNSETTLED_TRANSFER',**{'from':'wallet','to':'spare'})
def st(x):return x['status']
def setup(d,*,transfer=True,legacy=False,extra_cash=150000):
    oldwin=p20.win;oldclass=p20.MonthlyHistory
    def custom(*args,**kw):
        w=oldwin(*args,**kw)
        if w['id']=='jan-window0' and transfer:w['transfers']=[deepcopy(TR)]
        return w
    p20.win=custom;p20.MonthlyHistory=RecoveryHistoryLegacy if legacy else FlowHistory
    try:x=p20.setup(d,cash=extra_cash)
    finally:p20.win=oldwin;p20.MonthlyHistory=oldclass
    g=x['g'];x['review']=lambda r:g.recovery_review(x['o'],x['tok'],r)
    x['accept']=lambda q,**kw:x['act'](q,'recovery_accept',kw.pop('action',GAP_ACTION),**kw)
    return x
from recovery import RecoveryHistory as RecoveryHistoryLegacy
def transfer(kind,at,receipt,minor=30000,**kw):
    return dict(kind=kind,ref=TR['id'],minor=minor,at=at,scope=TRANSFER_SCOPE22,evidence='fiction',**{'from':'wallet','to':'spare',('debit_receipt' if kind==DISPATCH22 else 'credit_receipt'):receipt},**kw)
def installment(amount,at,receipt):
    return dict(kind=INSTALL22,ref=DUE['id'],account='wallet',minor=amount,at=at,receipt=receipt,scope=INSTALL_SCOPE22,evidence='fiction')
def late(amount,cut):
    return dict(kind=LATE22,ref=DUE['id'],account='wallet',minor=amount,as_of=cut,scope=LATE_SCOPE22,evidence='fiction')
def salary():
    return ext('RECEIVE_PENDING',ref=PENDING['id'],receipt='bank:pending-salary',account='wallet',minor=PENDING['minor'],at=ts(4,10))
def adjust(q,spare):
    q['closing']['accounts']['spare']['opening']=spare
    q['next_window']['accounts']['spare']['opening']=spare
    return q
def advreq(x,id,cut,wallet,spare,events=(),cash=(),work=(),updates=()):
    return request(id,len(port(x['ss']())['basis_history']),cut,account(wallet,spare,id),cash,work,updates,external=events)
def first(x):
    return advreq(x,'first-install',ts(2,10),109000,10000,[installment(6000,ts(2,9),'bank:part-1')],
        cash=[pay(WRITE,50000,ts(1,13,15),'bank:write')],work=[labor(WRITE,ts(1,13),ts(1,14),'work:write')],updates=[update(WRITE,'COMPLETE')])
def second(x):
    return advreq(x,'dispatch-and-overdue',ts(2,13),79000,10000,[transfer(DISPATCH22,ts(2,12),'bank:out'),late(14000,ts(2,13))])
def third(x):
    return advreq(x,'second-install',ts(3,10),75000,10000,[installment(4000,ts(3,9),'bank:part-2')])
def advance_through_three(x):
    for cut,fn in [(ts(2,10),first),(ts(2,13),second),(ts(3,10),third)]:
        x['t'][0]=clock(cut);a=x['adv'](fn(x));assert st(a)=='SEGMENTS_RECONCILED_REPORTED_ONLY',a
def cross(x):
    n=len(port(x['ss']())['basis_history']);debt=dict(id=DUE['id'],account='wallet',minor=5000,scope='UNREFLECTED_EXISTING_HOLD')
    a=step('gap-jan',n,feb(1),feb(4),85000,cash=[pay(READ,5000,ts(10,9,15),'bank:read-late')],work=[labor(READ,ts(10,9),ts(10,10),'work:read-late')],updates=[update(READ,'COMPLETE')],
        external=[salary(),installment(5000,ts(20,9),'bank:part-3')],holds=[HOLD,debt],nb=budget('feb',60000,4800,feb(1),march(1)),provenance=RECON_CAP)
    b=step('gap-feb',n+1,feb(5,12,30),feb(8,12,30),80000,external=[transfer(ARRIVE22,feb(2,9),'bank:in'),installment(5000,feb(3,9),'bank:part-4')],avail=[[feb(6,9),feb(6,12)]])
    adjust(b['transition'],40000)
    return wrap(x,[a,b])
def state_debt(x):return next(v for v in flow_view22(port(x['ss']()))['debts'] if v['id']==DUE['id'])
def state_transfer(x):return next(v for v in flow_view22(port(x['ss']()))['transfers'] if v['id']==TR['id'])
def main():
    cases=json.loads((ROOT/'contract_cases.json').read_text())['cases'];rows=[]
    def ck(k,actual,detail=None):
        assert k not in {v['id'] for v in rows},k
        rows.append(dict(id=k,expected=cases[k],actual=actual,pass_=actual==cases[k],detail=detail))
    def mt(k,ok,detail=None):ck(k,'MATCH' if ok else 'BAD',detail)
    def bad(x,r,k,mutate,review=None):
        z=deepcopy(r);mutate(z);q=(review or (lambda v:x['g'].advance_review(x['o'],x['tok'],v)))(z);ck(k,st(q),q.get('reason'))
    with TemporaryDirectory() as d:
        x=setup(d);g=x['g'];o=x['o'];tok=x['tok'];before=x['state']();x['t'][0]=clock(ts(2,10));r=first(x)
        bad(x,r,'install_wrong_scope',lambda v:v['external'][0].update(scope='UNKNOWN'))
        bad(x,r,'install_wrong_account',lambda v:v['external'][0].update(account='spare'))
        bad(x,r,'install_unknown_debt',lambda v:v['external'][0].update(ref='debt:invented'))
        bad(x,r,'generic_hold_not_known_debt',lambda v:v['external'][0].update(ref=HOLD['id']))
        bad(x,r,'install_zero',lambda v:v['external'][0].update(minor=0))
        bad(x,r,'install_over_remaining',lambda v:v['external'][0].update(minor=20001))
        bad(x,r,'install_receipt_collides_task',lambda v:v['external'][0].update(receipt='bank:write'))
        bad(x,r,'install_before_cutoff',lambda v:v['external'][0].update(at=ts(1,12)))
        bad(x,r,'install_future_time',lambda v:v['external'][0].update(at=ts(2,11)))
        bad(x,r,'install_fake_reported_balance',lambda v:v['accounts']['wallet'].update(opening=115000))
        mt('bad_install_preserves_journal',x['state']()==before)
        q=g.advance_review(o,tok,r);mt('install_preview_readonly',st(q)=='REVIEW_REQUIRED' and x['state']()==before,q.get('reason'));assert st(q)=='REVIEW_REQUIRED',q
        a=x['act'](q,'advance_accept',ADVANCE);ck('install_commit',st(a),a.get('reason'));assert st(a)=='SEGMENTS_RECONCILED_REPORTED_ONLY',a
        p=port(x['ss']());v=state_debt(x)
        mt('partial_due_exact_remaining',v['remaining']==14000 and v['paid']==6000 and v['mode']=='DUE' and p['basis']['due']==[dict(DUE,minor=14000)],v)
        mt('partial_external_not_task_cap',remaining20(x['ss']())['caps']['cash_spent']==85000 and p['basis']['accounts']['wallet']['opening']==109000)
        mt('pre_due_remainder_not_overdue',not overdue_status22(p)['new_commitments_blocked'])
        ck('install_replay_denied',st(x['act'](q,'advance_accept',ADVANCE)))
        x['t'][0]=clock(ts(2,13));before=x['state']();r=second(x)
        bad(x,r,'missing_explicit_overdue_confirmation',lambda v:v['external'].pop())
        bad(x,r,'overdue_amount_remainder_bound',lambda v:v['external'][1].update(minor=20000))
        bad(x,r,'overdue_wrong_cutoff',lambda v:v['external'][1].update(as_of=ts(2,12)))
        bad(x,r,'dispatch_wrong_scope',lambda v:v['external'][0].update(scope='UNKNOWN'))
        bad(x,r,'dispatch_wrong_destination',lambda v:v['external'][0].update(to='wallet'))
        bad(x,r,'dispatch_wrong_principal',lambda v:v['external'][0].update(minor=29999))
        bad(x,r,'dispatch_unknown_identity',lambda v:v['external'][0].update(ref='transfer:unknown'))
        bad(x,r,'dispatch_receipt_reuse',lambda v:v['external'][0].update(debit_receipt='bank:part-1'))
        bad(x,r,'dispatch_without_actual_balance',lambda v:v['accounts']['wallet'].update(opening=109000))
        bad(x,r,'dispatch_cannot_credit_receiver',lambda v:v['accounts']['spare'].update(opening=40000))
        bad(x,r,'dispatch_missing_elapsed_transfer',lambda v:v['external'].pop(0))
        bad(x,r,'duplicate_dispatch_same_window',lambda v:v['external'].append(transfer(DISPATCH22,ts(2,12,15),'bank:duplicate-out')))
        mt('all_invalid_dispatch_no_write',x['state']()==before)
        q=g.advance_review(o,tok,r);assert st(q)=='REVIEW_REQUIRED',q
        gg=FlowHistory(x['h'],Journal(x['path']),owns_session=x['owns'],mono=lambda:x['mono'][0])
        q2=gg.advance_review(o,tok,r);assert st(q2)=='REVIEW_REQUIRED',q2
        ck('wrong_action_denied',st(x['act'](q,'advance_accept',WINDOW_SHIFT)))
        ck('wrong_digest_denied',st(x['act'](q,'advance_accept',ADVANCE,digest='0'*64)))
        ck('wrong_owner_denied',st(x['act'](q,'advance_accept',ADVANCE,who='other',token=x['other'])))
        with x['j'].tx(True) as db:db.execute("CREATE TRIGGER fail_flow BEFORE INSERT ON events BEGIN SELECT RAISE(ABORT,'fault'); END")
        mt('transfer_installment_atomic_fault',st(x['act'](q,'advance_accept',ADVANCE))=='UNKNOWN' and x['state']()==before)
        with x['j'].tx(True) as db:db.execute('DROP TRIGGER fail_flow')
        a=x['act'](q,'advance_accept',ADVANCE);ck('dispatch_commit',st(a));assert st(a)=='SEGMENTS_RECONCILED_REPORTED_ONLY',a
        ck('racing_stale_challenge_denied',st(x['act'](q2,'advance_accept',ADVANCE,gg=gg)))
        p=port(x['ss']());fv=flow_view22(p);debt=state_debt(x)
        mt('dispatch_debits_only_source',p['basis']['accounts']['wallet']['opening']==79000 and p['basis']['accounts']['spare']['opening']==10000 and p['basis']['transfers']==[] and fv['in_transit_minor']==30000 and fv['in_transit_available_minor']==0)
        mt('debt_overdue_remainder_hold',debt['mode']=='OVERDUE' and debt['remaining']==14000 and dict(id=DUE['id'],account='wallet',minor=14000,scope='UNREFLECTED_EXISTING_HOLD') in p['basis']['holds'] and not p['basis']['due'])
        mt('overdue_blocks_new_commitments',g.portfolio_review(o,tok,'blocked',[x['ent']('a')]).get('reason')=='known_overdue_mandatory_payment_blocks_new_commitments')
        before_card=x['state']();card=g.flow_draft(o,tok)
        mt('flow_draft_minimal_pending_and_overdue',st(card)=='DRAFT_ONLY' and {v['kind'] for v in card['actions']}=={'CHECK_TRANSFER_ARRIVAL','CHECK_OVERDUE_PAYMENT'} and not card['can_commit_new'] and x['state']()==before_card,card)
        mt('transfer_principal_not_task_cap',remaining20(x['ss']())['caps']['cash_spent']==85000 and remaining20(x['ss']())['caps']['time_spent']==210)
        mt('restart_and_view',Journal(x['path']).view(o,tok)==x['state']() and g.progress(o,tok)['progress']['resources']['cash_flows22']['in_transit_minor']==30000)
        x['t'][0]=clock(ts(3,10));r=third(x);before=x['state']()
        bad(x,r,'partial_after_overdue_cannot_overpay',lambda v:v['external'][0].update(minor=15000))
        bad(x,r,'partial_duplicate_receipt',lambda v:v['external'][0].update(receipt='bank:part-1'))
        bad(x,r,'receipt_collision_between_flows',lambda v:v['external'][0].update(receipt='bank:out'))
        bad(x,r,'legacy_full_hold_not_partial',lambda v:v['external'][0].update(kind='PAY_HOLD',scope=EXT_SCOPE))
        a=x['adv'](r);mt('second_installment_exact_debt',st(a)=='SEGMENTS_RECONCILED_REPORTED_ONLY' and state_debt(x)['remaining']==10000 and state_debt(x)['paid']==10000 and overdue_status22(port(x['ss']()))['new_commitments_blocked'],a.get('reason'))
        p=port(x['ss']());badp=deepcopy(p);badp['flows22'][0]['body']['after_state']['remaining']=0
        try:replay_flows22(badp);v='BAD'
        except ValueError:v='UNKNOWN'
        ck('chain_tamper_detected',v)
        badp=deepcopy(p);badp['basis']['holds']=[z for z in badp['basis']['holds'] if z['id']!=DUE['id']]
        try:replay_flows22(badp);v='BAD'
        except ValueError:v='UNKNOWN'
        ck('debt_disappearing_detected',v)
        badp=deepcopy(p);badp['segment_log']['windows'][-1]['external']=[]
        try:replay_flows22(badp);v='BAD'
        except ValueError:v='UNKNOWN'
        ck('missing_flow_window_detected',v)
        # Whole gap through month boundary, transfer pending at January close; final Feb settled.
        x['t'][0]=clock(feb(5,12,30));r=cross(x);before=x['state']()
        cb=x['state']();card=g.flow_draft(o,tok)
        mt('stale_flow_card_has_no_current_balance',card['last_confirmed_only'] and card['current_balance'] is None and next(v for v in card['actions'] if v['kind']=='CHECK_TRANSFER_ARRIVAL')['expected_arrival_elapsed'] and x['state']()==cb)
        drift=g.recovery_draft(o,tok);mt('gap_draft_exposes_last_confirmed_flow_not_current',drift['mode']=='RECOVERY_REQUIRED' and drift['cash_flows22']['in_transit_minor']==30000 and drift['current_balance'] is None)
        rb=lambda v:x['review'](v)
        bad(x,r,'cross_later_receipt_wrong_principal',lambda v:v['steps'][1]['transition']['external'][0].update(minor=29999),rb)
        bad(x,r,'cross_arrival_wrong_account',lambda v:v['steps'][1]['transition']['external'][0].update(to='wallet'),rb)
        bad(x,r,'cross_arrival_wrong_ref',lambda v:v['steps'][1]['transition']['external'][0].update(ref='transfer:other'),rb)
        bad(x,r,'cross_arrival_before_dispatch',lambda v:v['steps'][1]['transition']['external'][0].update(at=ts(2,11)),rb)
        bad(x,r,'cross_arrival_duplicate_debit_receipt',lambda v:v['steps'][1]['transition']['external'][0].update(credit_receipt='bank:out'),rb)
        bad(x,r,'cross_missing_arrival_no_credit',lambda v:v['steps'][1]['transition']['external'].pop(0),rb)
        bad(x,r,'cross_pending_cannot_reintroduce',lambda v:v['steps'][0]['transition']['next_window'].update(transfers=[dict(TR,dispatch=feb(2,9),arrival=feb(3,9))]),rb)
        bad(x,r,'cross_debt_remaining_cannot_drop',lambda v:v['steps'][0]['transition']['next_window']['holds'].pop(),rb)
        bad(x,r,'cross_final_partial_invalid_preserves_all',lambda v:v['steps'][1]['transition']['external'][1].update(minor=6000),rb)
        mt('cross_rejected_batch_no_write',x['state']()==before)
        prefix=deepcopy(r);prefix['steps']=prefix['steps'][:1];v=g.recovery_partial(o,tok,prefix)
        mt('partial_recovery_pending_unavailable',st(v)=='PARTIAL_RECOVERY_PREVIEW_ONLY' and v['checkpoints'][0]['cash_flows22']['in_transit_minor']==30000 and v['current_balance'] is None and 'challenge' not in v and x['state']()==before)
        q=x['review'](r);mt('cross_month_recovery_preview',st(q)=='REVIEW_REQUIRED' and x['state']()==before,q.get('reason'));assert st(q)=='REVIEW_REQUIRED',q
        zz=q['review'];c=zz['checkpoints']
        mt('jan_pending_cross_month_not_credited',c[0]['cash_flows22']['in_transit_minor']==30000 and c[0]['closing_balances']['spare']['opening']==10000 and c[0]['cash_flows22']['outstanding_tracked_debt_minor']==5000,c[0])
        mt('feb_arrival_and_final_installment',c[1]['cash_flows22']['in_transit_minor']==0 and c[1]['cash_flows22']['outstanding_tracked_debt_minor']==0 and c[1]['closing_balances']['spare']['opening']==40000 and c[1]['closing_balances']['wallet']['opening']==80000)
        mt('cross_month_task_caps_separate',c[0]['closed_or_current_usage']['cash_spent']==90000 and c[1]['closed_or_current_usage']['cash_spent']==0 and zz['resources']['caps']['cash_remaining']==60000 and zz['resources']['lifetime']==dict(cash=90000,minutes=270))
        a=x['accept'](q);ck('cross_month_atomic_commit',st(a),a.get('reason'));assert st(a)=='RECOVERED_REPORTED_ONLY',a
        p=port(x['ss']());mt('cross_month_single_generation_and_original_identity',x['state']()['generation']==before['generation']+1 and state_transfer(x)['state']=='ARRIVED' and state_debt(x)['paid']==20000 and not overdue_status22(p)['new_commitments_blocked'])
        mt('actual_recorded_at_not_backdated',p['flows22'][-2]['body']['recorded_at']==utcstamp(clock(feb(5,12,30))) and p['flows22'][-2]['body']['event']['at']==feb(2,9))
        card=g.flow_draft(o,tok);mt('settled_flow_card_no_unresolved_actions',st(card)=='DRAFT_ONLY' and not card['actions'] and card['can_commit_new'] is None and card['current_balance']=={'wallet':80000,'spare':40000})
        mt('cross_recovery_and_flow_chain_verified',check_recovery(p)==p['recoveries21'][-1]['digest'] and replay_flows22(p)[1]==p['flows22'][-1]['digest'])
        x['t'][0]=clock(feb(6,9));r=advreq(x,'dup-in',feb(6,9),80000,70000,[transfer(ARRIVE22,feb(6,8),'bank:in2')])
        ck('duplicate_arrival_after_settlement',st(g.advance_review(o,tok,r)))
        r=advreq(x,'dup-pay',feb(6,9),75000,40000,[installment(5000,feb(6,8),'bank:extra-pay')]);ck('duplicate_payment_after_zero_debt',st(g.advance_review(o,tok,r)))
        r=advreq(x,'return-after-arrive',feb(6,9),110000,40000,[transfer(RETURN22,feb(6,8),'bank:return2')]);ck('return_after_arrival_denied',st(g.advance_review(o,tok,r)))
        r=advreq(x,'next-report',feb(6,9),80000,40000,[])
        a=x['adv'](r);mt('subsequent_normal_report_keeps_chain',st(a)=='SEGMENTS_RECONCILED_REPORTED_ONLY' and replay_flows22(port(x['ss']()))[1]==p['flows22'][-1]['digest'])
    # Normal short window shift accepts both true legs and integrates actual debit/credit in chronological order.
    with TemporaryDirectory() as d:
        x=setup(d);x['t'][0]=clock(ts(2,13));n=len(port(x['ss']())['basis_history'])
        ev=[transfer(ARRIVE22,ts(2,12,30),'bank:arrive-same'),ext('PAY_DUE',ref=DUE['id'],receipt='bank:bill',account='wallet',minor=20000,at=ts(2,11)),transfer(DISPATCH22,ts(2,12),'bank:dispatch-same')]
        q=step('same-window',n,ts(2,13),ts(5,13),115000,external=ev,carry=[ctask(READ,5000,60),ctask(WRITE,50000,60)],receipts=[PENDING])['transition'];adjust(q,40000)
        bad(x,q,'same_window_arrival_not_before_send',lambda v:v['external'][0].update(at=ts(2,11,45)),lambda v:x['mr']('shift20',v))
        bad(x,q,'same_window_receipt_collision',lambda v:v['external'][0].update(credit_receipt='bank:dispatch-same'),lambda v:x['mr']('shift20',v))
        a=x['ma'](x['mr']('shift20',q));mt('same_window_out_of_order_serialization',st(a)=='WINDOW_SHIFTED_RESEARCH_ONLY' and state_transfer(x)['state']=='ARRIVED' and port(x['ss']())['basis']['accounts']['spare']['opening']==40000,a.get('reason'))
    # Transfer returned to source, never credited to destination.
    with TemporaryDirectory() as d:
        x=setup(d);advance_through_three(x);x['t'][0]=clock(ts(3,12));r=advreq(x,'returned',ts(3,12),105000,10000,[transfer(RETURN22,ts(3,11),'bank:return')])
        a=x['adv'](r);mt('actual_return_credits_source_only',st(a)=='SEGMENTS_RECONCILED_REPORTED_ONLY' and state_transfer(x)['state']=='RETURNED' and flow_view22(port(x['ss']()))['in_transit_minor']==0 and port(x['ss']())['basis']['accounts']['spare']['opening']==10000,a.get('reason'))
        x['t'][0]=clock(ts(3,13));r=advreq(x,'arrive-after-return',ts(3,13),105000,40000,[transfer(ARRIVE22,ts(3,12,30),'bank:duplicate-credit')]);ck('arrival_after_return_denied',st(x['g'].advance_review(x['o'],x['tok'],r)))
    # Actual native source trial with canonical spare account: impossible before arrival, allowed after arrival.
    with TemporaryDirectory() as d:
        x=setup(d);x['t'][0]=clock(ts(2,13));n=len(port(x['ss']())['basis_history'])
        ev=[ext('PAY_DUE',ref=DUE['id'],receipt='bank:bill-solver',account='wallet',minor=20000,at=ts(2,11)),transfer(DISPATCH22,ts(2,12),'bank:out-solver')]
        q=step('solver-before',n,ts(2,13),ts(5,13),60000,cash=[pay(WRITE,50000,ts(1,13,15),'bank:write-solver'),pay(READ,5000,ts(1,14,15),'bank:read-solver')],
            work=[labor(WRITE,ts(1,13),ts(1,14),'work:write-solver'),labor(READ,ts(1,14),ts(1,15),'work:read-solver')],updates=[update(WRITE,'COMPLETE'),update(READ,'COMPLETE')],
            external=ev,receipts=[PENDING],avail=[[ts(2,13),ts(2,15)]])['transition']
        a=x['ma'](x['mr']('shift20',q));assert st(a)=='WINDOW_SHIFTED_RESEARCH_ONLY',a
        before=flow_view22(port(x['ss']()))
        mt('liquid_plus_transit_conserves_internal_principal',before['reported_account_total_minor']==70000 and before['reported_account_plus_in_transit_minor']==100000 and before['in_transit_minor']==30000)
        gg=FlowHistory(x['h'],Journal(x['path']),owns_session=x['owns'],mono=lambda:x['mono'][0])
        text=p20.B.replace('培训要600人民币和4小时','培训要250人民币和15分钟').replace('今天10点到15点','今天14点45分到15点')+p20.Q
        v=p20.start(x['h'],text);bind=p20.binding(v);x['owners'][(bind['session_id'],bind['session_instance'])]=x['o']
        z=gg.select_review(x['o'],x['tok'],'spare-plan',0,bind,'丙',SAVE);assert st(z)=='REVIEW_REQUIRED',z
        a=x['act'](z,'select_accept',SAVE,gg=gg);assert st(a)=='SAVED_FORECAST_ONLY',a
        e=x['ent']('spare-plan','培训','training');e['accounts']={'A':'spare'}
        z=gg.portfolio_review(x['o'],x['tok'],'spare-reserve',[e]);mt('native_solver_blocks_intransit_spend',st(z)=='INFEASIBLE',z)
        x['t'][0]=clock(ts(2,13,30));r=advreq(x,'arrive-solver',ts(2,13,30),60000,40000,[transfer(ARRIVE22,ts(2,13,15),'bank:in-solver')])
        a=x['act'](gg.advance_review(x['o'],x['tok'],r),'advance_accept',ADVANCE,gg=gg);assert st(a)=='SEGMENTS_RECONCILED_REPORTED_ONLY',a
        after=flow_view22(port(x['ss']()))
        mt('arrival_changes_liquidity_not_total_or_budget',after['reported_account_total_minor']==100000 and after['reported_account_plus_in_transit_minor']==before['reported_account_plus_in_transit_minor'] and after['in_transit_minor']==0 and remaining20(x['ss']())['caps']['cash_remaining']==60000)
        z=gg.portfolio_review(x['o'],x['tok'],'spare-reserve',[e]);mt('native_solver_allows_after_actual_arrival',st(z)=='REVIEW_REQUIRED' and z['review']['placements'][0]['account']=='spare' and z['review']['placements'][0]['minor']==25000,z.get('reason'))
        a=x['act'](z,'portfolio_accept',RESERVE,gg=gg);mt('actual_source_bound_plan_reserved_after_arrival',st(a)=='RESEARCH_RESERVED_ONLY' and sum(v['minor'] for v in held(x['ss']()))==25000)
    # Ordinary month-end transition through repeated windows: pending never becomes automatic credit.
    with TemporaryDirectory() as d:
        x=setup(d);advance_through_three(x);debt=dict(id=DUE['id'],account='wallet',minor=10000,scope='UNREFLECTED_EXISTING_HOLD')
        steps=0;ok=True
        while clock(port(x['ss']())['basis']['through'])<clock(feb(1)):
            p=port(x['ss']());cut=clock(p['basis']['through']);end=min(cut+timedelta(days=3),clock(feb(1)));x['t'][0]=cut;steps+=1
            pending=[dict(PENDING,at=None) if clock(PENDING['at'])<cut else PENDING]
            q=step('rolling'+str(steps),len(p['basis_history']),utcstamp(cut),utcstamp(end),75000,carry=[ctask(READ,5000,60)],holds=[HOLD,debt],receipts=pending)['transition']
            a=x['ma'](x['mr']('shift20',q))
            ok &= st(a)=='WINDOW_SHIFTED_RESEARCH_ONLY'
            if not ok:break
            ok &= flow_view22(port(x['ss']()))['in_transit_minor']==30000 and state_debt(x)['remaining']==10000
        mt('repeated_windows_preserve_overdue_and_intransit',ok and steps>=8)
        p=port(x['ss']());x['t'][0]=clock(feb(1));q=step('normal-close',len(p['basis_history']),feb(1),feb(4),75000,carry=[ctask(READ,5000,60)],holds=[HOLD,debt],receipts=[dict(PENDING,at=None)],nb=budget('feb-normal',60000,4800,feb(1),march(1)),provenance=CURRENT_CAP)['transition']
        a=x['ma'](x['mr']('close20',q),'close20')
        mt('normal_month_close_intransit_no_credit',st(a)=='MONTH_CLOSED_RESEARCH_ONLY' and flow_view22(port(x['ss']()))['in_transit_minor']==30000 and state_transfer(x)['expected_arrival_elapsed'] and state_debt(x)['remaining']==10000 and remaining20(x['ss']())['caps']['cash_spent']==0,a.get('reason'))
        mt('old_pending_receipt_date_passed_not_funds',port(x['ss']())['basis']['accounts']['wallet']['opening']==75000 and port(x['ss']())['basis']['accounts']['spare']['opening']==10000 and port(x['ss']())['basis']['receipts'][0]['at'] is None)
    # More than one installment within one actual report, reordered input. Exact final remainder required.
    with TemporaryDirectory() as d:
        x=setup(d);x['t'][0]=clock(ts(2,13));n=len(port(x['ss']())['basis_history'])
        ev=[late(10000,ts(2,13)),installment(4000,ts(2,12,30),'bank:two'),transfer(DISPATCH22,ts(2,12),'bank:split'),installment(6000,ts(2,9),'bank:one')]
        q=step('multi-part',n,ts(2,13),ts(5,13),125000,external=ev,carry=[ctask(READ,5000,60),ctask(WRITE,50000,60)],holds=[HOLD,dict(id=DUE['id'],account='wallet',minor=10000,scope='UNREFLECTED_EXISTING_HOLD')],receipts=[PENDING])['transition']
        a=x['ma'](x['mr']('shift20',q));mt('multiple_installments_sorted_before_overdue',st(a)=='WINDOW_SHIFTED_RESEARCH_ONLY' and state_debt(x)['paid']==10000 and state_debt(x)['remaining']==10000 and [v['receipt'] for v in state_debt(x)['payments']]==['bank:one','bank:two'],a.get('reason'))
    # Legacy PF21 overdue debt already recorded before the new gateway, immutable old row remains.
    with TemporaryDirectory() as d:
        x=setup(d,transfer=False,legacy=True);x['t'][0]=clock(ts(10,12,30));r=jan_complete(x);tq=r['steps'][0]['transition'];tq['external'][0]=dict(kind=OVERDUE_KIND,ref=DUE['id'],account='wallet',minor=20000,as_of=ts(10,12,30),scope=OVERDUE_SCOPE,evidence='fiction')
        tq['closing']['accounts']['wallet']['opening']=130000;tq['next_window']['accounts']['wallet']['opening']=130000;tq['next_window']['holds'].append(dict(id=DUE['id'],account='wallet',minor=20000,scope='UNREFLECTED_EXISTING_HOLD'))
        a=x['accept'](x['review'](r));assert st(a)=='RECOVERED_REPORTED_ONLY',a
        oldrow=deepcopy(port(x['ss']())['external19']['overdue21'][0])
        gg=FlowHistory(x['h'],Journal(x['path']),owns_session=x['owns'],mono=lambda:x['mono'][0])
        def adv(v):return x['act'](gg.advance_review(x['o'],x['tok'],v),'advance_accept',ADVANCE,gg=gg)
        x['t'][0]=clock(ts(10,12,45));r=advreq(x,'legacy-part',ts(10,12,45),123000,10000,[installment(7000,ts(10,12,40),'bank:legacy-part')])
        a=adv(r);mt('legacy_overdue_partial_migration',st(a)=='SEGMENTS_RECONCILED_REPORTED_ONLY' and state_debt(x)['origin']=='PF21_OVERDUE' and state_debt(x)['remaining']==13000 and port(x['ss']())['external19']['overdue21'][0]==oldrow,a.get('reason'))
        x['t'][0]=clock(ts(10,13));r=advreq(x,'legacy-final',ts(10,13),110000,10000,[ext('PAY_HOLD',ref=DUE['id'],receipt='bank:legacy-final',account='wallet',minor=13000,at=ts(10,12,50))])
        a=adv(r);mt('legacy_full_remainder_supported',st(a)=='SEGMENTS_RECONCILED_REPORTED_ONLY' and state_debt(x)['remaining']==0 and overdue_status22(port(x['ss']()))['resolved'][0]['receipt']=='bank:legacy-final' and port(x['ss']())['external19']['overdue21'][0]==oldrow,a.get('reason'))
    assert set(cases)=={v['id'] for v in rows},(set(cases)-{v['id'] for v in rows},{v['id'] for v in rows}-set(cases))
    result=dict(evidence_class='PUBLIC_SYNTHETIC_DEVELOPMENT',passed=sum(v['pass_'] for v in rows),count=len(rows),rows=rows)
    (ROOT/'integration_results.json').write_text(json.dumps(result,ensure_ascii=False,indent=2))
    print(result['passed'],'/',result['count'])
    for row in rows:
        if not row['pass_']:print(row['id'],row['expected'],row['actual'],row['detail'])
    assert result['count']==result['passed']
if __name__=='__main__':main()
