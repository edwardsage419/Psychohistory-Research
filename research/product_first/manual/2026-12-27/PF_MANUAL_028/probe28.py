"""Actual prior research host, synthetic users, no production writes or network."""
from pathlib import Path
from tempfile import TemporaryDirectory
from copy import deepcopy
import json
from session28 import CoordinationSession
from product28 import CoordinationHistory
from product25 import SAVE_GOAL
from prefill28 import ACTION as PREFILL_ACTION,propose
from joint28 import ACTION,STAGE_ACTION,solve_group
from case25 import base
from case26 import bind,CASH,entry
from risk26 import BOX,RISK_ACTION
from cases23 import make
from probe20 import ts,budget,win,account,request
from probe13 import host
from gateway22 import Journal,MONTH_OPEN,ADVANCE,clock
from oracle28 import bucket

HERE=Path(__file__).parent
F='FEASIBLE_UNDER_DECLARED_COMMON_AND_PLAN_CAPS'
def main():
    rows=[];prefills=[];journeys=[]
    def ck(id,ok,detail=None):
        rows.append(dict(id=id,pass_=bool(ok),detail=detail))
        if not ok:print('FAIL',id,str(detail)[:1500])
    def compact(a):return dict(status=a['status'],question_count=a.get('question_count',0),record_write=a.get('record_write',False),display=a.get('display'))
    def journey(name,steps,ok,new_fields,reused):
        journeys.append(dict(id=name,steps=[compact(x) for x in steps],operations=len(steps),questions=sum(x.get('question_count',0) for x in steps),
                             new_numeric_or_observation_fields=new_fields,reused_numeric_or_identity_fields=reused,pass_=bool(ok)))
    with TemporaryDirectory() as tmp:
        t=[clock(ts(1))];h=host(tmp,t);j=Journal(Path(tmp)/'journal.sqlite');o='fiction';tok=j.grant(o,True);other=j.grant('other',True)
        g=CoordinationHistory(h,j,owns_session=lambda w,b:False);u=CoordinationSession(g)
        def snap():return j.view(o,tok)
        def start(text):return u.start(o,tok,text)
        def act(a,k,p=None,who=o,token=tok,rev=None):return u.step(who,token,a['session'],a['revision'] if rev is None else rev,k,p or {})
        def review_accept(a):return act(a,'confirm',dict(action=a['detail']['review']['action'],review_hash=a['detail']['review_hash']))
        def end(a):return act(a,'cancel')
        def native(q,method,action):return getattr(g,method)(o,tok,q['challenge'],q['digest'],action)
        before=snap()
        for c in make():
            z=propose(c['turns']);expected=c['expected']['status'];known=expected in ('INSUFFICIENT','PARTIAL','FEASIBLE_FOR_REPORTED_RESOURCE_ONLY') and c['domain']!='feedback'
            ok=(z['status']=='RESOURCE_PREFILL_ONLY')==known
            if known:
                f=z['packet']['form'];e=z['packet']['evidence']
                ok=ok and all(c['turns'][v['source']['turn']][v['source']['span'][0]:v['source']['span'][1]]==v['source']['literal'] for v in e)
                ok=ok and all(f['mandatory'][d] is None for d in f['dimensions'] if not any(x['field']==['mandatory',d] for x in e))
            prefills.append(dict(id=c['id'],status=z['status'],evidence_count=z.get('evidence_count',0),missing=z.get('missing'),pass_=ok))
        ck('source_bound_prefill_prior_60',all(x['pass_'] for x in prefills),[x for x in prefills if not x['pass_']])
        # Cash scenario R1: no re-entry of five numbers; amount excluded if unreceived.
        c=make()[0];a=start(c['turns'][0]);steps=[a];a=act(a,'resource_prefill');steps.append(a)
        assert a['status']=='RESOURCE_PREFILL_ONLY',a
        ph=a['detail']['packet_hash'];a=act(a,'resource_prefill_confirm',dict(packet_hash=ph,patches=[],action=PREFILL_ACTION,preferences=None));steps.append(a)
        journey('resource_cash_prefill',steps,a['status']=='INSUFFICIENT' and a['detail']['dimensions']['cash_minor']['shortfall']==10000 and not a['detail']['pending_counted'],0,5)
        ck('prefill_no_resource_write',snap()==before)
        ck('ambiguous_later_revision_withholds_prefill',propose(c['turns']+['工具价格改成大概250元。'])['status']=='PREFILL_UNAVAILABLE')
        # Update after an explicit scope confirmation invalidates old packet.
        a=act(a,'text',dict(text='工具价格改成250元。'));a=act(a,'resource_prefill');new=a['detail']['packet_hash']
        old=act(a,'resource_prefill_confirm',dict(packet_hash=ph,patches=[],action=PREFILL_ACTION,preferences=None))
        ck('old_prefill_rejected_after_source_update',old['status']=='UNKNOWN')
        a=act(old,'resource_prefill');a=act(a,'resource_prefill_confirm',dict(packet_hash=new,patches=[],action=PREFILL_ACTION,preferences=None))
        ck('current_revision_amount_used',a['status']=='FEASIBLE_FOR_LISTED_TOTALS' and a['detail']['dimensions']['cash_minor']['required']==100000,a)
        end(a)
        # Missing mandatory and time remain unknown, explicit zeros supplied by user only.
        text='本周有500人民币和4小时，想阅读需要200人民币和3小时'
        a=start(text);steps=[a];a=act(a,'resource_prefill');steps.append(a)
        assert a['status']=='RESOURCE_PREFILL_ONLY',a
        z=a['detail'];ck('unknown_mandatory_not_default_zero',z['packet']['form']['mandatory']=={'cash_minor':None,'minutes':None})
        a=act(a,'resource_prefill_confirm',dict(packet_hash=z['packet_hash'],patches=[dict(field=['mandatory','cash_minor'],value=0),dict(field=['mandatory','minutes'],value=0)],action=PREFILL_ACTION,preferences=None));steps.append(a)
        journey('resource_two_dimension_prefill',steps,a['status']=='FEASIBLE_FOR_LISTED_TOTALS' and a['detail']['dimensions']['minutes']['shortfall']==0,2,4)
        end(a)
        # Native basis opened via existing owner-confirmed setup, not an action advertised by this facade.
        a=native(g.month_review(o,tok,'open20',dict(budget=budget(cash=90000,time=240),window=win('jan-window',ts(1),ts(3,23),account(100000,0,'opening'),[[ts(1,10),ts(1,15)]]))),'month_accept',MONTH_OPEN);assert a['status']=='MONTH_OPENED_RESEARCH_ONLY',a
        t[0]=clock(ts(1,9));a=native(g.advance_review(o,tok,request('morning',1,ts(1,9),account(100000,0,'morning'))),'advance_accept',ADVANCE);assert a['status']=='SEGMENTS_RECONCILED_REPORTED_ONLY',a
        # Native current resource stage from prefill: no re-entry of amounts.
        rtext='今天有300人民币和3小时，必须保留0人民币，必须保留0分钟，想阅读需要200人民币和1小时'
        a=start(rtext);steps=[a];a=act(a,'resource_prefill');steps.append(a)
        assert a['status']=='RESOURCE_PREFILL_ONLY',a
        a=act(a,'resource_prefill_confirm',dict(packet_hash=a['detail']['packet_hash'],patches=[],action=PREFILL_ACTION,preferences=None));steps.append(a)
        a=act(a,'date_context');steps.append(a)
        a=act(a,'date_trial',dict(action=__import__('product24').DATED_ACTION,mapping={'task1':dict(account='wallet',release=ts(1,10),deadline=ts(1,15))},dependencies=[],options=[['task1']]));steps.append(a)
        journey('resource_prefill_to_native_schedule',steps,a['status']=='DATED_COMPARISON_ONLY' and a['detail']['rows'][0]['status']=='FEASIBLE',0,6);end(a)
        turns=['两个月想完成编程及职业准备，核对共同资源。']
        s1=base(False);s2=deepcopy(s1);s2['goals'][0]['label']='职业准备';s2['goals'][0]['metric']='完成作品';s2['goals'][0]['unit']='份';s3=deepcopy(s1);s3['goals'][0]['label']='编程应用'
        def save(record,s,path):
            q=g.plan_review(o,tok,record,0,turns,s,[path]);a=native(q,'plan_accept',SAVE_GOAL);assert a['status']=='GOAL_PLAN_SAVED_ONLY',a
        save('A',s1,'guided');save('B',s2,'self');save('C',s3,'guided');before=snap()
        def goal_session():
            a=start(turns[0]);steps=[a]
            if a['route']!='goal':a=act(a,'choose_route',dict(route='goal'));steps.append(a)
            return a,steps
        a,steps=goal_session();a=act(a,'goal_menu');steps.append(a);ck('menu_current_owner_records',len(a['detail']['records'])==3 and g.goal_menu('other',other)['records']==[])
        a=act(a,'joint_draft',dict(records=['A','B']));steps.append(a);z=a['detail'];assert a['status']=='JOINT_DRAFT_ONLY',a
        ck('common_pool_not_summed',z['packet']['periods'][1]['capacity']['cash_minor']==70000 and len(z['candidates'])==8 and all(len(x['sources'])==2 for x in z['candidates']))
        def cmp(a,patches=None,shared=None,action=ACTION,packet=None):
            return act(a,'joint_compare',dict(packet_hash=packet or z['packet_hash'],patches=patches or [],shared=shared or [],action=action))
        a=cmp(a);steps.append(a)
        facts={tuple(r['records']):r['status'] for r in a['detail']['rows']}
        ck('each_plan_fits_joint_does_not',facts=={('A',):F,('B',):F,('A','B'):'INFEASIBLE'},{'+'.join(k):v for k,v in facts.items()})
        gaps={x['dimension']:x['shortfall'] for x in a['detail']['rows'][-1]['deficits'] if x['pool']=='COMMON' and x['period']==1}
        ck('explain_known_joint_cash_and_time_gaps',gaps=={'cash_minor':10000,'minutes':60},gaps)
        ck('maximal_options_no_priority',a['detail']['maximal_feasible_groups']==[['A'],['B']] and a['detail']['selected'] is None)
        journey('joint_conflict_visible',steps,facts[('A','B')]=='INFEASIBLE',0,8)
        # A new explicit common envelope can be proposed; no plan is automatically selected.
        a=cmp(a,[dict(field=[1,'capacity','cash_minor'],value=90000)])
        ck('cash_only_change_still_fails_time',a['detail']['rows'][-1]['status']=='INFEASIBLE')
        a=cmp(a,[dict(field=[1,'capacity','cash_minor'],value=90000),dict(field=[1,'capacity','minutes'],value=360)])
        steps2=[a];r=a['detail']['rows'][-1]
        ck('changed_common_envelope_still_obeys_each_plan',r['status']==F,r)
        a=act(a,'joint_stage',dict(group=['A','B']));steps2.append(a)
        assert a['status']=='JOINT_STAGE_DRAFT_ONLY',a
        ids=[x['id'] for x in a['detail']['form']['items']]
        mapping={k:dict(account='wallet',release=ts(1,10),deadline=ts(1,15)) for k in ids}
        bad=act(a,'joint_stage_trial',dict(stage_hash=a['detail']['stage_hash'],mapping=mapping,action='执行'))
        ck('joint_stage_requires_explicit_new_uncommitted_tasks',bad['status']=='UNKNOWN' and snap()==before)
        a=act(bad,'joint_stage',dict(group=['A','B']))
        b=act(a,'joint_stage_trial',dict(stage_hash=a['detail']['stage_hash'],mapping=mapping,action=STAGE_ACTION));steps2.append(b)
        ck('joint_native_current_stage',b['status']=='DATED_COMPARISON_ONLY' and b['detail']['rows'][0]['status']=='FEASIBLE' and len(b['detail']['future_tasks_excluded'])==2 and b['detail']['conditional_whole_plan_only'],b)
        journey('joint_current_stage',steps2,b['status']=='DATED_COMPARISON_ONLY' and b['detail']['rows'][0]['status']=='FEASIBLE',2,8)
        ck('coordination_read_only_and_owner_scope',snap()==before and act(b,'view',who='other',token=other)['status']=='UNKNOWN' and g.coordination_draft('other',tok,turns,['A','B'])['status']=='UNKNOWN')
        end(b)
        # Explicitly shared identity only. Same labels alone are not evidence.
        a,steps=goal_session();a=act(a,'joint_draft',dict(records=['A','C']));steps.append(a);z=a['detail']
        ck('possible_shared_labels_only_hints',len(z['possible_shared_tasks'])==2 and z['packet']['shared']==[])
        a=cmp(a);ck('unconfirmed_similar_tasks_count_separately',a['detail']['rows'][-1]['task_count']==4 and a['detail']['rows'][-1]['status']=='INFEASIBLE')
        shared=[[dict(record='A',task='prep'),dict(record='C',task='prep')],[dict(record='A',task='course'),dict(record='C',task='course')]]
        a=cmp(a,shared=shared[1:]);ck('mismatched_shared_predecessors_rejected',a['status']=='UNKNOWN')
        a=cmp(a,shared=shared);steps.append(a)
        ck('explicit_shared_tasks_once_common_pool',a['detail']['rows'][-1]['task_count']==2 and a['detail']['rows'][-1]['shared_count']==2 and a['detail']['rows'][-1]['status']==F)
        usage=a['detail']['rows'][-1]['usage'];pools={x['pool']:x['dimensions']['cash_minor']['required'] for x in usage if x['period']==0}
        ck('common_task_once_each_plan_ceiling_checked',pools=={'COMMON':40000,'A':40000,'C':40000},pools)
        journey('shared_identity_explicit',steps,a['detail']['rows'][-1]['status']==F,0,8)
        a=cmp(a,shared=shared,action='支付');ck('wrong_common_action_rejected',a['status']=='UNKNOWN')
        tri=g.coordination_draft(o,tok,turns,['A','B','C']);z3=g.coordination_compare(o,tok,turns,['A','B','C'],tri['packet_hash'],[dict(field=[1,'capacity','cash_minor'],value=90000),dict(field=[1,'capacity','minutes'],value=360)],shared,ACTION)
        ck('three_plan_all_seven_subsets_actual_saved_records',len(z3['rows'])==7 and z3['rows'][-1]['status']==F and z3['rows'][-1]['task_count']==4)
        # A separately declared hard risk on the attached record must not be bypassed by the joint stage.
        rr,_=goal_session();rr=act(rr,'goal_progress',dict(record='A'))
        rr=act(rr,'goal_risk',dict(profile=bind(s1,(CASH,[entry('cap',20000,40000)])),action=RISK_ACTION,model=BOX))
        ck('hard_saved_risk_fixture',rr['detail']['saved_plan_assessment']['status']=='ROBUST_INFEASIBLE_OUTER_BOX')
        rr=act(rr,'joint_draft',dict(records=['A','C']));zz=rr['detail'];rr=act(rr,'joint_compare',dict(packet_hash=zz['packet_hash'],patches=[],shared=shared,action=ACTION))
        ck('joint_point_result_does_not_merge_separate_risk_profile',rr['detail']['rows'][-1]['status']==F and 'SEPARATE_RISK_PROFILES_NOT_COMPOSED' in rr['detail']['qualification'])
        rr=act(rr,'joint_stage',dict(group=['A','C']));ck('hard_risk_not_bypassed_by_joint_stage',rr['status']=='UNKNOWN' and rr['detail']['reason']=='attached_plan_risk_blocks_joint_stage');end(rr)
        earlier=g.outcome_prefill(o,tok,'B','learn')
        # Stale journal draft after authorized report from another session.
        d,ss=goal_session();d=act(d,'goal_progress',dict(record='A'));ss.append(d);d=act(d,'outcome_prefill',dict(goal='learn'));ss.append(d)
        op=d['detail']['packet'];ck('outcome_actual_not_prefilled',op['actual'] is None and op['metric']=='完成练习' and op['unit']=='题')
        p=dict(packet_hash=d['detail']['packet_hash'],obs_id='ob1',observed_at=ts(1,9),value=2,completed_tasks=['prep'],effort_record_ids=[])
        d=act(d,'outcome_prefill_review',p);ss.append(d);ck('outcome_review_read_only',snap()==before and d['status']=='REVIEW_REQUIRED')
        d=review_accept(d);ss.append(d);ck('outcome_explicit_save',d['status']=='GOAL_OUTCOME_REPORTED_ONLY')
        d=act(d,'goal_progress',dict(record='A'));ss.append(d);pr=d['detail']['progress']['goals'][0]
        journey('outcome_metric_reuse',ss,pr['last_observed_value']==2 and pr['reported_remaining']==8 and pr['causal_improvement'] is None,3,3)
        ck('outcome_generation_stale_before_review',g.outcome_prefill_review(o,tok,earlier['packet'],earlier['packet_hash'],'stale',ts(1,9),1,None,[])['status']=='UNKNOWN')
        stale=cmp(a,shared=shared);ck('stale_joint_snapshot_rejected_after_report',stale['status']=='UNKNOWN')
        a=act(stale,'joint_draft',dict(records=['A','C']));z=a['detail'];a=cmp(a,shared=shared)
        ck('reported_completed_tasks_require_reconciliation',a['detail']['rows'][-1]['status']=='UNKNOWN' and a['detail']['rows'][1]['status']==F,a['detail']['rows'])
        ck('all_coordination_no_ledger_change',snap()['state']['portfolio']==before['state']['portfolio'])
        end(a);end(d)
        # Fresh pair with different period declarations does not silently rebase the calendar.
        ss=deepcopy(s1);ss['periods'][0]['end']='2027-01-31';ss['periods'][1]['start']='2027-01-31';save('D',ss,'guided')
        ck('different_period_boundaries_require_reconciliation',g.coordination_draft(o,tok,turns,['B','D'])['status']=='UNKNOWN')
        ss=deepcopy(s3);ss['periods'][0]['capacity']['cash_minor']=90000;ss['tasks'][0]['cash_minor']=21000;save('E',ss,'guided')
        draftE=g.coordination_draft(o,tok,turns,['A','E'])
        ck('different_declared_caps_do_not_autofill_common',draftE['packet']['periods'][0]['capacity']['cash_minor'] is None)
        sh=[[dict(record='A',task='prep'),dict(record='E',task='prep')]]
        ck('shared_task_different_quantities_rejected',g.coordination_compare(o,tok,turns,['A','E'],draftE['packet_hash'],[],sh,ACTION)['status']=='UNKNOWN')
        ck('fully_closed_session_cleanup',not u.sessions and not g.items)
    # Explicit joint witness essential: separate feasibility cannot be conjoined when allocations differ.
    nodes={k:dict(id=k,label=k,cash_minor=1,minutes=1,earliest=0,latest=1,predecessors=[],owners=[k],refs=[]) for k in ['A','B']}
    pm={k:dict(reconciliation_required=False,scenario=dict(periods=[bucket(1,1),bucket(0,1)])) for k in nodes}
    common=dict(periods=[bucket(1,2),bucket(1,2)])
    ck('separate_feasibility_not_joint_witness',all(solve_group(nodes,pm,common,[k])['status']==F for k in nodes) and solve_group(nodes,pm,common,['A','B'])['status']=='INFEASIBLE')
    common=dict(periods=[bucket(2,2),bucket(2,2)])
    ck('search_cutoff_returns_unknown',solve_group(nodes,pm,common,['A','B'],limit=1)['status']=='UNKNOWN')
    result=dict(checks=rows,prefills=prefills,journeys=journeys)
    (HERE/'results28.json').write_text(json.dumps(result,ensure_ascii=False,indent=2,default=str))
    for k,v in result.items():print(k,sum(x['pass_'] for x in v),'/',len(v))
    print('prefill_available',sum(x['status']=='RESOURCE_PREFILL_ONLY' for x in prefills))
    print('journeys',[(x['id'],x['operations'],x['questions'],x['new_numeric_or_observation_fields'],x['reused_numeric_or_identity_fields']) for x in journeys])
    assert all(x['pass_'] for v in result.values() for x in v)
if __name__=='__main__':main()
