from pathlib import Path
from tempfile import TemporaryDirectory
from copy import deepcopy
import json
from product25 import *
from product24 import LIFE_ACTIONS,EXPORT_ACTION
from goal25 import LIMIT
from case25 import cases,base,F,I,U
from probe20 import ts,budget,win,account,request
from probe13 import host
from gateway22 import Journal,MONTH_OPEN,ADVANCE
from product23 import SAVE_RETRO
HERE=Path(__file__).parent
def st(a):return a['status']
def main():
    checks=[];dev=[]
    def ck(id,ok,detail=None):
        checks.append(dict(id=id,pass_=bool(ok),detail=detail))
        if not ok:print('FAIL',id,str(detail)[:1600])
    with TemporaryDirectory() as d:
        t=[clock(ts(1))];h=host(d,t);j=Journal(Path(d)/'journal.sqlite');o='fiction-owner';tok=j.grant(o,True);ot=j.grant('other',True)
        g=GoalHistory(h,j,owns_session=lambda w,b:False)
        def snap():return j.view(o,tok)
        def act(q,method,action,who=o,token=tok,digest=None):
            if 'challenge' not in q:return q
            return getattr(g,method)(who,token,q['challenge'],digest or q['digest'],action)
        t[0]=clock(ts(1,9));turns=['我希望两个月内完成10道编程练习，同时完成一个作品。先比较两条学习路径。']
        before=snap()
        for c in cases():
            a=g.plan_compare(o,tok,turns,c['scenario'],ACTION);rows={'+'.join(x['paths']):x['status'] for x in a.get('rows',[])}
            ok=st(a)=='GOAL_COMPARISON_ONLY' and rows==c['expected'] and a['selected'] is None and snap()==before
            dev.append(dict(id=c['id'],expected=c['expected'],actual=a,pass_=ok))
        ck('public_goal_cases',all(x['pass_'] for x in dev))
        ck('cards_at_most_one_question',all(x['actual']['card']['question_count']<=1 for x in dev))
        unknown=next(x for x in dev if x['id']=='G03_future_unknown')['actual']['card']
        ck('card_asks_targeted_future_capacity',unknown['question_count']==1 and '2027-02-01' in unknown['question'] and '资金' in unknown['question'],unknown)
        s=base()
        a=g.plan_compare(o,tok,turns,s,ACTION);row=next(x for x in a['rows'] if x['paths']==['portfolio','self'])
        ck('shared_task_counted_once',row['selected_tasks']==['interview','project','read'] and row['usage'][0]['dimensions']['minutes']['required']==180 and row['usage'][0]['dimensions']['cash_minor']['required']==50000,row)
        ck('outcome_estimate_separate_from_feasibility',next(x for x in row['forecast'] if x['goal']=='learn')['stated_gap']==2 and all(x['actual'] is None for x in row['forecast']),row['forecast'])
        ck('future_is_not_current_funding',row['current_tasks']==['read'] and row['future_assumptions']==['m2'] and not row['whole_calendar_proven'],row)
        ck('wrong_confirmation_denied',st(g.plan_compare(o,tok,turns,s,'直接保存'))=='UNKNOWN')
        ck('wrong_owner_denied',st(g.plan_compare('other',tok,turns,s,ACTION))=='UNKNOWN')
        bad=deepcopy(s);bad['periods'][1]['kind']='CURRENT_REPORTED'
        ck('future_promoted_to_current_denied',st(g.plan_compare(o,tok,turns,bad,ACTION))=='UNKNOWN')
        bad=deepcopy(s);bad['periods'][1]['start']='2027-02-02'
        ck('period_gap_denied',st(g.plan_compare(o,tok,turns,bad,ACTION))=='UNKNOWN')
        bad=deepcopy(s);bad['paths'][0]['tasks'].append('prep')
        ck('duplicate_task_path_denied',st(g.plan_compare(o,tok,turns,bad,ACTION))=='UNKNOWN')
        limited=solve(s,['self','portfolio'],limit=1)
        ck('search_limit_is_unknown_not_infeasible',limited['status']=='UNKNOWN' and limited['reason']=='bounded_search_exhausted',limited)
        a=g.goal_draft(o,tok,turns);ck('draft_has_one_goal_question',st(a)=='GOAL_DRAFT_ONLY' and a['question'] and snap()==before,a)
        # Actual native resource basis at current date; native calendar only extends a few days.
        t[0]=clock(ts(1));b=budget(cash=90000,time=240);ac=account(100000,0,'opening')
        w=win('jan-window',ts(1),ts(3,23),ac,[[ts(1,10),ts(1,15)]])
        a=act(g.month_review(o,tok,'open20',dict(budget=b,window=w)),'month_accept',MONTH_OPEN)
        ck('native_month_initialized',st(a)=='MONTH_OPENED_RESEARCH_ONLY',a);assert st(a)=='MONTH_OPENED_RESEARCH_ONLY'
        t[0]=clock(ts(1,9));a=act(g.advance_review(o,tok,request('morning',1,ts(1,9),account(100000,0,'morning'))),'advance_accept',ADVANCE)
        ck('native_recent_basis',st(a)=='SEGMENTS_RECONCILED_REPORTED_ONLY',a);assert st(a)=='SEGMENTS_RECONCILED_REPORTED_ONLY'
        # Explicitly save selected conditional goal plan. Preview write-free, no reserve.
        before=snap();q=g.plan_review(o,tok,'long-goal',0,turns,s,['self','portfolio'])
        ck('plan_review_only',st(q)=='REVIEW_REQUIRED' and snap()==before,q.get('review'))
        ck('infeasible_plan_cannot_save_as_feasible',st(g.plan_review(o,tok,'bad',0,turns,s,['guided','portfolio']))=='UNKNOWN')
        ck('plan_wrong_owner_action_denied',st(act(q,'plan_accept',SAVE_GOAL,'other',ot))=='UNKNOWN' and st(act(q,'plan_accept','执行'))=='UNKNOWN' and snap()==before)
        a=act(q,'plan_accept',SAVE_GOAL);ck('selected_conditional_plan_saved',st(a)=='GOAL_PLAN_SAVED_ONLY',a);assert st(a)=='GOAL_PLAN_SAVED_ONLY',a
        ck('plan_does_not_touch_resource_ledger',snap()['state']['portfolio']==before['state']['portfolio'])
        ck('plan_replay_denied',st(act(q,'plan_accept',SAVE_GOAL))=='UNKNOWN')
        frozen=snap()['state']['goals25']['long-goal']['versions'][0]
        a=g.goal_progress(o,tok,'long-goal');ck('no_outcomes_inferred_from_plan',all(x['last_observed_value'] is None and x['current_revision_completed_tasks'] is None for x in a['progress']['goals']),a)
        next_turn=['请试算今天先做自学资料的安排。']
        sd=g.first_stage(o,tok,'long-goal',next_turn);dc=g.date_context(o,tok)
        ck('first_stage_only_current_task',st(sd)=='CURRENT_STAGE_DRAFT_ONLY' and [x['id'] for x in sd['form']['items']]==['read'] and set(sd['future_tasks_excluded'])=={'project','interview'},sd)
        req=dict(packet_hash=sd['packet_hash'],generation=dc['generation'],basis_hash=dc['basis_hash'],tasks={'read':dict(account='wallet',release=ts(1,10),deadline=ts(1,15))},dependencies=sd['dependencies'],options=[['read']])
        before=snap();a=g.current_stage_trial(o,tok,'long-goal',next_turn,sd['plan_digest'],req,DATED_ACTION)
        ck('native_actual_current_stage_witness',st(a)=='DATED_COMPARISON_ONLY' and a['rows'][0]['status']=='FEASIBLE' and a['rows'][0]['native_result']['placements'][0]['minutes']==120 and snap()==before,a)
        bad=deepcopy(req);bad['tasks']['project']=dict(account='wallet',release=ts(1,10),deadline=ts(1,15))
        ck('future_tasks_cannot_be_inserted_into_current_stage',st(g.current_stage_trial(o,tok,'long-goal',next_turn,sd['plan_digest'],bad,DATED_ACTION))=='UNKNOWN')
        ck('stale_plan_hash_denied',st(g.current_stage_trial(o,tok,'long-goal',next_turn,'bad',req,DATED_ACTION))=='UNKNOWN')
        # Explicit historical effort, only linked context; goal outcomes remain separately reported.
        q=g.retro_review(o,tok,'effort',['上周计划阅读3小时，实际用了2小时','允许保存上周记录'])
        a=act(q,'retro_accept',SAVE_RETRO);assert st(a)=='SAVED_RETROSPECTIVE_ONLY',a
        t[0]=clock(ts(1,12))
        def report(value,tasks,at=None,goal='learn',metric='完成练习',unit='题',links=()):
            return dict(goal=goal,metric=metric,unit=unit,observed_at=at or t[0].isoformat(),value=value,completed_tasks=tasks,effort_record_ids=list(links))
        def obs(kind,id,prior,payload,revision=1):
            return g.outcome_review(o,tok,'long-goal',revision,kind,id,prior,payload)
        def progress():
            a=g.goal_progress(o,tok,'long-goal');assert st(a)=='GOAL_PROGRESS_ONLY',a;return {x['goal']:x for x in a['progress']['goals']}
        before=snap();rp=report(None,['read'],links=['effort']);q=obs('add','task-only','GENESIS',rp)
        ck('outcome_preview_no_write',st(q)=='REVIEW_REQUIRED' and snap()==before,q.get('review'))
        a=act(q,'outcome_accept',OBS_ACTION['add']);ck('task_only_report_saved',st(a)=='GOAL_OUTCOME_REPORTED_ONLY',a)
        ck('completed_task_and_effort_do_not_impute_learning_result',progress()['learn']['last_observed_value'] is None and progress()['learn']['current_revision_completed_tasks']==['read'] and progress()['career']['last_observed_value'] is None,progress())
        ck('completed_task_not_reproposed',st(g.first_stage(o,tok,'long-goal',next_turn))=='UNKNOWN')
        t[0]=clock(ts(1,13));r1=report(5,['read']);q=obs('add','metric1','GENESIS',r1);a=act(q,'outcome_accept',OBS_ACTION['add'])
        ck('explicit_metric_first_report',st(a)=='GOAL_OUTCOME_REPORTED_ONLY' and progress()['learn']['reported_remaining']==5,a)
        t[0]=clock(ts(1,14));r2=report(8,['read']);q=obs('add','metric2','GENESIS',r2);a=act(q,'outcome_accept',OBS_ACTION['add']);p2=a.get('report_digest')
        ck('cumulative_measurements_not_summed',st(a)=='GOAL_OUTCOME_REPORTED_ONLY' and progress()['learn']['last_observed_value']==8 and progress()['learn']['reported_remaining']==2,progress())
        wrong=report(12,None,metric='学习时间',unit='小时')
        ck('metric_mismatch_denied',st(obs('add','badmetric','GENESIS',wrong))=='UNKNOWN')
        wrong=report(12,None,at=ts(2,14))
        ck('future_observation_denied',st(obs('add','future','GENESIS',wrong))=='UNKNOWN')
        wrong=report(12,None,at=r2['observed_at'])
        ck('same_goal_time_duplicate_denied',st(obs('add','duplicate','GENESIS',wrong))=='UNKNOWN')
        rr=deepcopy(r2);rr['value']=10
        q=obs('correct','metric2',p2,rr)
        a=act(q,'outcome_accept',OBS_ACTION['correct']);p3=a.get('report_digest')
        ck('metric_correction_and_deadline_evidence',st(a)=='GOAL_OUTCOME_REPORTED_ONLY' and progress()['learn']['last_observed_value']==10 and progress()['learn']['threshold_reported_before_deadline'] is True and progress()['learn']['causal_improvement'] is None,progress())
        ck('stale_report_digest_denied',st(obs('correct','metric2',p2,rr))=='UNKNOWN')
        a=act(obs('withdraw','metric2',p3,None),'outcome_accept',OBS_ACTION['withdraw'])
        ck('withdraw_removes_measurement_and_threshold_evidence',st(a)=='GOAL_OUTCOME_REPORTED_ONLY' and progress()['learn']['last_observed_value']==5 and progress()['learn']['threshold_reported_before_deadline'] is None,progress())
        ck('plan_frozen_across_feedback',snap()['state']['goals25']['long-goal']['versions'][0]==frozen)
        # Existing historical source withdrawal changes link qualification, never the measured value.
        eff=g.retrospective_records(o,tok)['records']['effort']
        a=act(g.life_review(o,tok,'effort',eff['digest'],'withdraw'),'life_accept',LIFE_ACTIONS['withdraw'])
        ck('effort_link_withdrawal_not_current',st(a)=='RETRO_WITHDRAWN' and any(x['status']=='WITHDRAWN_CHANGED_OR_UNAVAILABLE' for x in progress()['learn']['effort_links']) and progress()['learn']['last_observed_value']==5,progress())
        # Replan explicitly removes completed task and its now-satisfied external prerequisite from new scope.
        revised=deepcopy(s)
        for p in revised['paths']:
            if p['id'] in ('self','portfolio'):p['tasks'].remove('read')
        for x in revised['tasks']:
            if x['id'] in ('interview','project'):x['predecessors']=[]
        q=g.plan_review(o,tok,'long-goal',1,turns,revised,['self','portfolio'])
        a=act(q,'plan_accept',SAVE_GOAL)
        ck('explicit_plan_revision_retains_original',st(a)=='GOAL_PLAN_SAVED_ONLY' and a['revision']==2 and snap()['state']['goals25']['long-goal']['versions'][0]==frozen,a)
        ck('historical_measurement_retained_new_task_status_unknown',progress()['learn']['last_observed_value']==5 and progress()['learn']['current_revision_completed_tasks'] is None,progress())
        bad=deepcopy(revised);bad['goals'][0]['target']=100
        ck('target_change_not_silent_revision',st(g.plan_review(o,tok,'long-goal',2,turns,bad,['self','portfolio']))=='UNKNOWN')
        t[0]=clock(ts(2,9,month=3));late=report(12,None)
        a=act(obs('add','late-metric','GENESIS',late,2),'outcome_accept',OBS_ACTION['add'])
        ck('late_outcome_does_not_prove_deadline_met',st(a)=='GOAL_OUTCOME_REPORTED_ONLY' and progress()['learn']['last_observed_value']==12 and progress()['learn']['threshold_reported_before_deadline'] is None,progress())
        ck('report_paths_preserve_native_ledger',before['state']['portfolio']==snap()['state']['portfolio'])
        ck('restart_integrity',Journal(Path(d)/'journal.sqlite').view(o,tok)==snap())
        # Goal record itself can be locally exported or logically deleted, separate from resource state.
        before=snap();a=g.goal_export(o,tok,'long-goal',EXPORT_GOAL)
        ck('goal_export_current_and_versions',st(a)=='GOAL_EXPORT_ONLY' and len(a['data']['versions'])==2 and 'metric2' not in a['data']['active_reports'] and hashval(a['data'])==a['digest'] and snap()==before,a)
        ck('goal_export_denied_without_action',st(g.goal_export(o,tok,'long-goal','同步'))=='UNKNOWN')
        pp=g.goal_progress(o,tok,'long-goal')['progress'];q=g.goal_delete_review(o,tok,'long-goal',pp['plan_digest'],pp['report_head'])
        ck('goal_delete_preview_no_write',st(q)=='REVIEW_REQUIRED' and snap()==before)
        ck('goal_delete_wrong_action_denied',st(act(q,'goal_delete_accept',SAVE_GOAL))=='UNKNOWN' and snap()==before)
        a=act(q,'goal_delete_accept',DELETE_GOAL);after=snap()['state']
        ck('goal_logical_delete_isolated',st(a)=='GOAL_LOGICALLY_DELETED' and 'long-goal' not in after['goals25'] and hashval('long-goal') in after['goal25_deleted'] and after['portfolio']==before['state']['portfolio'] and after['retro23']==before['state']['retro23'],a)
        ck('deleted_goal_not_readable_or_reused',st(g.goal_progress(o,tok,'long-goal'))=='UNKNOWN' and st(g.plan_review(o,tok,'long-goal',0,turns,s,['self','portfolio']))=='UNKNOWN')
    out=dict(development_goals=dev,checks=checks)
    (HERE/'results25.json').write_text(json.dumps(out,ensure_ascii=False,indent=2,default=str))
    print('goals',sum(x['pass_'] for x in dev),len(dev));print('checks',sum(x['pass_'] for x in checks),len(checks))
    assert all(x['pass_'] for x in dev+checks)
if __name__=='__main__':main()
