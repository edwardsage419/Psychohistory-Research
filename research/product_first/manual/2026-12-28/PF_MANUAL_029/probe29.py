"""Public synthetic local-host journeys and safety checks."""
from pathlib import Path
from tempfile import TemporaryDirectory
from copy import deepcopy
import json
from product29 import ReconciliationHistory
from session29 import ReconciliationSession
from reconcile29 import ACTION,SAVE,F
from seed29 import ACTION as SEED_ACTION,propose,select
from product25 import SAVE_GOAL,OBS_ACTION
from product24 import DATED_ACTION
from case25 import base
from probe20 import ts,budget,win,account,request
from probe13 import host
from gateway22 import Journal,MONTH_OPEN,ADVANCE,clock
HERE=Path(__file__).parent

def main():
    checks=[];journeys=[];seeds=[]
    def ck(id,ok,detail=None):
        checks.append(dict(id=id,pass_=bool(ok),detail=detail))
        if not ok:print('FAIL',id,str(detail)[:1200])
    def trace(id,a,ok):
        journeys.append(dict(id=id,pass_=bool(ok),actions=len(a),questions=sum(x.get('question_count',0) for x in a),
                             writes=sum(x.get('record_write',False) for x in a),statuses=[x['status'] for x in a]))
    # Candidate availability and literal span checks, no automatic interpretation or independent NLU claim.
    texts=[
        ('S01','我想在2027年2月28日前完成10道编程练习。',1,1),
        ('S02','2027-03-31前完成20份作品，至少5份可展示。',1,2),
        ('S03','我希望读完6本书',0,1),
        ('S04','今年想学编程',0,0),
        ('S05','2027/2/30前完成3项任务',0,1),
        ('S06','2027-03-01或2027-04-01，完成10题或20题',2,2),
        ('S07','三个月内完成10题',0,1),
        ('S08','3个月内完成10题',0,1),
        ('S09','2027年3月31日之前投入1000元，完成5篇文章',1,1),
        ('S10','2027-01-01结束，2.5本',1,0),
        ('S11','上周完成8题，2027-02-20目标12题',1,2),
        ('S12','计划2027年2月1日完成2份，后来2027年3月1日改到4份',2,2),
    ]
    for id,text,nd,nq in texts:
        z=propose([text],'2027-01-01',480);p=z['packet'];ok=len(p['dates'])==nd and len(p['counts'])==nq and all(text[x['span'][0]:x['span'][1]]==x['literal'] for x in p['dates']+p['counts'])
        seeds.append(dict(id=id,dates=len(p['dates']),counts=len(p['counts']),pass_=ok))
    ck('source_seed_candidates_exact_12',all(x['pass_'] for x in seeds))
    with TemporaryDirectory() as tmp:
        t=[clock(ts(1))];h=host(tmp,t);j=Journal(Path(tmp)/'journal.sqlite');o='fiction';tok=j.grant(o,True);other=j.grant('other',True)
        g=ReconciliationHistory(h,j,owns_session=lambda w,b:False);u=ReconciliationSession(g)
        def snap():return j.view(o,tok)
        def start(x):
            a=u.start(o,tok,x)
            return a if a['route']=='goal' else act(a,'choose_route',dict(route='goal'))
        def act(a,k,p=None,who=o,token=tok,rev=None):return u.step(who,token,a['session'],a['revision'] if rev is None else rev,k,p or {})
        def accept(q,method,action):return getattr(g,method)(o,tok,q['challenge'],q['digest'],action)
        def confirm(a):return act(a,'confirm',dict(action=a['detail']['review']['action'],review_hash=a['detail']['review_hash']))
        def close(a):return act(a,'cancel')
        a=accept(g.month_review(o,tok,'open20',dict(budget=budget(cash=90000,time=240),window=win('jan-window',ts(1),ts(3,23),account(100000,0,'opening'),[[ts(1,10),ts(1,15)]]))),'month_accept',MONTH_OPEN);assert a['status']=='MONTH_OPENED_RESEARCH_ONLY'
        t[0]=clock(ts(1,9));a=accept(g.advance_review(o,tok,request('morning',1,ts(1,9),account(100000,0,'morning'))),'advance_accept',ADVANCE);assert a['status']=='SEGMENTS_RECONCILED_REPORTED_ONLY'
        before=snap()
        # One literal goal statement, explicit candidate selection; task/period assumptions user supplied.
        text='我想在2027年2月28日前完成10道编程练习。';a=u.start(o,tok,text);steps=[a]
        ck('unresolved_route_offers_explicit_goal_seed',a['route']=='undetermined' and 'goal_seed' in a['actions'])
        a=act(a,'goal_seed',dict(offset=480));steps.append(a);z=a['detail'];assert a['status']=='GOAL_SEED_ONLY',a
        choice=dict(date_id='d1',count_id='q1',deadline_mode='INCLUSIVE_DAY',goal_label='编程练习',metric='完成练习')
        a=act(a,'goal_seed_select',dict(packet_hash=z['packet_hash'],choice=choice,action=SEED_ACTION));steps.append(a);seed=a['detail'];assert a['status']=='GOAL_SEED_CONFIRMED_DRAFT_ONLY',a
        ck('goal_seed_dates_and_target_reused',seed['packet']['goal']['target']==10 and seed['packet']['goal']['unit']=='道' and seed['packet']['periods'][-1]['end']=='2027-03-01')
        ck('unknown_budget_not_inferred',all(p[k][d] is None for p in seed['packet']['periods'] for k in ('capacity','mandatory') for d in ('cash_minor','minutes')))
        ps=[dict(id='p1',capacity=dict(cash_minor=100000,minutes=240),mandatory=dict(cash_minor=20000,minutes=60)),
            dict(id='p2',capacity=dict(cash_minor=70000,minutes=300),mandatory=dict(cash_minor=10000,minutes=60))]
        tasks=[dict(id='prep',label='准备课程',cash_minor=20000,minutes=60,earliest='p1',latest='p1',predecessors=[]),
               dict(id='course',label='学习课程',cash_minor=50000,minutes=180,earliest='p2',latest='p2',predecessors=['prep']),
               dict(id='read',label='阅读资料',cash_minor=30000,minutes=120,earliest='p1',latest='p1',predecessors=[]),
               dict(id='work',label='练习项目',cash_minor=20000,minutes=120,earliest='p2',latest='p2',predecessors=['read'])]
        paths=[dict(id='guided',tasks=['prep','course'],expected_value=10),dict(id='self',tasks=['read','work'],expected_value=8)]
        forged=deepcopy(seed['packet']);forged['goal']['target']=999
        ck('forged_seed_candidate_rejected',g.goal_seed_compare(o,tok,[text],forged,'CNY',ps,tasks,paths,SEED_ACTION)['status']=='UNKNOWN')
        a=act(a,'goal_seed_compare',dict(packet_hash=seed['packet_hash'],currency='CNY',period_amounts=ps,tasks=tasks,paths=paths,action=SEED_ACTION));steps.append(a)
        ck('seed_to_actual_goal_comparison',a['status']=='GOAL_COMPARISON_ONLY' and len(a['detail']['rows'])==2 and a['detail']['selected'] is None and snap()==before)
        a=act(a,'goal_review',dict(record='A',prior=0,chosen=['guided']));steps.append(a);a=confirm(a);steps.append(a);assert a['status']=='GOAL_PLAN_SAVED_ONLY',a
        trace('literal_seed_to_saved_goal',steps,a['status']=='GOAL_PLAN_SAVED_ONLY');pr=snap();a=act(a,'goal_progress',dict(record='A'))
        # Actual report with completed task: keep actual outcome distinct.
        a=act(a,'outcome_prefill',dict(goal='goal1'));a=act(a,'outcome_prefill_review',dict(packet_hash=a['detail']['packet_hash'],obs_id='ob1',observed_at=ts(1,9),value=2,completed_tasks=['prep'],effort_record_ids=[]))
        a=confirm(a);assert a['status']=='GOAL_OUTCOME_REPORTED_ONLY',a;report_digest=a['detail']['report_digest'];a=act(a,'goal_progress',dict(record='A'))
        ck('completed_task_blocks_stale_projection',a['detail']['progress']['reconciliation29']['requires_reconciliation'] and not a['detail']['progress']['current_projection_live'])
        ck('stale_native_stage_blocked',g.first_stage(o,tok,'A',[text])['status']=='UNKNOWN')
        d=a;steps=[d];d=act(d,'reconcile_draft');steps.append(d);draft0=d['detail'];assert d['status']=='RECONCILIATION_DRAFT_ONLY',d
        packet=draft0['packet'];ck('completed_evidence_and_dependency_removal',packet['evidence']['candidates'][0]['task']=='prep' and packet['evidence']['candidates'][0]['proofs'][0]['digest']==report_digest and packet['proposal']['tasks']==[dict(tasks[1],predecessors=[])])
        ck('report_not_cash_or_time_reconciliation',packet['proposal']['periods'][0]['capacity']=={'cash_minor':None,'minutes':None} and packet['proposal']['periods'][0]['mandatory']=={'cash_minor':None,'minutes':None})
        wrong=act(d,'reconcile_compare',dict(packet_hash=draft0['packet_hash'],retire=[],patches=[],action=ACTION));ck('cannot_silently_ignore_reported_completion',wrong['status']=='UNKNOWN')
        d=act(wrong,'reconcile_compare',dict(packet_hash=draft0['packet_hash'],retire=['prep'],patches=[],action=ACTION))
        ck('unknown_new_remaining_budget_no_feasibility',d['detail']['projection']['status']=='UNKNOWN')
        d=act(d,'goal_stage');ck('unfinished_replan_disallows_old_stage_without_explicit_saved_plan_selection',d['status']=='UNKNOWN' and d['detail']['reason']=='unfinished_reconciliation_select_saved_plan_or_confirm_revision')
        # New period-specific declarations: forecast remaining resources, independent actual ledger unchanged.
        patches=[dict(field=['periods','p1','capacity','cash_minor'],value=60000),dict(field=['periods','p1','capacity','minutes'],value=180),
                 dict(field=['periods','p1','mandatory','cash_minor'],value=10000),dict(field=['periods','p1','mandatory','minutes'],value=30)]
        # Move remaining course into current declared window as an explicit user change.
        patches.extend([dict(field=['tasks','course','earliest'],value='p1'),dict(field=['tasks','course','latest'],value='p1'),
                        dict(field=['tasks','course','minutes'],value=120),dict(field=['tasks','course','cash_minor'],value=40000)])
        d=act(d,'reconcile_compare',dict(packet_hash=draft0['packet_hash'],retire=['prep'],patches=patches,action=ACTION));steps.append(d)
        assert d['detail']['projection']['status']==F,d
        ck('residual_forecast_reset_not_actual_result',d['detail']['scenario']['paths'][0]['expected_value'] is None and d['detail']['scenario']['goals'][0]['target']==10)
        # Standard plan review cannot discard lineage while pending reported completion.
        sc=d['detail']['scenario'];ck('ordinary_revision_cannot_bypass_report_lineage',g.plan_review(o,tok,'A',1,[text],sc,['guided'])['status']=='UNKNOWN')
        d=act(d,'reconcile_review');steps.append(d);ck('read_only_reconciliation_review',d['status']=='REVIEW_REQUIRED' and snap()['state']['portfolio']==pr['state']['portfolio'])
        ck('wrong_scope_cannot_save',act(d,'confirm',dict(action=SAVE_GOAL,review_hash=d['detail']['review_hash']))['status']=='UNKNOWN')
        d=confirm(d);steps.append(d);assert d['status']=='GOAL_PLAN_SAVED_ONLY',d
        pd=d['detail']['plan_digest'];st=snap()['state']['goals25']['A'];ck('historical_plan_and_report_frozen',len(st['versions'])==2 and st['versions'][0]==pr['state']['goals25']['A']['versions'][0] and st['reports'][0]['digest']==report_digest)
        ck('persisted_completion_proof_and_no_actual_delta',st['versions'][-1]['body']['reconciliation29']['retired'][0]['proofs'][0]['digest']==report_digest and st['versions'][-1]['body']['reconciliation29']['actual_ledger_delta'] is None)
        d=act(d,'goal_stage');steps.append(d);assert d['status']=='CURRENT_STAGE_DRAFT_ONLY',d
        d=act(d,'goal_stage_trial',dict(action=DATED_ACTION,mapping={'course':dict(account='wallet',release=ts(1,10),deadline=ts(1,15))},options=[['course']]));steps.append(d)
        ck('remaining_task_native_stage_actual_host',d['status']=='DATED_COMPARISON_ONLY' and d['detail']['rows'][0]['status']=='FEASIBLE',d)
        trace('completed_task_reconcile_revision_to_native',steps,d['status']=='DATED_COMPARISON_ONLY')
        # Other saved plan with aligned periods; replan can now be considered by joint solver.
        other_sc=deepcopy(sc);other_sc['goals'][0]['label']='另一个目标';other_sc['tasks'][0]['id']='other';other_sc['tasks'][0]['label']='其他练习';other_sc['tasks'][0]['cash_minor']=10000;other_sc['tasks'][0]['minutes']=30;other_sc['paths'][0]['tasks']=['other'];other_sc['paths'][0]['expected_value']=None
        a=accept(g.plan_review(o,tok,'B',0,[text],other_sc,['guided']),'plan_accept',SAVE_GOAL);assert a['status']=='GOAL_PLAN_SAVED_ONLY',a
        from joint28 import ACTION as JOINT_ACTION
        q=g.coordination_draft(o,tok,[text],['A','B']);assert q['status']=='JOINT_DRAFT_ONLY',q
        joint=g.coordination_compare(o,tok,[text],['A','B'],q['packet_hash'],[],[],JOINT_ACTION)
        ck('reconciled_plan_rejoins_joint_resource_solver',joint['status']=='JOINT_COMPARISON_ONLY' and joint['rows'][-1]['status']=='FEASIBLE_UNDER_DECLARED_COMMON_AND_PLAN_CAPS',joint.get('rows'))
        # Correction/withdrawal of evidence makes old residual stale; then restore original dependencies.
        b=start('更正原先完成报告');b=act(b,'goal_progress',dict(record='A'))
        b=act(b,'outcome_review',dict(revision=1,kind='withdraw',obs_id='ob1',prior=report_digest,report=None));b=confirm(b);assert b['status']=='GOAL_OUTCOME_REPORTED_ONLY',b
        ck('withdrawal_invalidates_saved_residual',g.goal_progress(o,tok,'A')['progress']['reconciliation29']['invalid_retired']==['prep'] and g.first_stage(o,tok,'A',[text])['status']=='UNKNOWN')
        q2=g.coordination_draft(o,tok,[text],['A','B']);joint=g.coordination_compare(o,tok,[text],['A','B'],q2['packet_hash'],[],[],JOINT_ACTION)
        ck('invalid_lineage_blocks_affected_joint_group',joint['rows'][0]['status']=='UNKNOWN' and joint['rows'][-1]['status']=='UNKNOWN')
        b=act(b,'goal_progress',dict(record='A'));steps=[b];b=act(b,'reconcile_draft');steps.append(b);z=b['detail'];p=z['packet']
        ck('restored_task_original_dependency_graph',set(x['id'] for x in p['proposal']['tasks'])=={'prep','course'} and next(x for x in p['proposal']['tasks'] if x['id']=='course')['predecessors']==['prep'])
        np=[dict(field=['periods','p1','capacity','cash_minor'],value=100000),dict(field=['periods','p1','capacity','minutes'],value=240),dict(field=['periods','p1','mandatory','cash_minor'],value=0),dict(field=['periods','p1','mandatory','minutes'],value=0)]
        b=act(b,'reconcile_compare',dict(packet_hash=z['packet_hash'],retire=[],patches=np,action=ACTION));steps.append(b);assert b['detail']['projection']['status']==F,b
        b=act(b,'reconcile_review');steps.append(b);b=confirm(b);steps.append(b);assert b['status']=='GOAL_PLAN_SAVED_ONLY',b
        ck('restoration_revision_does_not_change_actual_ledger',snap()['state']['portfolio']==before['state']['portfolio'] and g.goal_progress(o,tok,'A')['progress']['reconciliation29']['requires_reconciliation'] is False)
        ck('restored_plan_native_draft_available',g.first_stage(o,tok,'A',[text])['status']=='CURRENT_STAGE_DRAFT_ONLY')
        trace('withdraw_report_restore_remaining_plan',steps,b['status']=='GOAL_PLAN_SAVED_ONLY')
        ck('other_owner_read_denied',g.reconciliation_draft('other',tok,'A',[text])['status']=='UNKNOWN' and g.reconciliation_draft('other',other,'A',[text])['status']=='UNKNOWN')
        close(d);close(b)
        # Controlled actual time advancement for multi-goal report conflict/correction.
        t[0]=clock(ts(1,10));multi=base(True)
        q=g.plan_review(o,tok,'multi',0,[text],multi,['self','portfolio']);a=accept(q,'plan_accept',SAVE_GOAL);assert a['status']=='GOAL_PLAN_SAVED_ONLY',a
        t[0]=clock(ts(1,10,1))
        def report(rec,rev,id,kind,prior,goal,metric,unit,at,value,completed):
            raw=None if kind=='withdraw' else dict(goal=goal,metric=metric,unit=unit,observed_at=at,value=value,completed_tasks=completed,effort_record_ids=[])
            q=g.outcome_review(o,tok,rec,rev,kind,id,prior,raw);return accept(q,'outcome_accept',OBS_ACTION[kind])
        ar=report('multi',1,'ml','add','GENESIS','learn','完成练习','题',ts(1,10,1),1,['read']);assert ar['status']=='GOAL_OUTCOME_REPORTED_ONLY'
        t[0]=clock(ts(1,10,2));br=report('multi',1,'mc','add','GENESIS','career','完成作品','份',ts(1,10,2),0,[]);assert br['status']=='GOAL_OUTCOME_REPORTED_ONLY'
        z=g.reconciliation_draft(o,tok,'multi',[text]);ck('disagreeing_goal_task_reports_not_merged',z['packet']['evidence']['conflicts'][0]['task']=='read' and g.reconciliation_compare(o,tok,'multi',[text],z['packet_hash'],[],[],ACTION)['status']=='UNKNOWN')
        br=report('multi',1,'mc','correct',br['report_digest'],'career','完成作品','份',ts(1,10,2),0,['read']);assert br['status']=='GOAL_OUTCOME_REPORTED_ONLY'
        z=g.reconciliation_draft(o,tok,'multi',[text]);ck('corrected_agreement_shared_task_proven_once',len(z['packet']['evidence']['candidates'])==1 and len(z['packet']['evidence']['candidates'][0]['proofs'])==2)
        pp=[dict(field=['periods','m1','capacity','cash_minor'],value=90000),dict(field=['periods','m1','capacity','minutes'],value=180),dict(field=['periods','m1','mandatory','cash_minor'],value=0),dict(field=['periods','m1','mandatory','minutes'],value=0)]
        # Correcting while a review is pending invalidates the old generation even when completion stays reported.
        q=g.reconciliation_review(o,tok,'multi',[text],z['packet_hash'],['read'],pp,ACTION);assert q['status']=='REVIEW_REQUIRED',q
        t[0]=clock(ts(1,10,3));br=report('multi',1,'mc','correct',br['report_digest'],'career','完成作品','份',ts(1,10,2),1,['read'])
        ck('pending_review_rejected_after_report_correction',accept(q,'reconciliation_accept',SAVE)['status']=='UNKNOWN')
        z=g.reconciliation_draft(o,tok,'multi',[text]);q=g.reconciliation_review(o,tok,'multi',[text],z['packet_hash'],['read'],pp,ACTION);a=accept(q,'reconciliation_accept',SAVE);assert a['status']=='GOAL_PLAN_SAVED_ONLY',a
        t[0]=clock(ts(1,10,4));br=report('multi',1,'mc','correct',br['report_digest'],'career','完成作品','份',ts(1,10,2),2,['read'])
        z=g.reconciliation_draft(o,tok,'multi',[text]);ck('corrected_digest_requires_reconfirmation_even_same_task_status',z['packet']['evidence']['invalid_retired']==['read'] and z['packet']['evidence']['candidates'][0]['task']=='read')
        a=g.reconciliation_compare(o,tok,'multi',[text],z['packet_hash'],['read'],pp,ACTION)
        ck('reconfirmed_evidence_not_restored',a['lineage']['restored']==[] and a['lineage']['reconfirmed']==['read'])
        br=report('multi',1,'mc','correct',br['report_digest'],'career','完成作品','份',ts(1,10,2),2,['read','interview'])
        z=g.reconciliation_draft(o,tok,'multi',[text])
        ck('late_prior_version_correction_detects_newly_completed_residual_task','interview' in z['packet']['evidence']['newly_reported'] and 'interview' not in {x['id'] for x in z['packet']['proposal']['tasks']})
        # Calendar rolls forward. Current formerly future cap must be freshly reported;
        # overdue tasks require explicitly updated windows. No current native basis presumed.
        t[0]=clock(ts(1,9,0,2))
        z=g.reconciliation_draft(o,tok,'A',[text]);p=z['packet']
        ck('rollover_discards_past_budget_and_requires_fresh_current',len(p['proposal']['periods'])==1 and p['proposal']['periods'][0]['id']=='p2' and p['proposal']['periods'][0]['capacity']=={'cash_minor':None,'minutes':None} and set(p['expired_task_windows'])=={'prep','course'})
        cp=[dict(field=['periods','p2','capacity','cash_minor'],value=100000),dict(field=['periods','p2','capacity','minutes'],value=240),dict(field=['periods','p2','mandatory','cash_minor'],value=0),dict(field=['periods','p2','mandatory','minutes'],value=0)]
        ck('overdue_windows_not_auto_extended',g.reconciliation_compare(o,tok,'A',[text],z['packet_hash'],[],cp,ACTION)['status']=='UNKNOWN')
        cp += [dict(field=['tasks',k,'latest'],value='p2') for k in ('prep','course')]
        a=g.reconciliation_compare(o,tok,'A',[text],z['packet_hash'],[],cp,ACTION)
        ck('explicit_rollover_window_repair_preserves_goal_deadline',a['projection']['status']==F and a['scenario']['periods'][-1]['end']=='2027-03-01' and a['scenario']['goals'][0]['target']==10)
        q=g.reconciliation_review(o,tok,'A',[text],z['packet_hash'],[],cp,ACTION);a=accept(q,'reconciliation_accept',SAVE);assert a['status']=='GOAL_PLAN_SAVED_ONLY'
        ck('new_month_coarse_plan_does_not_imply_current_native_basis',g.first_stage(o,tok,'A',[text])['status']=='CURRENT_STAGE_DRAFT_ONLY' and g.date_context(o,tok)['status']=='UNKNOWN')
        t[0]=clock(ts(1,9,0,3));ck('elapsed_goal_cannot_silently_extend_deadline',g.reconciliation_draft(o,tok,'A',[text])['status']=='UNKNOWN')
        ck('all_reconciliation_and_goal_reports_preserve_ledger',snap()['state']['portfolio']==before['state']['portfolio'])
    out=dict(checks=checks,seeds=seeds,journeys=journeys);(HERE/'results29.json').write_text(json.dumps(out,ensure_ascii=False,indent=2,default=str))
    for k,v in out.items():print(k,sum(x['pass_'] for x in v),'/',len(v))
    print('journeys',[(x['id'],x['actions'],x['questions'],x['writes']) for x in journeys]);assert all(x['pass_'] for v in out.values() for x in v)
if __name__=='__main__':main()
