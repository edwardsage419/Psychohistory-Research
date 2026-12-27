from pathlib import Path
from tempfile import TemporaryDirectory
from copy import deepcopy
import json,shutil
from product26 import KnowledgeRiskHistory
from risk26 import *
from case26 import *
from product25 import SAVE_GOAL, DATED_ACTION
from probe20 import ts,budget,win,account,request
from probe13 import host
from gateway22 import Journal,MONTH_OPEN,ADVANCE,clock
import methods26
HERE=Path(__file__).parent
def st(a):return a['status']
def main():
    checks=[];dev=[]
    def ck(id,ok,detail=None):
        checks.append(dict(id=id,pass_=bool(ok),detail=detail))
        if not ok:print('FAIL',id,str(detail)[:1800])
    with TemporaryDirectory() as d:
        t=[clock(ts(1,9))];h=host(d,t);j=Journal(Path(d)/'journal.sqlite');o='fiction';tok=j.grant(o,True);ot=j.grant('other',True)
        g=KnowledgeRiskHistory(h,j,owns_session=lambda w,b:False)
        def snap():return j.view(o,tok)
        def act(q,method,action,who=o,token=tok,digest=None):
            if 'challenge' not in q:return q
            return getattr(g,method)(who,token,q['challenge'],digest or q['digest'],action)
        turns=['两个月想完成10道编程练习，比较课程和自学；第二个月的资金只能估计。']
        before=snap()
        for c in cases():
            a=g.risk_preview(o,tok,turns,c['scenario'],c['profile'],RISK_ACTION,c['model'])
            actual={'+'.join(x['paths']):x['status'] for x in a.get('rows',[])}
            ok=(st(a)=='RISK_COMPARISON_ONLY' and actual==c['expected'] and a['selected'] is None and a['probabilities'] is None and snap()==before)
            dev.append(dict(id=c['id'],expected=c['expected'],actual=a,pass_=ok))
        ck('public_risk_cases',all(x['pass_'] for x in dev))
        a=next(x['actual'] for x in dev if x['id']=='K11_known_hard_gap_even_if_other_unknown')
        ck('no_unnecessary_missing_question_when_hard_gap_proven',a['card']['question_count']==0)
        sc=base(False);sc['periods'][1]['capacity']['cash_minor']=None
        a=g.risk_preview(o,tok,turns,sc,empty_profile(sc),RISK_ACTION,POINT)
        ck('unreported_base_quantity_visible',a['unresolved'][0]['field']==CASH and a['card']['question_count']==1,a['card'])
        ck('cards_at_most_one_question',all(x['actual']['card']['question_count']<=1 for x in dev))
        a=next(x['actual'] for x in dev if x['id']=='K06_conflicting_sources')
        ck('conflict_has_concrete_question_no_prior_fallback',a['evidence'][0]['status']=='CONFLICTING_DECLARATIONS' and a['card']['question_count']==1 and all(x['status']=='UNKNOWN' for x in a['rows']),a['card'])
        a=next(x['actual'] for x in dev if x['id']=='K07_expired_source')
        ck('expired_source_receipt',a['evidence'][0]['sources'][0]['state']=='STALE',a['evidence'])
        a=next(x['actual'] for x in dev if x['id']=='K08_withdrawn_source')
        ck('withdrawn_source_receipt_and_unknown',a['evidence'][0]['sources'][0]['state']=='WITHDRAWN' and a['unresolved'][0]['status']=='NO_CURRENT_DECLARED_SOURCE',a['evidence'])
        a=next(x['actual'] for x in dev if x['id']=='K02_box_robust')
        ck('robust_worst_witness_is_retained',all(x['common_witness']==x['worst']['witness'] and x['common_witness'] for x in a['rows']),a['rows'])
        a=next(x['actual'] for x in dev if x['id']=='K10_range_not_authorized')
        ck('no_automatic_midpoint_or_box',a['methods']['cards'][0]['id']=='POINT_RESOURCE_FEASIBILITY' and a['unresolved'][0]['status']=='INTERVAL_REQUIRES_MODEL_OR_SCENARIO')
        s=base(False);p=bind(s,(CASH,[entry('cap',40000,80000)]))
        bad=deepcopy(p);bad['bindings'][0]['entries'][0]['unit']='minor:USD'
        ck('unit_mismatch_denied',st(g.risk_preview(o,tok,turns,s,bad,RISK_ACTION,BOX))=='UNKNOWN')
        bad=deepcopy(p);bad['bindings'][0]['entries'][0]['statement']+=' altered'
        ck('source_text_hash_mismatch_denied',st(g.risk_preview(o,tok,turns,s,bad,RISK_ACTION,BOX))=='UNKNOWN')
        bad=deepcopy(p);bad['bindings'][0]['entries'][0]['kind']='USER_REPORTED'
        ck('future_period_report_not_actual_resource',st(g.risk_preview(o,tok,turns,s,bad,RISK_ACTION,BOX))=='UNKNOWN')
        bad=deepcopy(p);bad['bindings'][0]['entries'][0]['kind']='PUBLIC_METHOD_GUIDANCE'
        ck('method_source_cannot_be_personal_numeric_input',st(g.risk_preview(o,tok,turns,s,bad,RISK_ACTION,BOX))=='UNKNOWN')
        ck('wrong_action_denied',st(g.risk_preview(o,tok,turns,s,p,'执行',BOX))=='UNKNOWN')
        ck('wrong_owner_denied',st(g.risk_preview('other',tok,turns,s,p,RISK_ACTION,BOX))=='UNKNOWN')
        bad=deepcopy(s);bad['periods'][1]['capacity']['minutes']+=1
        ck('profile_cannot_silently_rebind_modified_scenario',st(g.risk_preview(o,tok,turns,bad,p,RISK_ACTION,BOX))=='UNKNOWN')
        t[0]=clock(ts(2,9));ck('stale_current_scenario_requires_refresh',st(g.risk_preview(o,tok,turns,s,p,RISK_ACTION,BOX))=='UNKNOWN');t[0]=clock(ts(1,9))
        a=g.method_lookup(o,tok,['POINT_RESOURCE_FEASIBILITY','ONE_FACTOR_INTEGER_SWITCH','DISCRETE_SCENARIO_COMPARE'])
        ck('offline_method_registry_version_and_source_scope',st(a)=='LOCAL_METHOD_CARDS_ONLY' and len(a['cards'])==3 and 'NO_RUNTIME_WEB' in a['receipt']['qualification'] and len(a['sources'])==2 and all(x['license'] and x['version'] for x in a['sources']),a)
        rr=next(x['actual'] for x in dev if x['id']=='K03_box_conditional')['evidence'][0]
        ck('receipt_keeps_hash_without_raw_statement',all('statement' not in x and 'statement_hash' in x for x in rr['sources']))
        ck('unknown_method_rejected',st(g.method_lookup(o,tok,['invented']))=='UNKNOWN')
        with TemporaryDirectory() as dd:
            for n in ('source_registry.json','method_cards.json','knowledge_manifest.json'):shutil.copy(HERE/n,Path(dd)/n)
            mm=methods26.HERE
            try:
                methods26.HERE=Path(dd);q=Path(dd)/'method_cards.json';q.write_text(q.read_text()+' ')
                ck('method_integrity_mismatch_blocks_analysis',st(g.method_lookup(o,tok,['POINT_RESOURCE_FEASIBILITY']))=='UNKNOWN')
            finally:methods26.HERE=mm
        # Exact one-factor thresholds, conditional no probability.
        a=g.switch_preview(o,tok,s,p,CASH,['guided'],SWITCH_ACTION)
        ck('capacity_switch_60000',st(a)=='MIN_FEASIBLE_CAPACITY' and a['threshold']==60000 and a['fixed_other_inputs'],a)
        a=g.switch_preview(o,tok,s,p,CASH,['self'],SWITCH_ACTION)
        ck('no_switch_in_range',st(a)=='NO_SWITCH_IN_DECLARED_RANGE' and a['threshold'] is None,a)
        p2=bind(s,(COST,[entry('cost',50000,70000,'USER_ESTIMATE')]))
        a=g.switch_preview(o,tok,s,p2,COST,['guided'],SWITCH_ACTION)
        ck('required_cost_switch_60000',st(a)=='MAX_FEASIBLE_REQUIREMENT' and a['threshold']==60000,a)
        p3=bind(s,(CASH,[entry('cap',40000,80000)]),(COST,[entry('cost',50000,70000,'USER_ESTIMATE')]))
        ck('one_factor_multiple_unknown_denied',st(g.switch_preview(o,tok,s,p3,CASH,['guided'],SWITCH_ACTION))=='UNKNOWN')
        a=switching(s,p,CASH,['guided'],SWITCH_ACTION,limit=1)
        ck('switch_solver_cutoff_never_fakes_threshold',a['status']=='UNKNOWN' and a['threshold'] is None,a)
        # Explicit finite scenarios and one user-stated goal metric, no probabilities.
        est1=['paths','guided','expected_value'];est2=['paths','self','expected_value'];mu='metric:learn:题'
        defs=[definition('A',[(est1,12,mu),(est2,8,mu)]),definition('B',[(est1,6,mu),(est2,9,mu)])]
        a=g.scenario_preview(o,tok,s,empty_profile(s),defs,SCENARIO_ACTION,pref());r=a['regret']
        ck('minimax_regret_conditional_comparison',st(a)=='SCENARIO_COMPARISON_ONLY' and r['status']=='CONDITIONAL_MINIMAX_REGRET' and r['conditional_candidates']==[['guided']] and {x['paths'][0]:x['max_regret'] for x in r['rows']}=={'guided':3,'self':4} and a['probabilities'] is None and a['selected'] is None,a)
        defs2=[definition('A',[(est1,10,mu),(est2,6,mu)]),definition('B',[(est1,5,mu),(est2,9,mu)])]
        a=g.scenario_preview(o,tok,s,empty_profile(s),defs2,SCENARIO_ACTION,pref())
        ck('minimax_tie_preserved',a['regret']['conditional_candidates']==[['guided'],['self']],a['regret'])
        defs3=[definition('A',[(['periods','m1','capacity','cash_minor'],45000,'minor:CNY')]),definition('B',[(CASH,40000,'minor:CNY')])]
        a=g.scenario_preview(o,tok,s,empty_profile(s),defs3,SCENARIO_ACTION,pref())
        ck('no_common_feasible_path_no_rank',a['regret']['status']=='NO_COMMON_FEASIBLE_PATH',a['regret'])
        a=g.scenario_preview(o,tok,s,p,[definition('unknown',[])],SCENARIO_ACTION,pref())
        ck('unknown_feasibility_blocks_regret',a['regret']['status']=='UNKNOWN_FEASIBILITY_PREVENTS_REGRET',a['regret'])
        q=deepcopy(s);q['paths'][0]['expected_value']=None
        a=g.scenario_preview(o,tok,q,empty_profile(q),[definition('A',[])],SCENARIO_ACTION,pref())
        ck('missing_metric_blocks_regret',a['regret']['status']=='UNKNOWN_METRIC_PREVENTS_REGRET',a['regret'])
        q=base(True);ck('multi_goal_no_hidden_scalarization',st(g.scenario_preview(o,tok,q,empty_profile(q),[definition('A',[])],SCENARIO_ACTION,pref()))=='UNKNOWN')
        ck('override_outside_source_bound_denied',st(g.scenario_preview(o,tok,s,p,[definition('A',[(CASH,90000,'minor:CNY')])],SCENARIO_ACTION,pref()))=='UNKNOWN')
        ck('all_information_and_method_paths_read_only',snap()==before)
        # Actual native plan history and exact near-term stage. Risk remains local analysis, not actual plan change.
        t[0]=clock(ts(1));b=budget(cash=90000,time=240);ac=account(100000,0,'opening')
        w=win('jan-window',ts(1),ts(3,23),ac,[[ts(1,10),ts(1,15)]])
        a=act(g.month_review(o,tok,'open20',dict(budget=b,window=w)),'month_accept',MONTH_OPEN);assert st(a)=='MONTH_OPENED_RESEARCH_ONLY',a
        t[0]=clock(ts(1,9));a=act(g.advance_review(o,tok,request('morning',1,ts(1,9),account(100000,0,'morning'))),'advance_accept',ADVANCE);assert st(a)=='SEGMENTS_RECONCILED_REPORTED_ONLY',a
        q=g.plan_review(o,tok,'goal',0,turns,s,['guided']);a=act(q,'plan_accept',SAVE_GOAL)
        ck('actual_native_saved_goal',st(a)=='GOAL_PLAN_SAVED_ONLY',a);assert st(a)=='GOAL_PLAN_SAVED_ONLY',a
        pd=a['plan_digest'];before=snap();a=g.saved_goal_risk(o,tok,'goal',pd,p,RISK_ACTION,BOX)
        ck('saved_plan_risk_keeps_selection_frozen',a['saved_plan_assessment']['status']==COND and a['goal_plan_digest']==pd and snap()==before,a['saved_plan_assessment'])
        next_turn=['请核对当前准备课程能否安排。'];sd=g.first_stage(o,tok,'goal',next_turn);dc=g.date_context(o,tok)
        req=dict(packet_hash=sd['packet_hash'],generation=dc['generation'],basis_hash=dc['basis_hash'],tasks={'prep':dict(account='wallet',release=ts(1,10),deadline=ts(1,15))},dependencies=sd['dependencies'],options=[['prep']])
        a=g.risk_aware_stage(o,tok,'goal',next_turn,pd,p,RISK_ACTION,BOX,req,DATED_ACTION)
        ck('conditional_future_native_current_trial_separate',st(a)=='DATED_COMPARISON_ONLY' and a['rows'][0]['status']=='FEASIBLE' and a['whole_path_risk_status']==COND and not a['whole_path_guaranteed'] and snap()==before,a)
        hard=bind(s,(CASH,[entry('hard',20000,40000)]))
        a=g.risk_aware_stage(o,tok,'goal',next_turn,pd,hard,RISK_ACTION,BOX,req,DATED_ACTION)
        ck('whole_path_hard_gap_prevents_risk_aware_stage_claim',st(a)=='GOAL_PATH_BLOCKED_UNDER_DECLARED_CONDITIONS' and a['stage_evaluated'] is False and snap()==before,a)
        stale=bind(s,(CASH,[entry('cap',70000,70000,state='WITHDRAWN')]))
        a=g.risk_aware_stage(o,tok,'goal',next_turn,pd,stale,RISK_ACTION,BOX,req,DATED_ACTION)
        ck('unknown_future_current_local_trial_keeps_unknown',st(a)=='DATED_COMPARISON_ONLY' and a['rows'][0]['status']=='FEASIBLE' and a['whole_path_risk_status']=='UNKNOWN' and snap()==before,a)
        ck('saved_risk_wrong_plan_digest_denied',st(g.saved_goal_risk(o,tok,'goal','wrong',p,RISK_ACTION,BOX))=='UNKNOWN')
        ck('native_plan_and_ledger_unchanged',snap()==before and Journal(Path(d)/'journal.sqlite').view(o,tok)==before)
    out=dict(development_risks=dev,checks=checks)
    (HERE/'results26.json').write_text(json.dumps(out,ensure_ascii=False,indent=2,default=str))
    print('risks',sum(x['pass_'] for x in dev),len(dev));print('checks',sum(x['pass_'] for x in checks),len(checks))
    assert all(x['pass_'] for x in dev+checks)
if __name__=='__main__':main()
