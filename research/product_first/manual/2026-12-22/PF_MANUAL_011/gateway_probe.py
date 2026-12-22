"""Actual CG11 PF10 source review -> research dated basis store -> bounded joint solver.
All actions and bases are fictional structured test premises.
"""
from native_replay import *
from dated_gateway import DatedGateway,BasisStore
from dated_accounts import solve
from fixtures import base,receipt,ts,hold
from readback import hashval
from copy import deepcopy
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
J='这周我有100人民币和4小时，准备资料要25人民币和2小时，学习要40人民币和1小时，求职要35人民币和1小时，学习和求职都得先准备资料，这些事能不能一起做？'
JP=J.replace('这些事','另有25人民币未到账，这些事')
M={'tasks':{'准备资料':'prep','学习':'learn','求职':'career'},'pending':[],'period':'本周','account_scope':['A','B'],'calendar':'calendarA','scope':'NEW_TASKS_EXPLICIT_DATED_BASIS','scenario':True,'evidence':'fictional explicit mapping'}
def check(z):
    assert z['authority']=='NONE' and not any(z[k] for k in ('execution','ledger_write','schedule_authorized','handoff_eligible'))
    assert 'offer' not in z and 'body' not in z
    return z
def start(h,t):return invoke(h,'start',dict(question=t,use_local_model=False),release=True)
def turn(h,v,t):return invoke(h,'turn',{**binding(v),'text':t,'use_local_model':False},release=True)
def trial(g,v):
    b=binding(v);a=check(g.review(b))
    if a['status']!='REVIEW_REQUIRED':return a
    return check(g.accept(b,a['challenge'],a['readback_sha256'],a['review']['action']))
def review(g,v,t,st,tok,m=None,owner='ownerA'):
    return check(g.dated_review(binding(v),t['trial'],t['readback_sha256'],st,owner,tok,deepcopy(M) if m is None else m))
def accept(g,v,a,st,tok,**kw):
    return check(g.dated_accept(kw.get('binding',binding(v)),kw.get('challenge',a['challenge']),kw.get('readback_sha256',a['readback_sha256']),
        kw.get('dated_sha256',a['dated_sha256']),kw.get('action',a['action']),st,kw.get('owner','ownerA'),tok))
def denied(fn):
    try:fn();return False
    except (ValueError,PermissionError,KeyError):return True
