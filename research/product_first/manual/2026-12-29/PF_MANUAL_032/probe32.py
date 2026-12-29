"""Frozen public, same-author synthetic product journeys, negative controls and scoped mathematical reference."""
from pathlib import Path
from tempfile import TemporaryDirectory
from copy import deepcopy
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
import json,sqlite3
from product32 import ActionHistory
from session32 import ActionSession
from action32 import SCOPE,RESERVE,SETTLE_SCOPE,FEEDBACK,canonical,TYPE,SOURCE_PREFIX,action_rows
from product25 import SAVE_GOAL,OBS_ACTION
from product23 import hashval
from product24 import DATED_ACTION
from resource30 import ACTION as LIVE,SAVE
from portfolio import CANCEL
from gateway22 import ADVANCE,Journal,clock,port,FLEX,REPLAN
from probe30 import fixture,TURNS,ZERO,PEND
from probe20 import ts,budget,win,account,request
from probe19 import ext,rem,update
from probe13 import host
from case25 import base
HERE=Path(__file__).parent

def main():
    checks=[];journeys=[];oracle=[]
    def ck(id,ok,detail=None):
        checks.append(dict(id=id,pass_=bool(ok),detail=detail))
        if not ok:print('FAIL',id,str(detail)[:1000])
    def journey(id,steps,ok,capacities=0):
        journeys.append(dict(id=id,pass_=bool(ok),statuses=[x['status'] for x in steps],actions=len(steps),
            displayed_questions=sum(x.get('question_count',0) for x in steps),record_writes=sum(x.get('record_write',False) for x in steps),
            repeated_capacity_values=capacities))
    def get(d):
        x=fixture(d);g=ActionHistory(x['h'],x['j'],owns_session=lambda w,b:False);o=x['o'];t=x['tok']
        def snap():return x['j'].view(o,t)
        def accept(q,m,a):
            return getattr(g,m)(o,t,q['challenge'],q['digest'],a) if q['status']=='REVIEW_REQUIRED' else q
        def draft(record='A'):return g.goal_action_draft(o,t,record,TURNS)
        def review(a,record='A',acct='wallet',start=ts(1,10),end=ts(1,15),action=SCOPE):
            task='prep' if record=='A' else 'prepB'
            return g.goal_action_review(o,t,record,TURNS,a['packet_hash'],{task:dict(account=acct,release=start,deadline=end)},action)
        return locals()
    # Principal scenario: home => current stage => exact review => reserve => actual partial => complete => linked feedback => residual.
    with TemporaryDirectory() as d:
        v=get(d);x=v['x'];g=v['g'];o=v['o'];t=v['t'];snap=v['snap'];accept=v['accept'];draft=v['draft'];review=v['review'];baseline=snap()
        u=ActionSession(g)
        def step(a,k,p=None):return u.step(o,t,a['session'],a['revision'],k,p or {})
        def confirm(a):return step(a,'confirm',dict(action=a['detail']['review']['action'],review_hash=a['detail']['review_hash']))
        home=u.start(o,t,'查看个人决策首页');steps=[home]
        a=step(home,'home_goal',dict(packet_hash=home['detail']['packet_hash'],record='A'));steps.append(a)
        a=step(a,'goal_action_draft');steps.append(a);assert a['status']=='GOAL_ACTION_DRAFT_ONLY',a
        z=a['detail']['packet'];ck('draft_preserves_true_saved_plan_source',z['plan_digest']==baseline['state']['goals25']['A']['versions'][-1]['digest'] and z['stage']['form']['items'][0]['cash_minor']==40000)
        ck('draft_has_only_current_tasks_no_future_inference',[i['id'] for i in z['stage']['form']['items']]==['prep'] and z['resource']['pending_receipts_minor']==30000)
        olda=draft('A');oldb=draft('B');assert olda['status']==oldb['status']=='GOAL_ACTION_DRAFT_ONLY'
        ck('no_scope_permission_no_review',review(olda,action='guess')['status']=='UNKNOWN')
        ck('wrong_account_fails_despite_aggregate',review(olda,acct='spare')['status']=='GOAL_ACTION_NOT_RESERVED')
        ck('short_window_fails_despite_total_time',review(olda,end=ts(1,11))['status']=='GOAL_ACTION_NOT_RESERVED')
        ck('outside_basis_rejected',review(olda,end=ts(4,10))['status']=='UNKNOWN')
        ck('unstarted_confirmation_rejects_current_or_past_release',review(olda,start=ts(1,9))['status']=='UNKNOWN')
        ck('owner_isolation',g.goal_action_draft('other',t,'A',TURNS)['status']=='UNKNOWN' and g.goal_action_status('other',x['other'],'A')['status']=='UNKNOWN')
        qa=review(olda);qb=review(oldb,'B');assert qa['status']==qb['status']=='REVIEW_REQUIRED'
        ck('review_neither_creates_anchor_nor_reservation',snap()==baseline)
        b=step(a,'goal_action_review',dict(packet_hash=a['detail']['packet_hash'],mapping={'prep':dict(account='wallet',release=ts(1,10),deadline=ts(1,15))},action=SCOPE));steps.append(b);assert b['status']=='REVIEW_REQUIRED',b
        ck('review_exposes_actual_amount_and_time',any('400 CNY' in s for s in b['display']['body']))
        ck('wrong_confirmation_rejected',g.goal_action_accept(o,t,qa['challenge'],qa['digest'],'guess')['status']=='UNKNOWN' and snap()==baseline)
        c=confirm(b);steps.append(c);assert c['status']=='GOAL_ACTION_RESERVED_ONLY',c
        journey('home_to_exact_research_reservation',steps,c['status']=='GOAL_ACTION_RESERVED_ONLY')
        bid=c['detail']['bundle'];s=snap();p=port(s['state']);entry=p['bundles'][bid]['selection'][0];key=entry['record'];tid=entry['tasks']['prep'];item=s['state']['records'][key]
        ck('typed_source_persisted_atomically_with_same_portfolio',item['record_type']==TYPE and key.startswith(SOURCE_PREFIX) and tid==canonical('A','prep') and len(p['bundles'])==1)
        ck('typed_anchor_not_fabricated_native_binding',item['versions'][0]['forecast']['type']==TYPE and 'binding' not in item['versions'][0]['forecast'] and item['versions'][0]['observations']==[])
        ck('reserve_no_actual_or_goal_write',p['basis']==baseline['state']['portfolio']['basis'] and s['state']['goals25']==baseline['state']['goals25'] and not c['resource_ledger_write'] and c['record_write'])
        r=g.resource_envelope(o,t)['packet'];ck('single_existing_ledger_hold_masks_cash_and_time',r['new_work_bound']=={'cash_minor':30000,'minutes':180} and r['reserved']=={'cash':40000,'time':120},r)
        ck('old_individual_draft_or_review_stale',review(oldb,'B')['status']=='UNKNOWN' and accept(qb,'goal_action_accept',RESERVE)['status']=='UNKNOWN' and accept(qa,'goal_action_accept',RESERVE)['status']=='UNKNOWN')
        ck('replayed_session_confirm_rejected',confirm(b)['status']=='UNKNOWN')
        ck('same_goal_and_legacy_stage_blocked',draft()['status']=='UNKNOWN' and g.first_stage(o,t,'A',TURNS)['status']=='UNKNOWN')
        ck('linked_goal_joint_comparison_marks_unknown',g.live_coordination_draft(o,t,TURNS,['A','B'])['status']=='LIVE_JOINT_DRAFT_ONLY')
        jd=g.live_coordination_draft(o,t,TURNS,['A','B']);jr=g.live_coordination_compare(o,t,TURNS,['A','B'],jd['packet_hash'],ZERO,[],[],LIVE)
        ck('linked_goal_joint_stage_cannot_double_count',jr['status']=='JOINT_COMPARISON_ONLY' and jr['rows'][0]['status']=='UNKNOWN' and jr['rows'][-1]['status']=='UNKNOWN')
        b1=draft('B');ck('other_plan_cannot_spend_same_cash',review(b1,'B')['status']=='GOAL_ACTION_NOT_RESERVED')
        ck('old_native_forecast_and_feedback_paths_refuse_typed_anchor',g.preflight(o,t,[entry])['status']=='UNKNOWN' and g.feedback_review(o,t,key,1,0,'add','fake',{},ts(1,12),'fake')['status']=='UNKNOWN')
        ck('no_goal_replan_or_delete_while_held',g.reconciliation_draft(o,t,'A',TURNS)['status']=='UNKNOWN' and g.goal_delete_review(o,t,'A',z['plan_digest'],'GENESIS')['status']=='UNKNOWN')
        q=g.goal_action_cancel_review(o,t,'A',bid);ck('before_use_release_review_only',q['status']=='REVIEW_REQUIRED' and snap()==s)
        ck('cancel_wrong_goal_refused',g.goal_action_cancel_review(o,t,'B',bid)['status']=='UNKNOWN')
        # Reopen journal and recover source independently of live native conversation. A digest-valid state must still verify source linkage.
        gg=ActionHistory(x['h'],Journal(x['j'].path),owns_session=lambda w,b:False)
        ck('reopen_source_and_actual_portfolio_progress',gg.goal_action_status(o,t,'A')['summary']['active_count']==1 and gg.progress(o,t)['status']=='PROGRESS_ONLY')
        tampered=deepcopy(s['state']);tampered['portfolio']['bundles'][bid]['source_snapshot']['descriptors'][0]['problem']['tasks']['prep']['minor']=1
        try:action_rows(tampered,'A',g.goal_record(tampered,'A'));ok=False
        except ValueError:ok=True
        ck('source_snapshot_integrity_check',ok)
        # First actual segment through product card, including explicit all-account reported balances.
        a=step(c,'goal_action_status');x['t'][0]=clock(ts(1,11));a=step(a,'view');steps=[a]
        a=step(a,'goal_action_settlement_draft',dict(bundle=bid,task='prep'));steps.append(a);assert a['status']=='GOAL_ACTION_SETTLEMENT_DRAFT_ONLY',a
        partial=dict(payments=[dict(receipt='pay:32a',minor=15000,at=ts(1,10),evidence='fiction')],work=[dict(segment='work32a',start=ts(1,10),end=ts(1,11),evidence='fiction')],
            status='PARTIAL',remaining=rem(20000,60,'SCHEDULED',ts(1,11),ts(1,12)),evidence='fiction',
            accounts=dict(wallet=dict(opening=45000,basis='balance32:1:wallet'),spare=dict(opening=10000,basis='balance32:1:spare')))
        d0=a['detail'];bad=deepcopy(partial);bad['accounts']['wallet']['opening']=46000
        ck('actual_balance_mismatch_refused',g.goal_action_settlement_review(o,t,'A',bid,'prep',d0['packet_hash'],bad,SETTLE_SCOPE)['status']=='UNKNOWN')
        ck('actual_not_inferred_from_forecast',d0['packet']['previous_reported'] is None and d0['packet']['forecast']=={'cash_minor':40000,'minutes':120})
        ck('no_implicit_complete_window_scope',g.goal_action_settlement_review(o,t,'A',bid,'prep',d0['packet_hash'],partial,'guess')['status']=='UNKNOWN')
        b=step(a,'goal_action_settlement_review',dict(packet_hash=d0['packet_hash'],report=partial,action=SETTLE_SCOPE));steps.append(b);assert b['status']=='REVIEW_REQUIRED',b
        ck('actual_review_read_only',snap()==s)
        c=confirm(b);steps.append(c);assert c['status']=='SEGMENTS_RECONCILED_REPORTED_ONLY',c
        journey('selected_task_to_partial_actual',steps,c['status']=='SEGMENTS_RECONCILED_REPORTED_ONLY')
        z=g.goal_action_status(o,t,'A')['summary']['rows'][0]['tasks'][0]
        ck('partial_actual_and_remaining_separate',z['status']=='PARTIAL' and z['actual_reported']['minor']==15000 and z['actual_reported']['minutes']==60 and z['remaining']['minor']==20000 and z['remaining']['minutes']==60)
        p=g.resource_envelope(o,t)['packet'];ck('partial_money_not_double_counted',p['spent']['cash_spent']==15000 and p['reserved']=={'cash':20000,'time':60} and p['new_work_bound']=={'cash_minor':35000,'minutes':180},p)
        ck('partial_cannot_complete_goal_or_release',g.goal_action_feedback_draft(o,t,'A','learn')['status']=='UNKNOWN' and g.goal_action_cancel_review(o,t,'A',bid)['status']=='UNKNOWN')
        ck('old_actual_packet_cannot_repeat',g.goal_action_settlement_review(o,t,'A',bid,'prep',d0['packet_hash'],partial,SETTLE_SCOPE)['status']=='UNKNOWN')
        x['t'][0]=clock(ts(1,12))
        a=step(c,'goal_action_status');a=step(a,'goal_action_settlement_draft',dict(bundle=bid,task='prep'));assert a['status']=='GOAL_ACTION_SETTLEMENT_DRAFT_ONLY'
        last=dict(payments=[dict(receipt='pay:32b',minor=20000,at=ts(1,11,15),evidence='fiction')],work=[dict(segment='work32b',start=ts(1,11),end=ts(1,12),evidence='fiction')],
            status='COMPLETE',remaining=None,evidence='fiction',accounts=dict(wallet=dict(opening=25000,basis='balance32:2:wallet'),spare=dict(opening=10000,basis='balance32:2:spare')))
        bad=deepcopy(last);bad['payments'][0]['receipt']='pay:32a'
        ck('duplicate_actual_economic_identity_refused',g.goal_action_settlement_review(o,t,'A',bid,'prep',a['detail']['packet_hash'],bad,SETTLE_SCOPE)['status']=='UNKNOWN')
        b=step(a,'goal_action_settlement_review',dict(packet_hash=a['detail']['packet_hash'],report=last,action=SETTLE_SCOPE));assert b['status']=='REVIEW_REQUIRED',b
        c=confirm(b);assert c['status']=='SEGMENTS_RECONCILED_REPORTED_ONLY'
        zz=g.goal_action_status(o,t,'A')['summary']['rows'][0]['tasks'][0]
        ck('actual_complete_and_sunk_spend_source',zz['status']=='COMPLETE' and zz['actual_reported']['minor']==35000 and zz['forecast']['cash_minor']==40000 and zz['completion_receipt'] is not None)
        pp=g.resource_envelope(o,t)['packet'];ck('remaining_cap_after_complete_uses_actual_not_forecast',pp['spent']['cash_spent']==35000 and pp['reserved']=={'cash':0,'time':0} and pp['monthly_uncommitted']['cash']==65000 and pp['new_work_bound']['cash_minor']==35000)
        ck('actual_complete_does_not_infer_goal_outcome',g.goal_progress(o,t,'A')['progress']['goals'][0]['last_observed_value'] is None and g.goal_progress(o,t,'A')['progress']['goals'][0]['current_revision_completed_tasks'] is None)
        ck('terminal_work_before_feedback_blocks_new_trial_and_replan',draft()['status']=='UNKNOWN' and g.reconciliation_draft(o,t,'A',TURNS)['status']=='UNKNOWN')
        before=snap();a=step(c,'goal_action_status');steps=[a]
        a=step(a,'goal_action_feedback_draft',dict(goal='learn'));steps.append(a);assert a['status']=='GOAL_ACTION_FEEDBACK_DRAFT_ONLY'
        q=a['detail'];ck('linked_feedback_source_not_fake_outcome',q['packet']['actual_value'] is None and q['packet']['completed_tasks']==['prep'] and q['packet']['linked_completion'][0]==zz['completion_receipt'])
        ck('feedback_scope_or_non_cumulative_selection_rejected',g.goal_action_feedback_review(o,t,'A','learn',q['packet_hash'],[],q['packet']['observed_at'],FEEDBACK)['status']=='UNKNOWN')
        b=step(a,'goal_action_feedback_review',dict(packet_hash=q['packet_hash'],completed_tasks=['prep'],action=FEEDBACK));steps.append(b);assert b['status']=='REVIEW_REQUIRED',b
        x['t'][0]=clock(ts(1,12,1));ck('feedback_review_survives_clock_without_state_change',step(b,'view')['status']=='REVIEW_REQUIRED')
        c=confirm(b);steps.append(c);assert c['status']=='GOAL_OUTCOME_REPORTED_ONLY',c
        journey('actual_completion_to_linked_goal_feedback',steps,c['status']=='GOAL_OUTCOME_REPORTED_ONLY')
        after=snap();rep=after['state']['goals25']['A']['reports'][-1]
        ck('feedback_preserves_actual_ledger_and_historical_prediction',after['state']['portfolio']==before['state']['portfolio'] and after['state']['goals25']['A']['versions']==before['state']['goals25']['A']['versions'])
        ck('feedback_receipt_atomic_and_outcome_unknown',rep['body']['action32']['completion_receipts']==[zz['completion_receipt']] and rep['body']['report']['value'] is None)
        ck('duplicate_feedback_draft_refused',g.goal_action_feedback_draft(o,t,'A','learn')['status']=='UNKNOWN')
        # Refresh actual basis to next grid without inventing a new payment.
        x['t'][0]=clock(ts(1,12,15));req=request('ga32-refresh',len(after['state']['portfolio']['basis_history']),ts(1,12,15),account(25000,10000,'refresh32'))
        rv=g.advance_review(o,t,req);assert rv['status']=='REVIEW_REQUIRED',rv;assert accept(rv,'advance_accept',ADVANCE)['status']=='SEGMENTS_RECONCILED_REPORTED_ONLY'
        a=g.live_reconciliation_draft(o,t,'A',TURNS);assert a['status']=='LIVE_REPLAN_DRAFT_ONLY',a
        q=g.live_reconciliation_review(o,t,'A',TURNS,a['packet_hash'],['prep'],ZERO,[],LIVE);assert q['status']=='REVIEW_REQUIRED',q
        b=accept(q,'live_reconciliation_accept',SAVE);ck('linked_completion_enables_remaining_plan_revision',b['status']=='GOAL_PLAN_SAVED_ONLY',b)
        s=snap();body=s['state']['goals25']['A']['versions'][-1]['body'];ck('remaining_plan_excludes_completed_task_preserves_evidence',set(x['id'] for x in body['scenario']['tasks'])=={'course'} and body['reconciliation29']['retired'][0]['task']=='prep' and body['scenario']['paths'][0]['expected_value'] is None)
        ck('history_link_survives_new_plan_version',g.goal_action_status(o,t,'A')['summary']['complete_count']==1 and g.goal_progress(o,t,'A')['progress']['action32']['active_count']==0)
        # Authorized withdrawal does not undo settlement, but blocks restoring a completed task from contradictory evidence.
        rq=g.outcome_review(o,t,'A',1,'withdraw',rep['body']['id'],rep['digest'],None);assert rq['status']=='REVIEW_REQUIRED',rq
        oldport=s['state']['portfolio'];a=accept(rq,'outcome_accept',OBS_ACTION['withdraw'])
        ck('withdrawal_does_not_reverse_cash_or_work',a['status']=='GOAL_OUTCOME_REPORTED_ONLY' and snap()['state']['portfolio']==oldport)
        ck('withdrawal_requires_reconfirmation_before_different_action',g.reconciliation_draft(o,t,'A',TURNS)['status']=='UNKNOWN' and g.first_stage(o,t,'A',TURNS)['status']=='UNKNOWN')
    # No use release, retries, authorization and conflict with separately reported goal completion.
    with TemporaryDirectory() as d:
        v=get(d);g=v['g'];o=v['o'];t=v['t'];snap=v['snap'];accept=v['accept'];draft=v['draft'];review=v['review'];x=v['x']
        q=review(draft());r=accept(q,'goal_action_accept',RESERVE);bid=r['bundle'];old=snap()
        q=g.goal_action_cancel_review(o,t,'A',bid);assert q['status']=='REVIEW_REQUIRED';cancelq=q
        ck('release_explicit_and_no_actual',accept(q,'cancel_accept',CANCEL)['status']=='RESEARCH_RELEASED_ONLY' and g.resource_envelope(o,t)['packet']['new_work_bound']=={'cash_minor':70000,'minutes':300})
        ck('canceled_source_cannot_legacy_reactivate',g.preflight(o,t,[old['state']['portfolio']['bundles'][bid]['selection'][0]])['status']=='UNKNOWN')
        ck('same_task_can_be_reviewed_again_only_new_source_after_unused_release',review(draft())['status']=='REVIEW_REQUIRED')
        r=accept(review(draft()),'goal_action_accept',RESERVE);assert r['status']=='GOAL_ACTION_RESERVED_ONLY' and r['bundle']!=bid
        q=g.outcome_review(o,t,'A',1,'add','manualdone','GENESIS',dict(goal='learn',metric='完成练习',unit='题',observed_at=ts(1,9),value=None,completed_tasks=['prep'],effort_record_ids=[]));assert q['status']=='REVIEW_REQUIRED'
        assert accept(q,'outcome_accept',OBS_ACTION['add'])['status']=='GOAL_OUTCOME_REPORTED_ONLY'
        ck('separately_reported_completion_prevents_unused_release',g.goal_action_cancel_review(o,t,'A',r['bundle'])['status']=='UNKNOWN')
        ck('prior_release_review_consumed',accept(cancelq,'cancel_accept',CANCEL)['status']=='UNKNOWN')
    # Partial work with no remaining appointment: explicit inherited joint replan, then settle.
    with TemporaryDirectory() as d:
        v=get(d);g=v['g'];x=v['x'];o=v['o'];t=v['t'];snap=v['snap'];accept=v['accept']
        r=accept(v['review'](v['draft']()),'goal_action_accept',RESERVE);assert r['status']=='GOAL_ACTION_RESERVED_ONLY',r
        bid=r['bundle'];tid=canonical('A','prep')
        x['t'][0]=clock(ts(1,11))
        a=g.goal_action_settlement_draft(o,t,'A',bid,'prep')
        partial=dict(payments=[dict(receipt='pay:32r',minor=15000,at=ts(1,10),evidence='fiction')],work=[dict(segment='work32r',start=ts(1,10),end=ts(1,11),evidence='fiction')],
            status='PARTIAL',remaining=rem(20000,60,'UNSCHEDULED',None,None),evidence='fiction',
            accounts=dict(wallet=dict(opening=45000,basis='balance32:r:wallet'),spare=dict(opening=10000,basis='balance32:r:spare')))
        q=g.goal_action_settlement_review(o,t,'A',bid,'prep',a['packet_hash'],partial,SETTLE_SCOPE);assert q['status']=='REVIEW_REQUIRED',q
        r=accept(q,'advance_accept',ADVANCE)
        assert r['status']=='SEGMENTS_RECONCILED_REPORTED_ONLY',r
        z=g.goal_action_status(o,t,'A')['summary']['rows'][0]['tasks'][0]
        ck('unscheduled_partial_remains_unresolved_and_held',z['remaining']['schedule_status']=='UNSCHEDULED' and z['remaining']['minor']==20000 and g.resource_envelope(o,t)['status']=='RESOURCE_ENVELOPE_BLOCKED',z)
        before=snap()
        req=dict(id='goal32-partial-replan',scope=FLEX,movable=[[bid,tid]],links=[],source=None)
        q=g.replan_review(o,t,req);assert q['status']=='REVIEW_REQUIRED',q
        ck('inherited_replan_review_no_write',snap()==before)
        r=accept(q,'replan_accept',REPLAN)
        ck('explicit_inherited_reschedule_of_typed_task',r['status']=='RESEARCH_REPLANNED_ONLY',r)
        z=g.goal_action_status(o,t,'A')['summary']['rows'][0]['tasks'][0]
        ck('reschedule_retains_same_task_actual_and_source',z['actual_reported']['minor']==15000 and z['remaining']['minor']==20000 and g.resource_envelope(o,t)['packet']['new_work_bound']=={'cash_minor':35000,'minutes':180},z)
    # Competing whole-stage approvals from different instances and shared ledger, exact one winner.
    with TemporaryDirectory() as d:
        v=get(d);g=v['g'];x=v['x'];o=v['o'];t=v['t'];a=v['review'](v['draft']())
        g2=ActionHistory(x['h'],Journal(x['j'].path),owns_session=lambda w,b:False)
        z=g2.goal_action_draft(o,t,'B',TURNS);b=g2.goal_action_review(o,t,'B',TURNS,z['packet_hash'],{'prepB':dict(account='wallet',release=ts(1,10),deadline=ts(1,15))},SCOPE)
        assert a['status']==b['status']=='REVIEW_REQUIRED'
        barrier=Barrier(2)
        def run(h,r):
            barrier.wait();return h.goal_action_accept(o,t,r['challenge'],r['digest'],RESERVE)
        with ThreadPoolExecutor(2) as e:
            fa=e.submit(run,g,a);fb=e.submit(run,g2,b);out=[fa.result(),fb.result()]
        s=v['snap']()['state'];ck('concurrent_approval_one_winner_no_orphan_source',sorted(x['status'] for x in out)==['GOAL_ACTION_RESERVED_ONLY','UNKNOWN'] and len(s['portfolio']['bundles'])==1 and len(s['records'])==1)
    # Rollback after journal write injection: transaction must preserve both source and reservation atomicity.
    with TemporaryDirectory() as d:
        v=get(d);g=v['g'];o=v['o'];t=v['t'];q=v['review'](v['draft']());old=v['snap']();orig=g.j.write
        def fail(*a,**k):
            orig(*a,**k);raise sqlite3.OperationalError('synthetic_after_write')
        g.j.write=fail
        a=v['accept'](q,'goal_action_accept',RESERVE)
        ck('post_write_fault_rolls_back_entire_typed_admission',a['status']=='UNKNOWN' and v['snap']()==old)
        g.j.write=orig;ck('retry_same_current_review_after_rollback',v['accept'](q,'goal_action_accept',RESERVE)['status']=='GOAL_ACTION_RESERVED_ONLY')
    # Direct stage solver reference with public fixed arithmetic & grid bounds, 2 accounts x 4 allowed windows.
    with TemporaryDirectory() as d:
        v=get(d);g=v['g'];o=v['o'];t=v['t'];a=v['draft']()
        for account_id,opening in [('wallet',60000),('spare',10000)]:
            for release,deadline in [(10,11),(10,12),(11,13),(13,15),(14,15)]:
                # Independent direct interval arithmetic: only 10..15 reported free, 2-hour task costs 40000.
                feasible=opening>=40000 and max(0,min(15,deadline)-max(10,release))>=2
                q=v['review'](a,acct=account_id,start=ts(1,release),end=ts(1,deadline))
                observed=q['status']=='REVIEW_REQUIRED'
                oracle.append(dict(account=account_id,release=release,deadline=deadline,expected=feasible,observed=observed,pass_=observed==feasible))
        ck('finite_grid_reference_all_cases',all(x['pass_'] for x in oracle))
    # Distinct current tasks with a true dependency; original graph retained in exact schedule.
    with TemporaryDirectory() as d:
        v=get(d);g=v['g'];x=v['x'];o=v['o'];t=v['t']
        sc=base(False);sc['periods'][0]['capacity']={'cash_minor':70000,'minutes':300};sc['periods'][0]['mandatory']=ZERO
        sc['tasks'][0].update(cash_minor=10000,minutes=60);sc['tasks'][1].update(cash_minor=10000,minutes=60,earliest='m1',latest='m1')
        q=g.plan_review(o,t,'C',0,TURNS,sc,['guided']);assert q['status']=='REVIEW_REQUIRED',q;assert v['accept'](q,'plan_accept',SAVE_GOAL)['status']=='GOAL_PLAN_SAVED_ONLY'
        a=g.goal_action_draft(o,t,'C',TURNS);assert a['status']=='GOAL_ACTION_DRAFT_ONLY',a
        m={k:dict(account='wallet',release=ts(1,10),deadline=ts(1,15)) for k in ('prep','course')}
        q=g.goal_action_review(o,t,'C',TURNS,a['packet_hash'],m,SCOPE);assert q['status']=='REVIEW_REQUIRED',q
        pp={x['task']:x for x in q['review']['placements']}
        ck('source_dependency_exact_native_witness',clock(pp[canonical('C','prep')]['end'])<=clock(pp[canonical('C','course')]['start']))
        m['prep']['release']=ts(1,13);m['course']['deadline']=ts(1,12)
        ck('dependency_incompatible_windows_fail',g.goal_action_review(o,t,'C',TURNS,a['packet_hash'],m,SCOPE)['status']=='GOAL_ACTION_NOT_RESERVED')
        # Existing ordinary scenario can contain planned mandatory amount with unknown account/time.
        ordinary=base(False);q=g.plan_review(o,t,'D',0,TURNS,ordinary,['guided']);assert q['status']=='REVIEW_REQUIRED';assert v['accept'](q,'plan_accept',SAVE_GOAL)['status']=='GOAL_PLAN_SAVED_ONLY'
        ck('unlocated_mandatory_obligation_blocks_reservation',g.goal_action_draft(o,t,'D',TURNS)['status']=='UNKNOWN')
    # No active ledger: goal cannot magically reserve; home still readable.
    with TemporaryDirectory() as d:
        now=[clock(ts(1))];h=host(d,now);j=Journal(Path(d)/'j.sqlite');t=j.grant('fiction',True);g=ActionHistory(h,j,owns_session=lambda w,b:False)
        q=g.decision_home('fiction',t);ck('no_ledger_home_unknown_and_no_action',q['status']=='DECISION_HOME_ONLY' and q['packet']['resource']['status']=='RESOURCE_UNKNOWN' and not q['packet']['goals'])
    out=dict(checks=checks,journeys=journeys,oracle=oracle)
    (HERE/'results32.json').write_text(json.dumps(out,ensure_ascii=False,indent=2))
    for k,v in out.items():print(k,sum(x['pass_'] for x in v),'/',len(v))
    print('journeys',[(v['id'],v['actions'],v['displayed_questions'],v['record_writes']) for v in journeys])
    assert all(x['pass_'] for v in out.values() for x in v)
if __name__=='__main__':main()
