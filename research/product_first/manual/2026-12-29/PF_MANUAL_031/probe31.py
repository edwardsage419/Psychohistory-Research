"""Public same-author synthetic regression and new end-to-end journeys.
The expected results are assertions in this script, never read from produced results.
"""
from pathlib import Path
from tempfile import TemporaryDirectory
from copy import deepcopy
from product31 import ProductWindowHistory
from session31 import ProductWindowSession
from intake31 import ACTION,NATIVE_ACTION,extract
from product23 import hashval,SAVE_RETRO
from product24 import LIFE_ACTIONS
from product25 import OBS_ACTION
from resource30 import ACTION as LIVE,SAVE
from probe30 import fixture,TURNS,PEND,ZERO
from probe20 import ts,budget,win,account,request
from probe19 import ext
from probe13 import host
from gateway22 import Journal,MONTH_OPEN,ADVANCE,clock
from product30 import LiveResourceHistory
import json
HERE=Path(__file__).parent

def main():
    checks=[];journeys=[]
    def ck(id,test,data=None):
        checks.append(dict(id=id,pass_=bool(test),detail=data))
        if not test:print('FAIL',id,str(data)[:1000])
    def trace(id,steps,ok,input_fields):
        journeys.append(dict(id=id,pass_=bool(ok),statuses=[x['status'] for x in steps],actions=len(steps),
            displayed_questions=sum(x.get('question_count',0) for x in steps),record_writes=sum(x.get('record_write',False) for x in steps),
            manually_entered_capacity_values=input_fields))
    with TemporaryDirectory() as d:
        x=fixture(d);o=x['o'];t=x['tok'];g=ProductWindowHistory(x['h'],x['j'],owns_session=lambda w,b:False);u=ProductWindowSession(g);snap=x['snap'];baseline=snap()
        def step(a,k,p=None):return u.step(o,t,a['session'],a['revision'],k,p or {})
        def draft(turns):return g.live_intake(o,t,turns)
        def params(a,extra,patches=[]):return dict(packet_hash=a['packet_hash'],extra=extra,patches=patches,action=ACTION,preferences=None)
        def confirm(turns,a,extra=ZERO,patches=[]):return g.live_intake_confirm(o,t,turns,**params(a,extra,patches))
        def accept(q,method,action):return getattr(g,method)(o,t,q['challenge'],q['digest'],action)
        turns=['今天想学习需要400元和2小时']
        a=draft(turns);assert a['status']=='LIVE_INTAKE_DRAFT_ONLY',a
        f=a['packet']['source']['form'];e=a['packet']['source']['evidence']
        ck('raw_source_spans_exact',all(turns[v['turn']][slice(*v['span'])]==v['literal'] for v in e) and len(e)==2,e)
        ck('capacity_from_report_not_fabricated_text',f['capacity']=={'cash_minor':70000,'minutes':300} and all(v['field'][0]!='capacity' for v in e))
        ck('source_currency_unstated_candidate',f['currency'] is None and a['packet']['currency_candidate']=='CNY')
        ck('ledger_receipt_not_counted',a['packet']['resource']['pending_receipts_minor']==30000)
        q=confirm(turns,a);ck('new_standalone_resource_trial',q['comparison']['status']=='FEASIBLE_FOR_LISTED_TOTALS' and q['native_eligible'],q.get('comparison'))
        ck('source_confirmation_evidence_retained',q['confirmation_evidence']['source']==e and q['confirmation_evidence']['extra_mandatory']==ZERO)
        ck('scope_action_required',g.live_intake_confirm(o,t,turns,**dict(params(a,ZERO),action='猜测'))['status']=='UNKNOWN')
        k=f['items'][0]['id'];p=params(a,ZERO)
        ck('capacity_override_rejected',confirm(turns,a,ZERO,[dict(field=['capacity','cash_minor'],value=999999)])['status']=='UNKNOWN')
        ck('currency_override_rejected',confirm(turns,a,ZERO,[dict(field=['currency'],value='USD')])['status']=='UNKNOWN')
        ck('unknown_required_amount_remains_partial',confirm(turns,a,dict(cash_minor=None,minutes=0))['comparison']['status']=='PARTIAL')
        ck('extra_obligation_produces_gap_and_blocks_native', (lambda r:r['comparison']['status']=='INSUFFICIENT' and not r['native_eligible'])(confirm(turns,a,dict(cash_minor=40000,minutes=0))))
        ck('unknown_item_does_not_turn_zero',confirm(turns,a,ZERO,[dict(field=['items',k,'minutes'],value=None)])['comparison']['status']=='PARTIAL')
        qq=confirm(turns,a,ZERO,[dict(field=['items',k,'cash_minor'],value=20000)])
        ck('explicit_correction_retains_origin',qq['confirmed_form']['items'][0]['cash_minor']==20000 and qq['confirmation_evidence']['source']==e and len(qq['confirmation_evidence']['explicit_item_corrections'])==1)
        def native(q,p,account='wallet',deadline=ts(1,15),act=NATIVE_ACTION):
            return g.live_intake_native(o,t,turns,p,hashval(q),{k:dict(account=account,release=ts(1,10),deadline=deadline)},[],[[k]],act)
        ck('native_valid_account_and_grid',native(q,p)['rows'][0]['status']=='FEASIBLE')
        ck('native_account_shortfall',native(q,p,'spare')['rows'][0]['status']=='INFEASIBLE')
        ck('native_contiguous_window_shortfall',native(q,p,deadline=ts(1,11))['rows'][0]['status']=='INFEASIBLE')
        ck('native_outside_requested_day_rejected',native(q,p,deadline=ts(2,11))['status']=='UNKNOWN')
        ck('native_separate_permission_required',native(q,p,act='guess')['status']=='UNKNOWN')
        px=params(a,dict(cash_minor=100,minutes=0));qx=g.live_intake_confirm(o,t,turns,**px)
        ck('extra_unlocated_obligation_not_native_certified',qx['comparison']['status']=='FEASIBLE_FOR_LISTED_TOTALS' and native(qx,px)['status']=='UNKNOWN')
        ck('foreign_owner_cannot_read',g.live_intake('other',t,turns)['status']=='UNKNOWN' and g.decision_home('other',t)['status']=='UNKNOWN')
        ck('no_read_or_trial_write',snap()==baseline)
        # Direct cash-only/resource and no inferred time.
        cash=['本周想买课程400元和教材300元'];ca=draft(cash);assert ca['status']=='LIVE_INTAKE_DRAFT_ONLY',ca
        cb=confirm(cash,ca,dict(cash_minor=0,minutes=None));ck('cash_only_no_time_inference',cb['comparison']['status']=='FEASIBLE_FOR_LISTED_TOTALS' and cb['confirmed_form']['capacity']['minutes'] is None and not cb['native_eligible'])
        rev=['本周想买课程400元和教材300元','教材价格改成350元'];ra=draft(rev);rb=confirm(rev,ra,dict(cash_minor=0,minutes=None))
        ck('across_turn_correction_keeps_new_source',rb['comparison']['status']=='INSUFFICIENT' and any(e['turn']==1 and e['literal']=='350元' for e in ra['packet']['source']['evidence']))
        ck('old_source_packet_fails_after_revision',confirm(rev,ca,dict(cash_minor=0,minutes=None))['status']=='UNKNOWN')
        mt=['今天想课程400元，必须保留100元'];ma=draft(mt)
        ck('source_mandatory_cannot_silently_lower',confirm(mt,ma,dict(cash_minor=0,minutes=None))['status']=='UNKNOWN')
        ck('source_mandatory_explicit_accepted',confirm(mt,ma,dict(cash_minor=10000,minutes=None))['comparison']['dimensions']['cash_minor']['required']==50000)
        tt=['今天想课程400元和教材2小时'];ta=draft(tt);tb=confirm(tt,ta)
        ck('mixed_item_missing_values_remain_unknown',tb['comparison']['status']=='PARTIAL' and not tb['native_eligible'])
        # Fail closed for unsupported semantics; do not broaden grammar.
        rejected=['本周有700元，想课程400元','本周想课程400元，假设还有300元','今天想课程400元，朋友要教材200元','本周想课程400元，课程400元','本周想课程400美元','今天想课程400元，另外200元退款没到账','本周想课程400元，可能还要教材','下周想课程400元','想课程400元']
        for text in rejected:ck('unsupported:'+text,draft([text])['status']=='UNKNOWN')
        old=LiveResourceHistory(x['h'],x['j'],owns_session=lambda w,b:False).ask(o,t,turns)
        ck('prior_direct_cannot_answer_missing_capacity',old['status']=='NEEDS_CLARIFICATION',old['status'])
        # Same source arrives as one input, then one confirmation, then optional native choice.
        a=u.start(o,t,turns[0]);steps=[a];assert a['status']=='LIVE_INTAKE_DRAFT_ONLY'
        ck('compact_intake_card',a['question_count']==1 and len(a['display']['primary'])==1 and len(a['display']['secondary'])<=3)
        b=step(a,'live_intake_confirm',params(a['detail'],ZERO));steps.append(b);assert b['status']=='LIVE_INTAKE_COMPARISON_ONLY'
        c=step(b,'live_intake_native',dict(comparison_hash=hashval(b['detail']),mapping={k:dict(account='wallet',release=ts(1,10),deadline=ts(1,15))},dependencies=[],options=[[k]],action=NATIVE_ACTION));steps.append(c)
        trace('one_utterance_to_exact_trial',steps,c['status']=='DATED_COMPARISON_ONLY' and c['detail']['rows'][0]['status']=='FEASIBLE',0)
        ck('stale_session_revision_refused',step(a,'live_intake_confirm',params(a['detail'],ZERO))['status']=='UNKNOWN')
        # Home navigation joins saved goal and feedback on one generation; no re-entered capacities.
        home=u.start(o,t,'查看个人决策首页');assert home['status']=='DECISION_HOME_ONLY'
        h=home['detail']['packet'];ck('home_snapshot_goal_and_feedback',len(h['goals'])==2 and h['feedback']['active_count']==0 and h['generation']==baseline['generation'])
        ck('home_no_current_resource_claim_for_hypothetical_plan',all(r['resource_binding_current'] is None for r in h['goals']))
        ck('home_compact_controls',home['question_count']==0 and len(home['display']['secondary'])<=3)
        goal=step(home,'home_goal',dict(packet_hash=home['detail']['packet_hash'],record='A'))
        trace('home_to_existing_goal',[home,goal],goal['status']=='GOAL_PROGRESS_ONLY' and goal['route']=='goal',0)
        ck('home_goal_attached_for_existing_replan', 'live_replan_draft' in goal['actions'])
        # Preserve PF30 linked plan and source; then feedback evidence updates home.
        rr=g.live_reconciliation_draft(o,t,'A',TURNS)
        rq=g.live_reconciliation_review(o,t,'A',TURNS,rr['packet_hash'],[],ZERO,[],LIVE)
        assert rq['status']=='REVIEW_REQUIRED',rq
        result=accept(rq,'live_reconciliation_accept',SAVE);assert result['status']=='GOAL_PLAN_SAVED_ONLY'
        ck('old_home_cannot_select_after_goal_write',g.home_goal(o,t,home['detail']['packet_hash'],'A')['status']=='UNKNOWN')
        z=g.decision_home(o,t);ck('home_shows_current_resource_binding',z['packet']['goals'][0]['resource_binding_current'] is True)
        out=g.outcome_review(o,t,'A',2,'add','out31','GENESIS',dict(goal='learn',metric='完成练习',unit='题',observed_at=ts(1,9),value=None,completed_tasks=['prep'],effort_record_ids=[]))
        assert out['status']=='REVIEW_REQUIRED',out
        assert accept(out,'outcome_accept',OBS_ACTION['add'])['status']=='GOAL_OUTCOME_REPORTED_ONLY'
        z=g.decision_home(o,t);ck('home_feedback_invalidates_projection_without_fabricated_outcome',z['packet']['goals'][0]['observations']==1 and not z['packet']['goals'][0]['projection_current'] and z['packet']['goals'][0]['outcomes'][0]['last_observed_value'] is None)
        retro=['上周计划学习2小时，实际用了1小时，允许保存上周记录']
        out=g.retro_review(o,t,'retro31',retro);assert out['status']=='REVIEW_REQUIRED',out
        assert accept(out,'retro_accept',SAVE_RETRO)['status']=='SAVED_RETROSPECTIVE_ONLY'
        home=u.start(o,t,'查看个人决策首页');ck('home_remembers_feedback_count',home['detail']['packet']['feedback']['active_count']==1)
        fb=step(home,'home_feedback',dict(packet_hash=home['detail']['packet_hash']))
        trace('home_to_feedback',[home,fb],fb['status']=='RECORDS_ONLY' and fb['route']=='feedback' and 'retro31' in fb['detail']['records'],0)
        rec=fb['detail']['records']['retro31'];out=g.life_review(o,t,'retro31',rec['digest'],'withdraw',None);assert out['status']=='REVIEW_REQUIRED'
        assert accept(out,'life_accept',LIFE_ACTIONS['withdraw'])['status']=='RETRO_WITHDRAWN'
        z=g.decision_home(o,t);ck('withdrawn_feedback_removed_from_active_count',z['packet']['feedback']=={'active_count':0,'withdrawn_count':1})
        # Old calculated view is stale if any journal generation changes; refresh never auto-admits.
        ck('cached_native_after_record_generation_rejected',step(c,'view')['status']=='UNKNOWN')
        a=draft(turns);q=confirm(turns,a);p=params(a,ZERO);oldhome=g.decision_home(o,t)
        x['t'][0]=clock(ts(1,9,15))
        ck('elapsed_minute_blocks_stale_intake_and_exact',draft(turns)['status']=='UNKNOWN' and native(q,p)['status']=='UNKNOWN')
        z=g.decision_home(o,t);ck('home_keeps_history_with_stale_resource',z['packet']['resource']['status']=='RESOURCE_ENVELOPE_BLOCKED' and len(z['packet']['goals'])==2)
        ck('old_home_stale_on_clock_even_same_generation',g.home_goal(o,t,oldhome['packet_hash'],'A')['status']=='UNKNOWN')
        advance=request('received31',2,ts(1,9,15),account(90000,10000,'received31'),external=[ext('RECEIVE_PENDING',ref=PEND['id'],receipt='receipt:fiction',account='wallet',minor=30000,at=ts(1,9,15))])
        out=g.advance_review(o,t,advance);assert out['status']=='REVIEW_REQUIRED',out;assert accept(out,'advance_accept',ADVANCE)['status']=='SEGMENTS_RECONCILED_REPORTED_ONLY'
        na=draft(cash);nb=confirm(cash,na,dict(cash_minor=0,minutes=None))
        ck('new_actual_receipt_refreshes_bound_once',nb['confirmed_form']['capacity']['cash_minor']==100000 and na['packet']['resource']['pending_receipts_minor']==0)
        ck('stale_saved_resource_binding_shown_historical',g.decision_home(o,t)['packet']['goals'][0]['resource_binding_current'] is False)
    # Separate actual journal: day vs week/month, free grid split across dates.
    with TemporaryDirectory() as d:
        now=[clock(ts(1))];h=host(d,now);j=Journal(Path(d)/'j.sqlite');o='fiction';tok=j.grant(o,True)
        g=ProductWindowHistory(h,j,owns_session=lambda w,b:False)
        q=g.month_review(o,tok,'open20',dict(budget=budget(cash=100000,time=300),window=win('open',ts(1),ts(3,23),account(60000,10000,'opening'),[[ts(1,10),ts(1,11)],[ts(2,10),ts(2,12)]],occupied=[[ts(2,10),ts(2,10,30)]])))
        if q['status']!='REVIEW_REQUIRED':print('fixture problem',q)
        assert q['status']=='REVIEW_REQUIRED',q
        r=g.month_accept(o,tok,q['challenge'],q['digest'],MONTH_OPEN);assert r['status']=='MONTH_OPENED_RESEARCH_ONLY',r
        y=g.live_intake(o,tok,['今天想学习2小时']);w=g.live_intake(o,tok,['本周想学习2小时']);m=g.live_intake(o,tok,['本月想学习2小时'])
        ck('time_window_clipping_today_vs_week_month',y['packet']['window']['bound']['minutes']==60 and w['packet']['window']['bound']['minutes']==150 and m['packet']['window']['bound']['minutes']==150,[y['packet']['window'],w['packet']['window'],m['packet']['window']])
        a=g.live_intake_confirm(o,tok,['今天想学习2小时'],**params(y,dict(cash_minor=None,minutes=0)))
        b=g.live_intake_confirm(o,tok,['本周想学习2小时'],**params(w,dict(cash_minor=None,minutes=0)))
        ck('same_task_differs_by_confirmed_time_window',a['comparison']['status']=='INSUFFICIENT' and b['comparison']['status']=='FEASIBLE_FOR_LISTED_TOTALS')
    # No ledger is not zero, and home still works with no records.
    with TemporaryDirectory() as d:
        now=[clock(ts(1,9))];h=host(d,now);j=Journal(Path(d)/'j.sqlite');t=j.grant('fiction',True);g=ProductWindowHistory(h,j,owns_session=lambda w,b:False)
        x=g.decision_home('fiction',t)
        ck('no_ledger_home_unknown_no_fake_zero',x['status']=='DECISION_HOME_ONLY' and x['packet']['resource']['status']=='RESOURCE_UNKNOWN' and not x['packet']['goals'])
        ck('no_ledger_intake_unknown',g.live_intake('fiction',t,['今天想学习2小时'])['status']=='UNKNOWN')
    out=dict(checks=checks,journeys=journeys)
    (HERE/'results31.json').write_text(json.dumps(out,ensure_ascii=False,indent=2))
    for k,v in out.items():print(k,sum(x['pass_'] for x in v),'/',len(v))
    print('journeys',[(x['id'],x['actions'],x['displayed_questions'],x['record_writes']) for x in journeys])
    assert all(x['pass_'] for v in out.values() for x in v)
if __name__=='__main__':main()