def main():
    rows=[];examples=[];tm=[datetime(2026,12,22,2,tzinfo=UTC)]
    def ctl(name,ok,detail=None):rows.append(dict(name=name,match=bool(ok),detail=detail))
    with tempfile.TemporaryDirectory() as d:
        path=Path(d);records=DecisionRecords(path/'native');h=ConversationHub(records=records,release_candidate_parsers=compositional_registry(),clock=lambda:tm[0])
        g=DatedGateway(h);v=start(h,J);t=trial(g,v);st=BasisStore(path/'basis.sqlite');tok=st.create('ownerA',base(),True);before=st.view('ownerA',tok)
        ctl('actual_source_aggregate_trial',t['status']=='TRIAL_AGGREGATE_FEASIBLE')
        a=review(g,v,t,st,tok);ctl('mapped_dated_trial_readback',a['status']=='DATED_REVIEW_REQUIRED')
        ctl('base_excludes_planned_transfer',a['preview']['base']['status']=='INFEASIBLE')
        ctl('conditional_transfer_timing_feasible',a['preview']['conditional']['status']=='FEASIBLE')
        loc={x['task']:x for x in a['preview']['conditional']['placements']}
        ctl('predecessor_once_across_dates',len(loc)==3 and loc['prep']['end']<=loc['learn']['start'] and loc['prep']['end']<=loc['career']['start'] and loc['learn']['start'].startswith('2026-12-23'))
        ctl('cash_transfer_conserved',a['preview']['conditional']['cash']['ending_available']=={'A':0,'B':0})
        ctl('same_minute_credit_not_used',loc['learn']['pay_at']=='2026-12-23T03:00+00:00')
        ctl('preview_no_basis_write',st.view('ownerA',tok)==before)
        ctl('wrong_action',accept(g,v,a,st,tok,action='确认转账')['status']=='UNKNOWN')
        ctl('wrong_digest',accept(g,v,a,st,tok,dated_sha256='0'*64)['status']=='UNKNOWN')
        ctl('wrong_owner',accept(g,v,a,st,tok,owner='ownerB')['status']=='UNKNOWN')
        ctl('wrong_token',accept(g,v,a,st,'bad')['status']=='UNKNOWN')
        other=start(h,J);ctl('cross_session',accept(g,v,a,st,tok,binding=binding(other))['status']=='UNKNOWN')
        a['preview']['problem']['accounts']['A']['opening']=999999
        a['mapping']['account_scope'].append('C')
        ctl('mutated_client_copy_not_authoritative',accept(g,v,a,st,tok,dated_sha256=hashval({'mapping':a['mapping'],'preview':a['preview']}))['status']=='UNKNOWN')
        z=accept(g,v,a,st,tok);ctl('exact_original_readback_accepted',z['status']=='DATED_READ_ONLY_COMPARISON' and z['preview']['problem']['accounts']['A']['opening']==4000)
        examples.append(dict(kind='initial_conditional_transfer',preview=z['preview']))
        ctl('single_use',accept(g,v,a,st,tok)['status']=='UNKNOWN')
        ctl('no_authorized_actual_write',st.view('ownerA',tok)==before and not records.root.exists())
        for name,mod in [('wrong_task',{'tasks':{'准备资料':'prep','学习':'career','求职':'learn'}}),('duplicate_task',{'tasks':{'准备资料':'prep','学习':'prep','求职':'career'}}),
             ('wrong_account_set',{'account_scope':['A']}),('account_scope_wrong_type',{'account_scope':'AB'}),('wrong_calendar',{'calendar':'wrong'}),
             ('wrong_period',{'period':'本月'}),('bad_scope',{'scope':'COMMIT'}),('missing_evidence',{'evidence':''}),('bad_scenario_flag',{'scenario':1}),
             ('extra_pending_identity',{'pending':['not-in-source']}),('unbound_task',{'tasks':{}})]:
            q=review(g,v,t,st,tok,{**deepcopy(M),**mod});ctl(name,q['status']=='UNKNOWN',q.get('reason'))
        # Correctly bound same source but explicit base-only scope.
        q=review(g,v,t,st,tok,{**deepcopy(M),'scenario':False});ctl('base_only_no_hypothetical_credit',q['status']=='DATED_REVIEW_REQUIRED' and q['preview']['conditional'] is None and q['preview']['base']['status']=='INFEASIBLE')
        # Explicit structured revision, external to language gateway, retains prior snapshot.
        old=review(g,v,t,st,tok);p=base();p['transfers'][0]['arrival']=ts(23,11)
        st.revise('ownerA',tok,1,p,True)
        ctl('stale_basis_challenge',accept(g,v,old,st,tok)['status']=='UNKNOWN')
        q=review(g,v,t,st,tok);ctl('late_transfer_recomputed',q['status']=='DATED_REVIEW_REQUIRED' and q['preview']['conditional']['status']=='INFEASIBLE' and q['preview']['basis_rev']==2)
        accepted=accept(g,v,q,st,tok);examples.append(dict(kind='late_transfer_revision',preview=accepted['preview']))
        history=st.history('ownerA',tok);ctl('immutable_prior_snapshot_replay',len(history)==2 and history[0]['problem']==before['problem'] and solve(history[0]['problem'],True)['status']=='FEASIBLE')
        ctl('stale_basis_cas_rejected',denied(lambda:st.revise('ownerA',tok,1,base(),True)))
        ctl('unconfirmed_basis_revision_rejected',denied(lambda:st.revise('ownerA',tok,2,base(),False)))
        # Invalid mapped quantities/resources must not silently use snapshot's other task costs.
        p=base();p['tasks']['learn']['minor']=4500;st.revise('ownerA',tok,2,p,True)
        ctl('mapped_amount_changed',review(g,v,t,st,tok)['status']=='UNKNOWN')
        p=base();p['dependencies']=[['learn','prep']];st.revise('ownerA',tok,3,p,True)
        ctl('mapped_dependency_changed',review(g,v,t,st,tok)['status']=='UNKNOWN')
        st.revise('ownerA',tok,4,base(),True)
        # Opening corrections require a new exact account basis and old source cannot be reused.
        changed=base();changed['accounts']['A']['opening']=4100
        ctl('opening_change_without_fresh_basis',denied(lambda:st.revise('ownerA',tok,5,changed,True)))
        changed['accounts']['A']['basis']='A_new_observed_fixture'
        ctl('explicit_new_basis_revision',st.revise('ownerA',tok,5,changed,True)==6)
        ctl('historic_basis_replay_rejected',denied(lambda:st.revise('ownerA',tok,6,base(),True)))
        restored=base();restored['accounts']['A']['basis']='A_third_fixture_basis'
        ctl('new_basis_not_rollback_source',st.revise('ownerA',tok,6,restored,True)==7)
        # Native update invalidates all dated confirmation derived from prior source.
        q=review(g,v,t,st,tok);v2=turn(h,v,'学习费用改成45人民币')
        ctl('source_revision_invalidates_dated_preview',accept(g,v,q,st,tok)['status']=='UNKNOWN')
        t2=trial(g,v2);ctl('new_aggregate_gap_blocks_dated_trial',t2['status']=='TRIAL_INSUFFICIENT' and review(g,v2,t2,st,tok)['status']=='UNKNOWN')
        v=start(h,J);t=trial(g,v);q=review(g,v,t,st,tok)
        tm[0]+=timedelta(minutes=1);ctl('basis_cutoff_not_current_minute',accept(g,v,q,st,tok)['status']=='UNKNOWN')
        tm[0]-=timedelta(minutes=1)
        q=review(g,v,t,st,tok);ctl('trial_revocation_invalidates_dated',g.revoke(binding(v),t['trial'],t['readback_sha256']) and accept(g,v,q,st,tok)['status']=='UNKNOWN')
        v=start(h,J);t=trial(g,v);q=review(g,v,t,st,tok)
        with ThreadPoolExecutor(max_workers=6) as ex:rs=list(ex.map(lambda _:accept(g,v,q,st,tok)['status'],range(6)))
        ctl('concurrent_challenge_single_use',rs.count('DATED_READ_ONLY_COMPARISON')==1 and rs.count('UNKNOWN')==5,rs)
        # Separate pending receipt mapping, source receipts must correspond exactly.
        v=start(h,JP);t=trial(g,v);p=base();p['transfers']=[];p['receipts']=[receipt()];st2=BasisStore(path/'pending.sqlite');tok2=st2.create('ownerA',p,True)
        ctl('pending_source_exact_quantity',t['status']=='TRIAL_AGGREGATE_FEASIBLE' and t['frame']['pending'][0]['amount']==2500)
        ctl('pending_mapping_mandatory',review(g,v,t,st2,tok2)['status']=='UNKNOWN')
        m={**deepcopy(M),'pending':['earn1']};q=review(g,v,t,st2,tok2,m)
        ctl('pending_separated_base_conditional',q['status']=='DATED_REVIEW_REQUIRED' and q['preview']['base']['status']=='INFEASIBLE' and q['preview']['conditional']['status']=='FEASIBLE')
        z=accept(g,v,q,st2,tok2);examples.append(dict(kind='pending_external_receipt',preview=z['preview']))
        ctl('pending_receipt_not_saved_as_actual',z['status']=='DATED_READ_ONLY_COMPARISON' and st2.view('ownerA',tok2)['problem']['receipts'][0]['kind']=='PENDING_EXTERNAL_RECEIPT')
        p['receipts'][0]['minor']=2499;st2.revise('ownerA',tok2,1,p,True);ctl('pending_amount_mismatch',review(g,v,t,st2,tok2,m)['status']=='UNKNOWN')
        p['receipts'][0]['minor']=2500;p['receipts'][0]['at']=None;st2.revise('ownerA',tok2,2,p,True)
        q=review(g,v,t,st2,tok2,m);ctl('unknown_arrival_base_local_result',q['status']=='DATED_REVIEW_REQUIRED' and q['preview']['base']['status']=='INFEASIBLE' and q['preview']['conditional']['status']=='UNKNOWN')
        st2.revoke('ownerA',tok2,3,True);ctl('revoked_basis_confirmation_blocked',accept(g,v,q,st2,tok2)['status']=='UNKNOWN')
        # Civil dates are checked; an aligned horizon outside stated week is refused.
        v=start(h,J);t=trial(g,v);p=base();p['through']=ts(28,12);s3=BasisStore(path/'week.sqlite');tok3=s3.create('ownerA',p,True)
        ctl('outside_stated_week',review(g,v,t,s3,tok3)['status']=='UNKNOWN')
        ctl('no_native_record_storage',not records.root.exists())
    result=dict(classification='PUBLIC_AUTHOR_LIVE_CG11_RESEARCH_CONTROLS',count=len(rows),matches=sum(r['match'] for r in rows),failures=[r for r in rows if not r['match']],rows=rows)
    root=Path(__file__).parent;(root/'gateway_results.json').write_text(json.dumps(result,ensure_ascii=False,indent=2));(root/'gateway_examples.json').write_text(json.dumps(examples,ensure_ascii=False,indent=2))
    print(json.dumps({k:v for k,v in result.items() if k!='rows'},ensure_ascii=False,indent=2))
if __name__=='__main__':main()
