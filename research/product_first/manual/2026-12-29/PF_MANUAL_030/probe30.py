"""Author-frozen public synthetic host journeys. Results include all executed checks."""
from pathlib import Path
from tempfile import TemporaryDirectory
from copy import deepcopy
import json
from product30 import LiveResourceHistory
from session30 import LiveResourceSession
from resource30 import ACTION,SAVE,F,bounds,check_scope
from product25 import SAVE_GOAL,OBS_ACTION
from product24 import DATED_ACTION
from case25 import base
from probe20 import ts,budget,win,account,request
from probe19 import ext
from probe13 import host
from gateway22 import Journal,MONTH_OPEN,ADVANCE,clock,port,remaining20
from probe22 import setup as setup22,first,second,third,cross,flow_view22,GAP_ACTION
from probe20 import setup as setup20,first_shift
from gateway22 import WINDOW_SHIFT
HERE=Path(__file__).parent
TURNS=['我想安排学习和职业准备。']
ZERO=dict(cash_minor=0,minutes=0)
PEND=dict(id='pending:fiction',account='wallet',minor=30000,at=ts(1,9,15),kind='PENDING_EXTERNAL_RECEIPT')

def fixture(d):
    t=[clock(ts(1))];h=host(d,t);j=Journal(Path(d)/'journal.sqlite');o='fiction';tok=j.grant(o,True);other=j.grant('other',True)
    g=LiveResourceHistory(h,j,owns_session=lambda w,b:False)
    def accept(q,method,action,who=o,token=tok):
        if q['status']!='REVIEW_REQUIRED':return q
        return getattr(g,method)(who,token,q['challenge'],q['digest'],action)
    a=accept(g.month_review(o,tok,'open20',dict(budget=budget(cash=100000,time=300),window=win('open',ts(1),ts(3,23),account(60000,10000,'opening'),[[ts(1,10),ts(1,15)]],receipts=[PEND]))),'month_accept',MONTH_OPEN);assert a['status']=='MONTH_OPENED_RESEARCH_ONLY',a
    t[0]=clock(ts(1,9));a=accept(g.advance_review(o,tok,request('morning',1,ts(1,9),account(60000,10000,'morning'))),'advance_accept',ADVANCE);assert a['status']=='SEGMENTS_RECONCILED_REPORTED_ONLY',a
    def snap():return j.view(o,tok)
    def save(record,s,chosen=['guided']):
        q=g.plan_review(o,tok,record,0,TURNS,s,chosen);a=accept(q,'plan_accept',SAVE_GOAL);assert a['status']=='GOAL_PLAN_SAVED_ONLY',a
    a=base(False);a['tasks'][0]['cash_minor']=40000;a['tasks'][0]['minutes']=120;a['periods'][0]['mandatory']=ZERO
    save('A',a)
    b=deepcopy(a);b['goals'][0]['label']='职业准备';b['tasks'][0]['id']='prepB';b['tasks'][0]['label']='准备作品';b['tasks'][1]['id']='courseB';b['tasks'][1]['label']='完成作品';b['tasks'][1]['predecessors']=['prepB'];b['paths'][0]['tasks']=['prepB','courseB'];save('B',b)
    return locals()

