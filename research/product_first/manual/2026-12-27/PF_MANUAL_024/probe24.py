from pathlib import Path
from tempfile import TemporaryDirectory
from copy import deepcopy
import json
from product24 import *
from workspace24 import FORM_SCOPE,PREF_SCOPE,FORM_ACTION,trial,preference
from case24 import cases,form,item,pref
from probe20 import ts,budget,win,account,request
from probe13 import host,start,B,Q
from gateway22 import Journal,MONTH_OPEN,ADVANCE,SAVE,RESERVE,NEW_SCOPE
from native_replay import binding
HERE=Path(__file__).parent
def st(a):return a['status']
def main():
    checks=[];journeys=[]
    def ck(id,p,detail=None):
        checks.append(dict(id=id,pass_=bool(p),detail=detail))
        if not p:print('FAIL',id,str(detail)[:1300])
    with TemporaryDirectory() as d:
        t=[clock(ts(1))];h=host(d,t);j=Journal(Path(d)/'journal.sqlite');o='fiction-owner';tok=j.grant(o,True);other=j.grant('other',True);owners={}
        g=WorkspaceHistory(h,j,owns_session=lambda w,b:owners.get((b['session_id'],b['session_instance']))==w)
        def snap():return j.view(o,tok)
        def act(q,method,action,who=o,token=tok,digest=None):
            if 'challenge' not in q:return q
            return getattr(g,method)(who,token,q['challenge'],digest or q['digest'],action)
        before=snap()
        for c in cases():
            da=g.workspace_draft(o,tok,c['turns']);a=g.workspace_trial(o,tok,c['turns'],c['form'],FORM_ACTION)
            vals={k:v['known_shortfall_lower'] for k,v in a.get('dimensions',{}).items()}
            spans=all(c['turns'][x['turn']][x['span'][0]:x['span'][1]]==x['literal'] for x in da.get('quantity_candidates',[]))
            ok=(a['status']==c['expected_status'] and vals==c['expected_lower_gaps'] and spans and a['pending_counted'] is False and a['selected'] is None and snap()==before)
            journeys.append(dict(id=c['id'],pass_=ok,language_status=da['language_status'],actual=a,scope='SIMULATED_EXPLICIT_CONFIRMATION'))
        ck('journeys_all_expected',all(x['pass_'] for x in journeys))
        c=cases()[0];ff=c['form'];tt=c['turns']
        ck('form_wrong_action_denied',st(g.workspace_trial(o,tok,tt,ff,'同意保存'))=='UNKNOWN')
        ck('form_source_mismatch_denied',st(g.workspace_trial(o,tok,['其他问题'],ff,FORM_ACTION))=='UNKNOWN')
        ck('form_wrong_owner_denied',st(g.workspace_trial('other',tok,tt,ff,FORM_ACTION))=='UNKNOWN')
        bad=deepcopy(ff);bad['items'][0]['cash_minor']=-1
        ck('form_negative_quantity_denied',st(g.workspace_trial(o,tok,tt,bad,FORM_ACTION))=='UNKNOWN')
        bad=deepcopy(ff);bad['items'][0]['minutes']=120
        ck('form_cannot_silently_discard_known_dimension',st(g.workspace_trial(o,tok,tt,bad,FORM_ACTION))=='UNKNOWN')
        ck('all_draft_paths_read_only',snap()==before)
        cc=next(x for x in cases() if x['id']=='R-unknown-cost');a=g.workspace_trial(o,tok,cc['turns'],cc['form'],FORM_ACTION)
        ck('one_targeted_missing_field',a['next_input']['field']==['items','tool','cash_minor'] and a['preference']['question'] is None,a['next_input'])
        cc=next(x for x in cases() if x['id']=='R-duplicate');a=g.workspace_trial(o,tok,cc['turns'],cc['form'],FORM_ACTION)
        ck('no_unnecessary_preference_question',a['question'] is None and a['status']=='FEASIBLE_FOR_LISTED_TOTALS')

        # Transfer the T-track's explicit omission-cost experiment, with all possible alternatives including WAIT.
        pt=['本周有10小时，必须保留3小时处理已有任务。我想学习编程4小时，练习英语5小时，能否同时完成？']
        pf=form(pt,None,600,None,180,[item('P','学编程',None,240),item('E','练英语',None,300)],('minutes',),currency=None)
        for p,e,expected in [(0,0,[['E']]),(3,0,[['P']]),(2,0,[['E'],['P']]),(0,3,[['E']])]:
            pr=pref(['P','E'],[[6,6],[8,8]],[[p,p],[e,e]])
            a=g.workspace_trial(o,tok,pt,pf,FORM_ACTION,pr);a=a['preference']
            ck(f'theory_omission_{p}_{e}',{tuple(x) for x in a['conditional_weak_best']}=={tuple(x) for x in expected} and a['global_best_proven'] and a['selected'] is None,a)
        pr=pref(['P','E'],[[6,6],[8,8]],[[0,4],[0,0]])
        a=g.workspace_trial(o,tok,pt,pf,FORM_ACTION,pr)['preference']
        ck('interval_preference_keeps_unknown',a['conditional_weak_best']==[] and a['global_best_proven'] is False,a)
        a=g.workspace_trial(o,tok,pt,pf,FORM_ACTION)['preference']
        ck('no_preference_inference',a['status']=='PREFERENCE_UNKNOWN' and a['selected'] is None and a['question'] is not None,a)
        # Native current dated snapshot. Preserve current calendar, reserves and mandatory outflow.
        b=budget(cash=90000,time=240);ac=account(100000,0,'open')
        due=dict(id='bill',account='wallet',minor=20000,at=ts(1,14),scope='UNHELD_MANDATORY_DEBIT')
        w=win('jan-window',ts(1),ts(3,23),ac,[[ts(1,10),ts(1,15)]],due=[due])
        a=act(g.month_review(o,tok,'open20',dict(budget=b,window=w)),'month_accept',MONTH_OPEN)
        ck('native_month_open',st(a)=='MONTH_OPENED_RESEARCH_ONLY',a);assert st(a)=='MONTH_OPENED_RESEARCH_ONLY',a
        t[0]=clock(ts(1,9));a=act(g.advance_review(o,tok,request('morning',1,ts(1,9),account(100000,0,'morning'))),'advance_accept',ADVANCE)
        ck('native_current_basis',st(a)=='SEGMENTS_RECONCILED_REPORTED_ONLY',a);assert st(a)=='SEGMENTS_RECONCILED_REPORTED_ONLY',a
        dc=g.date_context(o,tok);ck('date_context',st(dc)=='DATE_CONTEXT_ONLY',dc);assert st(dc)=='DATE_CONTEXT_ONLY',dc
        turns=['本月有900人民币和5小时，想阅读需要400人民币和3小时，想写作需要500人民币和2小时']
        f=form(turns,90000,300,0,0,[item('reading','阅读',40000,180),item('writing','写作',50000,120)],period='本月')
        q=dict(packet_hash=hashval(f),generation=dc['generation'],basis_hash=dc['basis_hash'],tasks={
          'reading':dict(account='wallet',release=ts(1,10),deadline=ts(1,15)),
          'writing':dict(account='wallet',release=ts(1,10),deadline=ts(1,15))},dependencies=[],
          options=[['reading'],['writing'],['reading','writing'],[]])
        before=snap();a=g.dated_trial(o,tok,turns,f,DATED_ACTION,q)
        ck('native_dated_bridge_readonly',st(a)=='DATED_COMPARISON_ONLY' and snap()==before,a)
        assert st(a)=='DATED_COMPARISON_ONLY',a
        ck('native_dated_individual_joint', [x['status'] for x in a['rows']]==['FEASIBLE','FEASIBLE','INFEASIBLE','NOT_EVALUATED'],a)
        ck('native_month_cap_blocks_joint',a['rows'][2]['native_result']['caps']['time_shortfall']==60,a['rows'][2])
        ck('native_pending_or_due_not_ignored',all(x['native_result']['cash']['pass_'] for x in a['rows'][:2]),a['rows'][:2])
        # Individually feasible but predecessor absent. Native dependency orientation checked by actual witness.
        turns2=['本月先阅读资料再写作，两个各1小时，各100元']
        f2=form(turns2,90000,240,0,0,[item('read','阅读',10000,60),item('write','写作',10000,60)],period='本月')
        q2=dict(q,packet_hash=hashval(f2),tasks={k:dict(account='wallet',release=ts(1,10),deadline=ts(1,15)) for k in ('read','write')},dependencies=[['read','write']],options=[['write'],['read'],['read','write']])
        a=g.dated_trial(o,tok,turns2,f2,DATED_ACTION,q2)
        ck('predecessor_not_optional',st(a)=='DATED_COMPARISON_ONLY' and a['rows'][0]['reason']=='required_predecessor_not_selected',a)
        if st(a)=='DATED_COMPARISON_ONLY' and a['rows'][2]['status']=='FEASIBLE':
            ps={x['task']:x for x in a['rows'][2]['native_result']['placements']}
            ck('actual_native_precedence_witness',clock(ps['read']['end'])<=clock(ps['write']['start']),ps)
        else:ck('actual_native_precedence_witness',False,a)
        # Cash prefix gate when balance exists but a known mandatory outflow consumes it.
        f3=form(turns,90000,240,0,0,[item('big','设备',85000,60)],period='本月')
        q3=dict(q,packet_hash=hashval(f3),tasks={'big':dict(account='wallet',release=ts(1,10),deadline=ts(1,15))},options=[['big']])
        a=g.dated_trial(o,tok,turns,f3,DATED_ACTION,q3)
        ck('native_known_mandatory_cash_gate',st(a)=='DATED_COMPARISON_ONLY' and a['rows'][0]['status']=='INFEASIBLE',a)
        bad=deepcopy(q2);bad['dependencies']=[['read','write'],['write','read']]
        ck('native_dependency_cycle_never_feasible',st(g.dated_trial(o,tok,turns2,f2,DATED_ACTION,bad))=='UNKNOWN')
        bad=deepcopy(q2);bad['generation']-=1
        ck('native_stale_generation_denied',st(g.dated_trial(o,tok,turns2,f2,DATED_ACTION,bad))=='UNKNOWN')
        bad=deepcopy(q2);bad['packet_hash']='other'
        ck('native_wrong_packet_denied',st(g.dated_trial(o,tok,turns2,f2,DATED_ACTION,bad))=='UNKNOWN')
        bad=deepcopy(q2);bad['tasks']['read']['release']=ts(1,10,5)
        ck('native_off_grid_never_feasible',st(g.dated_trial(o,tok,turns2,f2,DATED_ACTION,bad))=='UNKNOWN')
        bad=deepcopy(q2);bad['tasks']['read']['account']='unknown'
        ck('native_wrong_account_denied',st(g.dated_trial(o,tok,turns2,f2,DATED_ACTION,bad))=='UNKNOWN')
        bad=deepcopy(f2);bad['currency']=None;bb=deepcopy(q2);bb['packet_hash']=hashval(bad)
        ck('native_currency_not_inferred',st(g.dated_trial(o,tok,turns2,bad,DATED_ACTION,bb))=='UNKNOWN')
        ck('dated_all_paths_no_write',snap()==before)
        bad=form(turns2,90000,240,0,0,[item('read','阅读',10000,60),item('write','写作',10000,60)],period='今天')
        dd=deepcopy(q2);dd['packet_hash']=hashval(bad);dd['tasks']['write']['deadline']=ts(2,12)
        ck('dated_period_scope_not_extended',st(g.dated_trial(o,tok,turns2,bad,DATED_ACTION,dd))=='UNKNOWN')
        # Actual saved forecast and explicitly reserved native task, then new read-only trial must retain it.
        a=start(h,B+Q);bb=binding(a);owners[bb['session_id'],bb['session_instance']]=o
        a=act(g.select_review(o,tok,'existing-reading',0,bb,'甲',SAVE),'select_accept',SAVE)
        ck('native_existing_forecast_saved',st(a)=='SAVED_FORECAST_ONLY',a);assert st(a)=='SAVED_FORECAST_ONLY',a
        sel=[dict(record='existing-reading',revision=1,tasks={'阅读':'held-read'},accounts={'A':'wallet'},events={},scope=NEW_SCOPE)]
        a=act(g.portfolio_review(o,tok,'hold-reading',sel),'portfolio_accept',RESERVE)
        ck('native_existing_reservation',st(a)=='RESEARCH_RESERVED_ONLY',a);assert st(a)=='RESEARCH_RESERVED_ONLY',a
        nx=g.date_context(o,tok);t3=['本月想安排一小时练习']
        f3=form(t3,30000,120,0,0,[item('practice','练习',10000,60)],period='本月')
        req=dict(packet_hash=hashval(f3),generation=nx['generation'],basis_hash=nx['basis_hash'],
          tasks={'practice':dict(account='wallet',release=ts(1,10),deadline=ts(1,15))},dependencies=[],options=[['practice']])
        before=snap();a=g.dated_trial(o,tok,t3,f3,DATED_ACTION,req)
        held_time=before['state']['portfolio']['bundles']['hold-reading']['placements'][0]
        p1=a.get('rows',[{}])[0].get('native_result',{}).get('placements',[])
        ck('dated_new_task_preserves_existing_appointment',st(a)=='DATED_COMPARISON_ONLY' and a['rows'][0]['status']=='FEASIBLE' and len(p1)==1 and (clock(p1[0]['start'])>=clock(held_time['end']) or clock(p1[0]['end'])<=clock(held_time['start'])) and snap()==before,a)
        ff=deepcopy(f3);ff['items'][0]['minutes']=120;req['packet_hash']=hashval(ff);a=g.dated_trial(o,tok,t3,ff,DATED_ACTION,req)
        ck('dated_existing_reserve_consumes_month_capacity',st(a)=='DATED_COMPARISON_ONLY' and a['rows'][0]['status']=='INFEASIBLE' and a['rows'][0]['native_result']['caps']['time_shortfall']==60 and snap()==before,a)
        # Historical feedback: two consecutive retrospective periods, then correction/withdraw/delete.
        # Dates use fixture's hub clock; no real user data.
        def save_retro(id,txt,period='上周'):
            a=g.retro_review(o,tok,id,[txt,f'允许保存{period}记录']);v=act(a,'retro_accept','确认仅在本机保存这条历史复盘及数量证据')
            assert st(v)=='SAVED_RETROSPECTIVE_ONLY',(a,v)
        save_retro('r1','上周计划阅读6小时，实际记录了4小时')
        t[0]=clock(ts(8,9));save_retro('r2','上周计划阅读5小时，实际记录了3小时')
        # Both reported periods disjoint, exact totals.
        r=g.retro_summary(o,tok);tot=r['groups'][0]['totals']
        ck('retro_disjoint_period_summary',tot==dict(planned_minutes=660,observed_minutes=420,delta_minutes=-240),r)
        rr=g.retrospective_records(o,tok)['records']['r1'];orig=snap()['state']['retro23']['r1']['value'];before=snap()
        change=dict(observed_minutes=300,outcome=dict(metric='完成题目',count=12,unit='题'))
        q=g.life_review(o,tok,'r1',rr['digest'],'correct',change)
        ck('retro_correction_preview_no_write',st(q)=='REVIEW_REQUIRED' and snap()==before,q.get('review'))
        ck('retro_wrong_owner_denied',st(act(q,'life_accept',LIFE_ACTIONS['correct'],'other',other))=='UNKNOWN' and snap()==before)
        ck('retro_wrong_action_denied',st(act(q,'life_accept',LIFE_ACTIONS['delete']))=='UNKNOWN' and snap()==before)
        a=act(q,'life_accept',LIFE_ACTIONS['correct']);ck('retro_correction_accepted',st(a)=='RETRO_CORRECTED_REPORTED_ONLY',a)
        new=g.retrospective_records(o,tok)['records']['r1'];v=new['value']
        ck('retro_correction_no_causal_or_plan_rewrite',v['planned_minutes']==360 and v['observed_minutes']==300 and v['delta_minutes']==-60 and v['learning_outcome']['count']==12 and v['causal_improvement'] is None and v['prospectively_frozen'] is False and snap()['state']['retro23']['r1']['value']==orig,v)
        ck('retro_replay_denied',st(act(q,'life_accept',LIFE_ACTIONS['correct']))=='UNKNOWN')
        ck('retro_stale_revision_denied',st(g.life_review(o,tok,'r1',rr['digest'],'correct',change))=='UNKNOWN')
        r=g.retro_summary(o,tok);ck('retro_summary_after_correction',r['groups'][0]['totals']==dict(planned_minutes=660,observed_minutes=480,delta_minutes=-180),r)
        before=snap();exp=g.retro_export(o,tok,EXPORT_ACTION)
        ck('retro_export_auth_and_digest',st(exp)=='EXPORT_ONLY' and hashval(exp['data'])==exp['digest'] and snap()==before and st(g.retro_export(o,tok,'同步'))=='UNKNOWN',exp)
        q=g.life_review(o,tok,'r1',new['digest'],'withdraw');a=act(q,'life_accept',LIFE_ACTIONS['withdraw'])
        ck('retro_withdraw_hides_from_summary',st(a)=='RETRO_WITHDRAWN' and g.retro_summary(o,tok)['groups'][0]['totals']==dict(planned_minutes=300,observed_minutes=180,delta_minutes=-120),a)
        stv=snap();r1=g.retro_current(stv['state'],'r1');ck('retro_withdrawn_not_exported',set(g.retro_export(o,tok,EXPORT_ACTION)['data']['records'])=={'r2'})
        q=g.life_review(o,tok,'r1',r1['digest'],'delete');a=act(q,'life_accept',LIFE_ACTIONS['delete'])
        s=snap()['state'];ck('retro_delete_logical_data_and_revisions',st(a)=='RETRO_LOGICALLY_DELETED' and 'r1' not in s['retro23'] and 'r1' not in s.get('retro24',{}) and hashval('r1') in s['retro24_deleted'],a)
        ck('retro_deleted_id_not_reused',st(g.retro_review(o,tok,'r1',['上周计划阅读1小时，实际用了1小时','允许保存上周记录']))=='UNKNOWN')
        ck('retro_restart_integrity',Journal(Path(d)/'journal.sqlite').view(o,tok)==snap())
        # Overlapping periods are never summed; new same-week report with same subject.
        save_retro('r3','上周计划阅读2小时，实际用了1小时')
        a=g.retro_summary(o,tok);ck('retro_overlap_not_double_counted',a['groups'][0]['overlap'] and a['groups'][0]['totals'] is None,a)
        r2=g.retrospective_records(o,tok)['records']['r2'];q=g.life_review(o,tok,'r2',r2['digest'],'withdraw')
        save_retro('r4','上周计划运动2小时，实际用了1小时');after=snap()
        ck('retro_stale_generation_denied',st(act(q,'life_accept',LIFE_ACTIONS['withdraw']))=='UNKNOWN' and snap()==after)
        ck('retro_does_not_modify_resource_basis',before['state']['portfolio']==snap()['state']['portfolio'])
        # Old dated context is now stale, due payment and missed window also protect.
        ck('date_stale_clock_denied',st(g.dated_trial(o,tok,turns2,f2,DATED_ACTION,q2))=='UNKNOWN')
    out=dict(development_journeys=journeys,checks=checks)
    (HERE/'results24.json').write_text(json.dumps(out,ensure_ascii=False,indent=2,default=str))
    print('journeys',sum(x['pass_'] for x in journeys),len(journeys))
    print('checks',sum(x['pass_'] for x in checks),len(checks))
    assert all(x['pass_'] for x in checks+journeys)
if __name__=='__main__':main()
