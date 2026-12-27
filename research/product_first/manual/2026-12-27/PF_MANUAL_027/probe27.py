from pathlib import Path
from tempfile import TemporaryDirectory
from copy import deepcopy
import json,statistics
from concurrent.futures import ThreadPoolExecutor
from workspace27 import UnifiedSession
from product26 import KnowledgeRiskHistory
from product25 import SAVE_GOAL, DATED_ACTION, OBS_ACTION, EXPORT_GOAL, DELETE_GOAL
from product24 import FORM_ACTION, EXPORT_ACTION, LIFE_ACTIONS
from goal25 import ACTION
from risk26 import RISK_ACTION, BOX
from case26 import bind,CASH,entry
from case25 import base
from case24 import cases as structured_cases, form, item
from cases23 import make
from probe20 import ts,budget,win,account,request
from probe13 import host
from gateway22 import Journal,MONTH_OPEN,ADVANCE,clock

HERE=Path(__file__).parent
def run():
    checks=[];direct=[];structured=[];journeys=[];cards=[]
    def ck(id,ok,detail=None):
        checks.append(dict(id=id,pass_=bool(ok),detail=detail))
        if not ok:print('FAIL',id,str(detail)[:1500])
    with TemporaryDirectory() as tmp:
        t=[clock(ts(1))];mono=[0];h=host(tmp,t);j=Journal(Path(tmp)/'journal.sqlite');o='fiction';tok=j.grant(o,True);other=j.grant('other',True)
        g=KnowledgeRiskHistory(h,j,owns_session=lambda w,b:False,mono=lambda:mono[0]);u=UnifiedSession(g,mono=lambda:mono[0],ttl=300)
        def snap():return j.view(o,tok)
        def act(a,k,p=None,who=o,token=tok,rev=None):
            return u.step(who,token,a['session'],a['revision'] if rev is None else rev,k,p or {})
        def confirm(a):
            return act(a,'confirm',dict(action=a['detail']['review']['action'],review_hash=a['detail']['review_hash']))
        def new(text):return u.start(o,tok,text)
        def end(a):return act(a,'cancel')
        def compact(a):return dict(status=a['status'],route=a.get('route'),questions=a.get('question_count',0),write=a.get('record_write',False))
        def trace(id,steps,expect):
            cards.append(dict(id=id,cards=[x['display'] for x in steps if 'display' in x]))
            journeys.append(dict(id=id,steps=[compact(x) for x in steps],operations=len(steps),questions=sum(x.get('question_count',0) for x in steps),writes=sum(x.get('record_write',False) for x in steps),pass_=bool(expect)))
        before=snap()
        for c in make():
            a=new(c['turns'][0]);steps=[a]
            for x in c['turns'][1:]:a=act(a,'text',dict(text=x));steps.append(a)
            match=all(a.get('detail',{}).get(k)==v for k,v in c['expected'].items())
            ok=match and all(z['question_count']<=1 and not z['record_write'] for z in steps) and snap()==before
            direct.append(dict(id=c['id'],domain=c['domain'],expected=c['expected'],actual=a['detail'],steps=[compact(z) for z in steps],pass_=ok));end(a)
        ck('prior_direct_contract_60',all(x['pass_'] for x in direct),[x['id'] for x in direct if not x['pass_']])
        for c in structured_cases():
            a=new(c['turns'][0]);steps=[a]
            if a['route']!='resource':a=act(a,'choose_route',dict(route='resource'));steps.append(a)
            a=act(a,'resource_confirm',dict(form=c['form'],action=FORM_ACTION,preferences=None));steps.append(a)
            gaps={k:v['known_shortfall_lower'] for k,v in a['detail'].get('dimensions',{}).items()}
            ok=a['status']==c['expected_status'] and gaps==c['expected_lower_gaps'] and a['detail']['pending_counted'] is False and snap()==before
            structured.append(dict(id=c['id'],actual=a['detail'],steps=[compact(z) for z in steps],pass_=ok));end(a)
        ck('explicit_scope_12',all(x['pass_'] for x in structured),[x['id'] for x in structured if not x['pass_']])
        ck('direct_and_structured_never_write',snap()==before)
        # Two-turn inexpensive resource correction.
        c=make()[1];a=new(c['turns'][0]);b=act(a,'text',dict(text=c['turns'][1]))
        trace('cash_correction',[a,b],a['status']=='INSUFFICIENT' and b['status']=='FEASIBLE_FOR_REPORTED_RESOURCE_ONLY' and snap()==before)
        end(b)
        # Create synthetic current native basis outside the router, explicit owner grant already given.
        def accept(q,method,action):return getattr(g,method)(o,tok,q['challenge'],q['digest'],action)
        a=accept(g.month_review(o,tok,'open20',dict(budget=budget(cash=90000,time=240),window=win('jan-window',ts(1),ts(3,23),account(100000,0,'opening'),[[ts(1,10),ts(1,15)]]))),'month_accept',MONTH_OPEN)
        assert a['status']=='MONTH_OPENED_RESEARCH_ONLY',a
        t[0]=clock(ts(1,9));a=accept(g.advance_review(o,tok,request('morning',1,ts(1,9),account(100000,0,'morning'))),'advance_accept',ADVANCE)
        assert a['status']=='SEGMENTS_RECONCILED_REPORTED_ONLY',a
        resource=snap()
        text='今天想在上午安排课程准备，需要200元和1小时。';a=new(text);steps=[a]
        if a['route']!='resource':a=act(a,'choose_route',dict(route='resource'));steps.append(a)
        f=form([text],30000,180,0,0,[item('prep-now','准备课程',20000,60)],period='今天')
        a=act(a,'resource_confirm',dict(form=f,action=FORM_ACTION,preferences=None));steps.append(a)
        a=act(a,'date_context');steps.append(a)
        mapping={'prep-now':dict(account='wallet',release=ts(1,10),deadline=ts(1,15))}
        b=act(a,'date_trial',dict(action=DATED_ACTION,mapping=mapping,dependencies=[],options=[['prep-now']]));steps.append(b)
        trace('resource_native_date',steps,b['status']=='DATED_COMPARISON_ONLY' and b['detail']['rows'][0]['status']=='FEASIBLE' and snap()==resource)
        ck('stale_session_rejected',act(b,'date_context',rev=a['revision'])['status']=='UNKNOWN')
        bad=deepcopy(f);bad['source_hash']='wrong';c=act(b,'resource_confirm',dict(form=bad,action=FORM_ACTION,preferences=None))
        d=act(c,'date_context');ck('rejected_new_resource_form_cannot_use_old',c['status']=='UNKNOWN' and d['status']=='UNKNOWN' and snap()==resource);end(d)
        # Long-term goal: compare, review, exact authorization, risk, current native schedule, observed result.
        text='两个月想完成10道编程练习，比较课程和自学；第二个月的资金只能估计。'
        a=new(text);steps=[a]
        if a['route']!='goal':a=act(a,'choose_route',dict(route='goal'));steps.append(a)
        s=base(False);a=act(a,'goal_compare',dict(scenario=s,action=ACTION));steps.append(a)
        ck('goal_compare_returns_two',a['status']=='GOAL_COMPARISON_ONLY' and len(a['detail']['rows'])==2 and a['detail']['selected'] is None and snap()==resource,a)
        a=act(a,'goal_review',dict(record='goal',prior=0,chosen=['guided']));steps.append(a)
        ck('review_no_private_challenge_public',a['status']=='REVIEW_REQUIRED' and 'challenge' not in a['detail'] and 'digest' not in a['detail'] and snap()==resource)
        ck('owner_isolation',act(a,'view',who='other',token=other)['status']=='UNKNOWN' and act(a,'view',who='other',token=tok)['status']=='UNKNOWN')
        ck('wrong_review_hash',act(a,'confirm',dict(action=SAVE_GOAL,review_hash='bad'))['status']=='UNKNOWN' and snap()==resource)
        ck('wrong_review_action',act(a,'confirm',dict(action='支付',review_hash=a['detail']['review_hash']))['status']=='UNKNOWN' and snap()==resource)
        b=confirm(a);steps.append(b);assert b['status']=='GOAL_PLAN_SAVED_ONLY',b
        ck('consumed_review_no_replay',confirm(a)['status']=='UNKNOWN')
        p=bind(s,(CASH,[entry('cap',40000,80000)]));rp=dict(profile=p,action=RISK_ACTION,model=BOX)
        a=act(b,'goal_risk',rp);steps.append(a)
        ck('future_conditional_preserved',a['detail']['saved_plan_assessment']['status']=='CONDITIONAL_WITHIN_OUTER_BOX',a)
        a=act(a,'goal_stage');steps.append(a)
        mapping={'prep':dict(account='wallet',release=ts(1,10),deadline=ts(1,15))}
        stagep=dict(action=DATED_ACTION,mapping=mapping,options=[['prep']])
        a=act(a,'goal_stage_trial',stagep);steps.append(a)
        ck('actual_native_stage_and_conditional_future',a['status']=='DATED_COMPARISON_ONLY' and a['detail']['rows'][0]['status']=='FEASIBLE' and a['detail']['whole_path_risk_status']=='CONDITIONAL_WITHIN_OUTER_BOX' and not a['detail']['whole_path_guaranteed'],a)
        bad=deepcopy(rp);bad['action']='execute';a=act(a,'goal_risk',bad)
        a=act(a,'goal_stage_trial',stagep);ck('failed_risk_cannot_silently_downgrade_to_unqualified_stage',a['status']=='UNKNOWN')
        a=act(a,'goal_risk',rp);a=act(a,'goal_stage');a=act(a,'goal_stage_trial',stagep)
        report=dict(goal='learn',metric='完成练习',unit='题',observed_at=ts(1,9),value=2,completed_tasks=['prep'],effort_record_ids=[])
        a=act(a,'outcome_review',dict(revision=1,kind='add',obs_id='ob1',prior='GENESIS',report=report));steps.append(a)
        a=confirm(a);steps.append(a)
        ck('outcome_saved_only',a['status']=='GOAL_OUTCOME_REPORTED_ONLY',a)
        a=act(a,'goal_progress',dict(record='goal'));steps.append(a)
        pr=a['detail']['progress'];trace('goal_full_journey',steps,pr['goals'][0]['last_observed_value']==2 and pr['goals'][0]['reported_remaining']==8 and pr['goals'][0]['causal_improvement'] is None)
        ck('goal_and_feedback_no_resource_mutation',snap()['state']['portfolio']==resource['state']['portfolio'])
        a=act(a,'goal_export',dict(action=EXPORT_GOAL));ck('goal_export_local_only',a['status']=='GOAL_EXPORT_ONLY')
        # Separate lifecycle test on fixture goal. Review bound to exact saved versions.
        a=act(a,'goal_delete_review',dict(plan_digest=pr['plan_digest'],report_head=pr['report_head']))
        a=confirm(a);ck('goal_logical_delete_explicit',a['status']=='GOAL_LOGICALLY_DELETED' and 'goal' not in snap()['state']['goals25']);end(a)
        # History: historical effort report, consent, saved record, correction, withdrawal.
        f=next(x for x in make() if x['id']=='F03');a=new(f['turns'][0]);steps=[a]
        before=snap();denied=act(a,'retro_review',dict(record='retro'))
        ck('no_implicit_history_save',denied['status']=='UNKNOWN' and snap()==before)
        a=act(denied,'text',dict(text=f['turns'][1]));steps.append(a)
        a=act(a,'retro_review',dict(record='retro'));steps.append(a)
        ck('history_review_only',a['status']=='REVIEW_REQUIRED' and snap()==before,a)
        a=confirm(a);steps.append(a)
        a=act(a,'retro_summary');steps.append(a)
        trace('retro_full_journey',steps,a['status']=='DESCRIPTIVE_REVIEW_ONLY' and a['detail']['groups'][0]['totals']['delta_minutes']==-120 and a['detail']['groups'][0]['causal_improvement'] is None)
        a=act(a,'retro_records');r=a['detail']['records']['retro'];a=act(a,'retro_life_review',dict(record='retro',prior=r['digest'],kind='correct',change=dict(observed_minutes=300,outcome=None)))
        a=confirm(a);ck('retro_correction_explicit',a['status']=='RETRO_CORRECTED_REPORTED_ONLY')
        a=act(a,'retro_records');r=a['detail']['records']['retro'];a=act(a,'retro_life_review',dict(record='retro',prior=r['digest'],kind='withdraw',change=None));a=confirm(a)
        ck('retirement_isolated',a['status']=='RETRO_WITHDRAWN' and snap()['state']['portfolio']==resource['state']['portfolio'])
        a=act(a,'retro_export',dict(action=EXPORT_ACTION));ck('withdrawn_record_excluded_local_export',a['status']=='EXPORT_ONLY' and a['detail']['data']['records']=={})
        end(a)
        # Expired/cancelled/superseded reviews must not retain raw gateway items.
        def retro_draft(rec):
            a=new(f['turns'][0]);a=act(a,'text',dict(text=f['turns'][1]));return act(a,'retro_review',dict(record=rec))
        before=snap();a=retro_draft('cancelled');assert a['status']=='REVIEW_REQUIRED'
        nonce=u.sessions[a['session']]['pending']['nonce'];b=end(a)
        ck('cancel_clears_review_and_session',b['status']=='SESSION_CANCELLED' and nonce not in g.items and a['session'] not in u.sessions and confirm(a)['status']=='UNKNOWN')
        a=retro_draft('expired');nonce=u.sessions[a['session']]['pending']['nonce'];mono[0]+=301
        ck('expiry_clears_review_and_session',confirm(a)['status']=='UNKNOWN' and nonce not in g.items and a['session'] not in u.sessions)
        a=retro_draft('superseded');nonce=u.sessions[a['session']]['pending']['nonce'];b=act(a,'retro_summary')
        ck('new_action_invalidates_review',nonce not in g.items and confirm(a)['status']=='UNKNOWN' and snap()==before);end(b)
        a=retro_draft('shortttl');mono[0]+=121
        b=confirm(a);ck('gateway_challenge_expiry_before_session',b['status']=='UNKNOWN' and snap()==before);end(b)
        # Two different sessions cannot commit independently against the same old journal generation.
        a=retro_draft('concurrent-a');b=retro_draft('concurrent-b');before=snap()
        with ThreadPoolExecutor(max_workers=2) as ex:outs=list(ex.map(confirm,[a,b]))
        ck('two_sessions_same_generation_one_commit',sorted(x['status'] for x in outs)==['SAVED_RETROSPECTIVE_ONLY','UNKNOWN'] and snap()['generation']==before['generation']+1 and snap()['state']['portfolio']==resource['state']['portfolio'])
        for x in outs:end(x)
        a=new('本月有100元，想买80元的书');returned=act(a,'view');returned['detail']['status']='MUTATED'
        ck('caller_cannot_mutate_memory',act(a,'view')['detail']['status']!='MUTATED')
        ck('ui_omits_unavailable_date_and_write_actions',all(x['action'] not in ('date_trial','confirm','goal_review') for x in a['display']['primary']+a['display']['secondary']))
        ck('no_resource_mutation_action_available',all(not any(x in ('reserve','release','settle','pay') for x in v) for v in __import__('workspace27').ACTIONS.values()))
        ck('single_visible_question_and_compact_primary_actions',all(len(x['primary'])<=3 and isinstance(x['question'],(str,type(None))) for c in cards for x in c['cards']))
        end(a);ck('no_remaining_session_or_gateway_challenges',not u.sessions and not g.items)
        ck('final_resource_ledger_unchanged',snap()['state']['portfolio']==resource['state']['portfolio'])
    results=dict(direct=direct,structured=structured,journeys=journeys,checks=checks)
    (HERE/'example_cards.json').write_text(json.dumps(cards,ensure_ascii=False,indent=2,default=str))
    (HERE/'results27.json').write_text(json.dumps(results,ensure_ascii=False,indent=2,default=str))
    for key,rows in results.items():print(key,sum(x['pass_'] for x in rows),'/',len(rows))
    print('journeys',[(x['id'],x['operations'],x['questions'],x['writes']) for x in journeys])
    assert all(x['pass_'] for rows in results.values() for x in rows)
if __name__=='__main__':run()