def main():
    checks=[];journeys=[]
    def ck(id,ok,detail=None):
        checks.append(dict(id=id,pass_=bool(ok),detail=detail))
        if not ok:print('FAIL',id,str(detail)[:1200])
    def trace(id,steps,correct):
        journeys.append(dict(id=id,pass_=bool(correct),actions=len(steps),question_displays=sum(x.get('question_count',0) for x in steps),record_writes=sum(x.get('record_write',False) for x in steps),statuses=[x['status'] for x in steps]))
    with TemporaryDirectory() as d:
        x=fixture(d);g=x['g'];o=x['o'];tok=x['tok'];t=x['t'];snap=x['snap'];accept=x['accept'];u=LiveResourceSession(g)
        def e():return g.resource_envelope(o,tok)
        def step(a,k,p=None):return u.step(o,tok,a['session'],a['revision'],k,p or {})
        def confirm(a):return step(a,'confirm',dict(action=a['detail']['review']['action'],review_hash=a['detail']['review_hash']))
        def joint(patches=[]):
            z=g.live_coordination_draft(o,tok,TURNS,['A','B']);assert z['status']=='LIVE_JOINT_DRAFT_ONLY',z
            return g.live_coordination_compare(o,tok,TURNS,['A','B'],z['packet_hash'],ZERO,patches,[],ACTION)
        def draft():return g.live_reconciliation_draft(o,tok,'A',TURNS)
        def compare(d,retire=[],extra=ZERO,patches=[],act=ACTION):return g.live_reconciliation_compare(o,tok,'A',TURNS,d['packet_hash'],retire,extra,patches,act)
        def review(d,retire=[],extra=ZERO,patches=[]):return g.live_reconciliation_review(o,tok,'A',TURNS,d['packet_hash'],retire,extra,patches,ACTION)
        original=snap();z=e();assert z['status']=='RESOURCE_ENVELOPE_ONLY',z;p=z['packet']
        ck('fresh_current_reported_cash_excludes_expected_receipt',p['reported_balances']=={'wallet':60000,'spare':10000} and p['pending_receipts_minor']==30000 and p['new_work_bound']=={'cash_minor':70000,'minutes':300},p)
        ck('read_only_resource_explanation',snap()==original and not z['record_write'])
        ck('other_owner_denied',g.resource_envelope('other',tok)['status']=='UNKNOWN' and g.live_reconciliation_draft('other',x['other'],'A',TURNS)['status']=='UNKNOWN')
        # Ordinary session uses one card; no raw structured numeric input to view resources.
        a=u.start(o,tok,'我还有多少可用的资金和时间？');steps=[a];a=step(a,'resource_live');steps.append(a)
        ck('resource_card_uses_confirmed_bound_and_pending_separation',a['status']=='RESOURCE_ENVELOPE_ONLY' and any('700' in s for s in a['display']['body']) and any('300' in s for s in a['display']['body']),a)
        trace('resource_card',steps,a['status']=='RESOURCE_ENVELOPE_ONLY');old_card=a
        q=joint();assert q['status']=='JOINT_COMPARISON_ONLY',q
        ck('two_individually_fit_joint_shortfall', [r['status'] for r in q['rows']]==['FEASIBLE_UNDER_DECLARED_COMMON_AND_PLAN_CAPS']*2+['INFEASIBLE'],q['rows'])
        ck('joint_neither_reserves_nor_changes_goals',snap()==original)
        d0=draft();assert d0['status']=='LIVE_REPLAN_DRAFT_ONLY',d0
        ck('wrong_scope_rejected',compare(d0,act='guess')['status']=='UNKNOWN')
        ck('unknown_extra_mandatory_rejected',compare(d0,extra={'cash_minor':None,'minutes':0})['status']=='UNKNOWN')
        ck('current_ledger_bound_cannot_be_overridden',compare(d0,patches=[dict(field=['periods','m1','capacity','cash_minor'],value=999999)])['status']=='UNKNOWN')
        a=compare(d0,extra=dict(cash_minor=40000,minutes=0));ck('additional_mandatory_is_not_ignored',a['projection']['status']=='INFEASIBLE',a)
        a=compare(d0);ck('fresh_resource_values_are_prefilled',a['scenario']['periods'][0]['capacity']==p['new_work_bound'] and a['scenario']['periods'][0]['mandatory']==ZERO and a['projection']['status']==F,a)
        ck('future_capacity_remains_user_assumption',a['scenario']['periods'][1]==original['state']['goals25']['A']['versions'][0]['body']['scenario']['periods'][1])
        ck('replan_preview_no_write',snap()==original)
        # Save through ordinary session review; exact generation & source bind inside SQLite transaction.
        a=u.start(o,tok,TURNS[0]);steps=[a]
        if a['route']!='goal':a=step(a,'choose_route',dict(route='goal'));steps.append(a)
        a=step(a,'goal_progress',dict(record='A'));steps.append(a)
        a=step(a,'live_replan_draft');steps.append(a);assert a['status']=='LIVE_REPLAN_DRAFT_ONLY',a
        pkt=a['detail']['packet_hash'];a=step(a,'live_replan_compare',dict(packet_hash=pkt,retire=[],extra=ZERO,patches=[],action=ACTION));steps.append(a)
        ck('ordinary_session_live_replan_comparison',a['status']=='LIVE_REPLAN_COMPARISON_ONLY' and a['detail']['projection']['status']==F,a)
        a=step(a,'live_replan_review');steps.append(a);assert a['status']=='REVIEW_REQUIRED',a
        ck('review_still_read_only',snap()==original)
        b=confirm(a);steps.append(b);assert b['status']=='GOAL_PLAN_SAVED_ONLY',b
        trace('live_resource_to_saved_residual',steps,b['status']=='GOAL_PLAN_SAVED_ONLY')
        s=snap();v=s['state']['goals25']['A']['versions'][-1]['body']
        ck('persisted_resource_source_and_immutable_original',v['resource30']['basis_hash']==p['basis_hash'] and v['resource30']['new_work_bound']==p['new_work_bound'] and s['state']['goals25']['A']['versions'][0]==original['state']['goals25']['A']['versions'][0])
        ck('plan_save_zero_actual_ledger_delta',s['state']['portfolio']==original['state']['portfolio'])
        ck('saved_binding_current',g.goal_progress(o,tok,'A')['progress']['live_resource_binding_current'] is True)
        st=g.first_stage(o,tok,'A',TURNS);dc=g.date_context(o,tok);assert st['status']=='CURRENT_STAGE_DRAFT_ONLY',st
        req=dict(packet_hash=st['packet_hash'],generation=dc['generation'],basis_hash=dc['basis_hash'],tasks={'prep':dict(account='wallet',release=ts(1,10),deadline=ts(1,15))},dependencies=[],options=[['prep']])
        v=g.current_stage_trial(o,tok,'A',TURNS,st['plan_digest'],req,DATED_ACTION)
        ck('same_snapshot_native_account_and_time_witness',v['status']=='DATED_COMPARISON_ONLY' and v['rows'][0]['status']=='FEASIBLE',v)
        # Aggregate cash/time certificate cannot replace per-account/contiguous schedule witness.
        xx=deepcopy(req);xx['tasks']['prep']['account']='spare';v=g.current_stage_trial(o,tok,'A',TURNS,st['plan_digest'],xx,DATED_ACTION)
        ck('aggregate_bound_does_not_override_per_account_shortfall',v['status']=='DATED_COMPARISON_ONLY' and v['rows'][0]['status']=='INFEASIBLE')
        xx=deepcopy(req);xx['tasks']['prep']['deadline']=ts(1,11);v=g.current_stage_trial(o,tok,'A',TURNS,st['plan_digest'],xx,DATED_ACTION)
        ck('aggregate_bound_does_not_override_short_task_window',v['status']=='DATED_COMPARISON_ONLY' and v['rows'][0]['status']=='INFEASIBLE')
        # Prepare concurrent live review; actual received funds change the resource version.
        d1=draft();q=review(d1);assert q['status']=='REVIEW_REQUIRED',q
        t[0]=clock(ts(1,9,15));stale=e();ck('stale_resource_is_last_report_only',stale['status']=='RESOURCE_ENVELOPE_BLOCKED' and stale['packet']['new_work_bound'] is None and not stale['packet']['fresh'])
        cached=step(old_card,'view');ck('cached_resource_view_refreshes_stale_state',cached['status']=='RESOURCE_ENVELOPE_BLOCKED',cached)
        ck('time_passage_blocks_use_of_saved_resource_plan',g.first_stage(o,tok,'A',TURNS)['status']=='UNKNOWN')
        r=request('received',2,ts(1,9,15),account(90000,10000,'received'),external=[ext('RECEIVE_PENDING',ref=PEND['id'],receipt='receipt:fiction',account='wallet',minor=30000,at=ts(1,9,15))])
        a=accept(g.advance_review(o,tok,r),'advance_accept',ADVANCE);assert a['status']=='SEGMENTS_RECONCILED_REPORTED_ONLY',a
        p2=e()['packet'];ck('confirmed_receipt_raises_liquidity_once',p2['new_work_bound']=={'cash_minor':100000,'minutes':300} and p2['pending_receipts_minor']==0 and p2['spent']['cash_spent']==0,p2)
        ck('actual_receipt_invalidates_stale_review_and_packet',accept(q,'live_reconciliation_accept',SAVE)['status']=='UNKNOWN' and compare(d1)['status']=='UNKNOWN')
        ck('old_saved_plan_stale_after_new_actual_basis',g.goal_progress(o,tok,'A')['progress']['live_resource_binding_current'] is False and g.first_stage(o,tok,'A',TURNS)['status']=='UNKNOWN')
        j1=joint();ck('joint_affected_stale_plan_unknown_unaffected_plan_evaluable', [v['status'] for v in j1['rows']]==['UNKNOWN','FEASIBLE_UNDER_DECLARED_COMMON_AND_PLAN_CAPS','UNKNOWN'],j1['rows'])
        # Refresh A against new evidence; then joint now fits without changing actual ledger.
        before=snap();d2=draft();q=review(d2);assert q['status']=='REVIEW_REQUIRED',q
        b=accept(q,'live_reconciliation_accept',SAVE);assert b['status']=='GOAL_PLAN_SAVED_ONLY',b
        ck('new_resource_revision_preserves_actual_ledger',snap()['state']['portfolio']==before['state']['portfolio'])
        j2=joint();ck('receipt_cannot_resolve_independent_future_capacity_shortfall',j2['rows'][-1]['status']=='INFEASIBLE',j2['rows'])
        j3=joint([dict(field=[1,'capacity','cash_minor'],value=120000),dict(field=[1,'capacity','minutes'],value=420)]);ck('joint_after_actual_receipt_and_explicit_future_assumptions',all(v['status']=='FEASIBLE_UNDER_DECLARED_COMMON_AND_PLAN_CAPS' for v in j3['rows']),j3['rows'])
        a=u.start(o,tok,TURNS[0]);steps=[a]
        if a['route']!='goal':a=step(a,'choose_route',dict(route='goal'));steps.append(a)
        a=step(a,'live_joint_draft',dict(records=['A','B']));steps.append(a);assert a['status']=='LIVE_JOINT_DRAFT_ONLY',a
        a=step(a,'live_joint_compare',dict(packet_hash=a['detail']['packet_hash'],extra=ZERO,patches=[dict(field=[1,'capacity','cash_minor'],value=120000),dict(field=[1,'capacity','minutes'],value=420)],shared=[],action=ACTION));steps.append(a)
        ck('full_joint_ui_comparison',a['status']=='LIVE_JOINT_COMPARISON_ONLY' and len(a['detail']['rows'])==3,a)
        trace('joint_comparison_with_current_resource',steps,a['status']=='LIVE_JOINT_COMPARISON_ONLY');old_joint=a
        # Record completion report, no automatic actual expense/effort; prior source-based revisions remain frozen.
        q=g.outcome_review(o,tok,'A',3,'add','obs1','GENESIS',dict(goal='learn',metric='完成练习',unit='题',observed_at=ts(1,9,15),value=None,completed_tasks=['prep'],effort_record_ids=[]))
        a=accept(q,'outcome_accept',OBS_ACTION['add']);assert a['status']=='GOAL_OUTCOME_REPORTED_ONLY',a
        ck('cached_joint_result_invalidated_by_outcome_write',step(old_joint,'view')['status']=='UNKNOWN')
        d=draft();proof=d['packet']['reconciliation']['evidence']['candidates'][0]
        ck('completion_receipt_does_not_infer_actual_finance_or_outcome',proof['task']=='prep' and d['packet']['resource']['spent']['cash_spent']==0 and not g.goal_progress(o,tok,'A')['progress']['current_projection_live'])
        pp=[dict(field=['tasks','course','earliest'],value='m1'),dict(field=['tasks','course','latest'],value='m1')]
        q=review(d,['prep'],ZERO,pp);assert q['status']=='REVIEW_REQUIRED',q
        b=accept(q,'live_reconciliation_accept',SAVE);assert b['status']=='GOAL_PLAN_SAVED_ONLY',b
        v=snap()['state']['goals25']['A']['versions'][-1]['body']
        ck('actual_evidence_and_completion_lineage_both_saved',v['reconciliation29']['retired'][0]['task']=='prep' and v['resource30']['basis_hash']==p2['basis_hash'] and v['scenario']['paths'][0]['expected_value'] is None)
        ck('native_ledger_never_modified_by_feedback_replan',snap()['state']['portfolio']==before['state']['portfolio'])
    # Actual inherited monthly/short-window reservations and partial payment: no invented scheduling or duplicate deduction.
    with TemporaryDirectory() as d:
        x=setup20(d);g=LiveResourceHistory(x['h'],x['j'],owns_session=x['owns']);o=x['o'];tok=x['tok']
        z=g.resource_envelope(o,tok);ck('unresolved_partial_work_blocks_new_bound',z['status']=='RESOURCE_ENVELOPE_BLOCKED' and z['packet']['new_work_bound'] is None,z)
        x['t'][0]=clock(ts(1,12,45));a=x['ma'](x['mr']('shift20',first_shift(x)));assert a['status']=='WINDOW_SHIFTED_RESEARCH_ONLY',a
        z=g.resource_envelope(o,tok);assert z['status']=='RESOURCE_ENVELOPE_ONLY',z;p=z['packet']
        ck('future_and_scheduled_commitments_each_deducted_once',p['spent']['cash_spent']==35000 and p['reserved']['cash']==55000 and p['monthly_uncommitted']['cash']==0 and p['new_work_bound']['cash_minor']==0,p)
        ck('reported_native_identity_conflicts_exposed',set(['read','write'])<=set(p['actual_task_identity_conflicts']),p)
        test=base(False);test['periods'][0]['end']='2027-02-01'
        for name,mut,ids in [('existing_native_identity',lambda s:None,['read']),('mismatched_currency',lambda s:s.update(currency='USD'),[]),('mismatched_timezone',lambda s:s.update(timezone_offset_minutes=0),[]),('shorter_period_window',lambda s:s['periods'][0].update(end='2027-01-02'),[])]:
            sc=deepcopy(test);mut(sc)
            try:check_scope(p,sc,ids);result=False
            except ValueError:result=True
            ck(name+'_rejected',result)
    # Inherited actual transfer/debt reconciliation, gap recovery, and settlement.
    with TemporaryDirectory() as d:
        x=setup22(d);g=LiveResourceHistory(x['h'],x['j'],owns_session=x['owns']);o=x['o'];tok=x['tok']
        for cut,fn in [(ts(2,10),first),(ts(2,13),second),(ts(3,10),third)]:
            x['t'][0]=clock(cut);a=x['adv'](fn(x));assert a['status']=='SEGMENTS_RECONCILED_REPORTED_ONLY',a
            z=g.resource_envelope(o,tok);assert z['status'] in ('RESOURCE_ENVELOPE_BLOCKED','RESOURCE_ENVELOPE_ONLY'),z
            p=z['packet']
            if fn==second:
                ck('actual_dispatched_transfer_not_available_and_overdue_blocks',p['in_transit_minor']==30000 and p['reported_balances']==dict(wallet=79000,spare=10000) and p['new_work_bound'] is None and p['blocked_reason']=='overdue_mandatory_payment',p)
            if fn==third:ck('partial_debt_remains_blocking',p['outstanding_tracked_debt_minor']==10000 and p['new_work_bound'] is None,p)
        x['t'][0]=clock(ts(5,12,30,2));a=x['accept'](x['review'](cross(x)));assert a['status']=='RECOVERED_REPORTED_ONLY',a
        z=g.resource_envelope(o,tok);assert z['status']=='RESOURCE_ENVELOPE_ONLY',z;p=z['packet']
        ck('actual_transfer_arrival_and_debt_settlement_reopen_new_month',p['in_transit_minor']==0 and p['outstanding_tracked_debt_minor']==0 and p['month_end']=='2027-03-01' and p['reported_balances']==dict(wallet=80000,spare=40000),p)
        ck('old_month_actuals_not_used_as_new_month_cap',p['spent']['cash_spent']==0 and p['monthly_uncommitted']['cash']==60000,p)
    out=dict(checks=checks,journeys=journeys)
    (HERE/'results30.json').write_text(json.dumps(out,ensure_ascii=False,indent=2,default=str))
    for k,v in out.items():print(k,sum(x['pass_'] for x in v),'/',len(v))
    print('journeys',[(v['id'],v['actions'],v['question_displays'],v['record_writes']) for v in journeys])
    assert all(x['pass_'] for v in out.values() for x in v)
if __name__=='__main__':main()
