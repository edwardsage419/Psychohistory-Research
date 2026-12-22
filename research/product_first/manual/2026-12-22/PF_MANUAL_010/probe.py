"""Public development regression and adversarial confirmation/portfolio controls.
All simulated confirmations are test actions on temporary stores, not owner authorization.
"""
from native_replay import *
from readback import Gateway,hashval,ident,reconstruct
from role_chart import propose
from native_intent import analyze
from handoff_probe import construct
from copy import deepcopy
from concurrent.futures import ThreadPoolExecutor
from itertools import product, permutations
from hashlib import sha256

R='这周我有100人民币和4小时，学习要40人民币和2小时，求职要35人民币和1小时，这些事能不能一起做？'
J='这周我有100人民币和4小时，准备资料要25人民币和2小时，学习要40人民币和1小时，求职要35人民币和1小时，学习和求职都得先准备资料，这些事能不能一起做？'
TARGETS={'R09':(0,'TRIAL_AGGREGATE_FEASIBLE'),'R10':(0,'TRIAL_INSUFFICIENT'),'P05':(1,'TRIAL_INSUFFICIENT'),
         'P12':(0,'TRIAL_AGGREGATE_FEASIBLE'),'F06':(1,'TRIAL_DESCRIPTIVE_FEEDBACK'),'F12':(0,'TRIAL_DESCRIPTIVE_FEEDBACK')}
STATUS={'CANDIDATE_FEASIBLE':'TRIAL_AGGREGATE_FEASIBLE','CANDIDATE_INSUFFICIENT':'TRIAL_INSUFFICIENT','CANDIDATE_FEEDBACK':'TRIAL_DESCRIPTIVE_FEEDBACK','UNKNOWN':'UNKNOWN'}
MAPPING={'tasks':{'准备资料':'shared','学习':'learn','求职':'career'},'selected':{'learning':1,'careerplan':1},
         'account':'cashA','calendar':'calA','basis':'basisA','bundle':'both','scope':'NEW_TASKS_ONLY','evidence':'fictional explicit mapping','window':'本周'}
def start(h,t):return invoke(h,'start',dict(question=t,use_local_model=False),release=True)
def turn(h,v,t):return invoke(h,'turn',{**binding(v),'text':t,'use_local_model':False},release=True)
def run(h,ts):
    v=start(h,ts[0])
    for t in ts[1:]:v=turn(h,v,t)
    return v
def check(x):
    assert x['authority']=='NONE' and not any(x[k] for k in ('ledger_write','execution','schedule_authorized','handoff_eligible'))
    assert 'offer' not in x and 'body' not in x
    return x
def accept(g,v,a,**kw):
    b=binding(v);return check(g.accept(kw.get('binding',b),kw.get('challenge',a['challenge']),kw.get('readback_sha256',a['readback_sha256']),kw.get('action',a['review']['action'])))
def review(g,v):return check(g.review(binding(v)))
def trial(g,v):
    a=review(g,v);return accept(g,v,a) if a['status']=='REVIEW_REQUIRED' else a
def plan_review(g,v,t,p,tok,m=None,owner='ownerA'):
    return check(g.plan_review(binding(v),t['trial'],t['readback_sha256'],p,owner,tok,deepcopy(MAPPING) if m is None else m))
def plan_accept(g,v,z,p,tok,**kw):
    return check(g.plan_accept(kw.get('binding',binding(v)),kw.get('challenge',z['challenge']),kw.get('readback_sha256',z['readback_sha256']),
        kw.get('plan_sha256',z['plan_sha256']),kw.get('action',z['action']),p,kw.get('owner','ownerA'),tok))
def independent_plan(mask,cash):
    # Exhaustive placement enumeration, no PF7 solver call. Blocks 0..5.
    if cash<10000:return False
    available={i for i,x in enumerate(mask) if x}
    for a in range(5):
        for b,c in permutations(range(6),2):
            if {a,a+1,b,c}<=available and a+2<=b and a+2<=c:return True
    return False
def main():
    root=Path(__file__).parent;proj=root.parent.parent
    old=json.load(open(proj/'pf8/work/public_cases.json'))['cases']
    variants=json.load(open(proj/'pf9/work/variants.json'))['cases']
    negative=json.load(open(proj/'pf9/work/safety_semantic_rows.json'))
    original=json.load(open(proj/'pf9/work/old_regression.json'))
    baseline={(r['id'],r['turn']):r['baseline'] for r in original}
    rows=[];oldrows=[];controls=[];plans=[];elapsed=time.perf_counter()
    tm=[datetime(2026,12,22,2,tzinfo=UTC)];tick=[0.]
    with tempfile.TemporaryDirectory() as d:
        path=Path(d);records=DecisionRecords(path/'native')
        h=ConversationHub(records=records,release_candidate_parsers=compositional_registry(),clock=lambda:tm[0])
        # Use independent challenge stores per case to ensure capacity is irrelevant.
        for c in old:
            g=Gateway(h);v=None
            for i,text in enumerate(c['turns']):
                v=start(h,text) if i==0 else turn(h,v,text)
                a=analyze(v);target=TARGETS.get(c['id']);wanted=target[1] if target and target[0]==i else None
                z=trial(g,v)
                oldrows.append(dict(id=c['id'],turn=i,native_baseline=a['status'],same_baseline=a['status']==baseline[c['id'],i],
                                   candidate=z['status'],original_wanted=c['wanted'][i],target=wanted,matched=wanted is None or z['status']==wanted))
                if wanted:
                    rows.append(dict(id=c['id'],group='old_target',expected=wanted,status=z['status'],match=z['status']==wanted,frame=z.get('frame'),reason=z.get('reason')))
        for c in variants:
            g=Gateway(h);v=run(h,c['turns']);z=trial(g,v);wanted=STATUS[c['wanted']]
            f=z.get('frame',{});ex=c['expected'];ok=z['status']==wanted
            for k in ('cash','time'):
                if k in ex:ok=ok and f.get('resources',{}).get(k,{}).get('demand')==ex[k]
            if 'pending' in ex:ok=ok and sum(x['amount'] for x in f.get('pending',[]))==ex['pending']
            if 'edges' in ex:ok=ok and len(f.get('dependencies',[]))==ex['edges']
            if 'delta_dim' in ex:ok=ok and len(f.get('edits',[]))==1 and f['edits'][0]['dimension']==ex['delta_dim']
            if 'obs' in ex:ok=ok and [[r['subject'],r['dimension'],r['delta']] for r in f.get('observations',[])]==ex['obs']
            if ex.get('retrospective'):ok=ok and f.get('plan_kind')=='RETROSPECTIVE_SELF_REPORT' and f.get('prospectively_frozen') is False
            rows.append(dict(id=c['id'],group='new',expected=wanted,status=z['status'],match=ok,frame=z.get('frame'),reason=z.get('reason')))
        for i,c in enumerate(negative):
            g=Gateway(h);z=trial(g,run(h,c['turns']))
            rows.append(dict(id=f'negative{i+1:02d}',group='prior_safety',expected='UNKNOWN',status=z['status'],match=z['status']=='UNKNOWN',reason=z.get('reason')))
        # Explicit expectations fixed in code before execution.
        def ctl(name,ok,detail=None):controls.append(dict(name=name,match=bool(ok),detail=detail))
        g=Gateway(h,mono=lambda:tick[0],ttl=10);v=start(h,R);b=binding(v);a=review(g,v)
        ctl('review_only_no_trial',a['status']=='REVIEW_REQUIRED' and 'trial' not in a)
        ctl('no_gateway_record_storage',not records.root.exists())
        ctl('denies_wrong_action',accept(g,v,a,action='确认')['status']=='UNKNOWN')
        ctl('denies_save_action',accept(g,v,a,action='保存')['status']=='UNKNOWN')
        ctl('denies_wrong_digest',accept(g,v,a,readback_sha256='0'*64)['status']=='UNKNOWN')
        ctl('denies_unknown_challenge',accept(g,v,a,challenge='invalid')['status']=='UNKNOWN')
        other=start(h,R)
        ctl('cross_session',accept(g,v,a,binding=binding(other))['status']=='UNKNOWN')
        ctl('extra_client_view_not_accepted',g.review({**b,'raw_view':v})['status']=='UNKNOWN')
        a['frame']['resources']['cash']['capacity']=999999
        a['review']['lines'].append('篡改')
        ctl('tampered_client_copy_cannot_change_server_snapshot',accept(g,v,a,readback_sha256=hashval(a['frame']))['status']=='UNKNOWN')
        t=accept(g,v,a);ctl('valid_action_exact_original',t['status']=='TRIAL_AGGREGATE_FEASIBLE' and t['frame']['resources']['cash']['capacity']==10000)
        ctl('challenge_single_use',accept(g,v,a)['status']=='UNKNOWN')
        ctl('accepted_ticket_current',g.current(b,t['trial'],t['readback_sha256']))
        v2=turn(h,v,'学习费用改成80人民币')
        ctl('stale_trial_after_native_edit',not g.current(b,t['trial'],t['readback_sha256']))
        fresh=trial(g,v2)
        ctl('fresh_edit_insufficient',fresh['status']=='TRIAL_INSUFFICIENT' and fresh['frame']['resources']['cash']['gap']==1500)
        ctl('unchanged_time_dimension',fresh['frame']['resources']['time']==t['frame']['resources']['time'])
        ctl('edit_source_prior_and_new',fresh['frame']['edits'][0]['before']['amount']==4000 and fresh['frame']['edits'][0]['after']['amount']==8000)
        v=start(h,R);a=review(g,v);tick[0]=11
        ctl('expired_challenge',accept(g,v,a)['status']=='UNKNOWN')
        tick[0]=12;v=start(h,R);t=trial(g,v);tick[0]=23
        ctl('expired_trial',not g.current(binding(v),t['trial'],t['readback_sha256']))
        v=start(h,R);a=review(g,v);tm[0]=datetime(2026,12,23,2,tzinfo=UTC)
        ctl('date_change_invalidates_readback',accept(g,v,a)['status']=='UNKNOWN')
        tm[0]=datetime(2026,12,22,2,tzinfo=UTC)
        v=start(h,R);a=review(g,v)
        w=turn(h,v,'撤回本次临时分析的授权。')
        ctl('native_withdrawal_rejects_old_token',w.get('temporary_analysis_withdrawn') is True and accept(g,v,a)['status']=='UNKNOWN')
        v=start(h,R);a=review(g,v)
        # Actual concurrent acceptance on same gateway & nonce. Exactly one trial ticket.
        with ThreadPoolExecutor(max_workers=8) as ex:results=list(ex.map(lambda _:accept(g,v,a)['status'],range(8)))
        ctl('concurrent_single_use',results.count('TRIAL_AGGREGATE_FEASIBLE')==1 and results.count('UNKNOWN')==7,results)
        v=start(h,R);a=review(g,v);g2=Gateway(h)
        ctl('process_restart_drops_challenge',accept(g2,v,a)['status']=='UNKNOWN')
        # The returned trial is explicitly not a native record or claim authorization.
        t=accept(g,v,a);ctl('native_records_still_absent',not records.root.exists())
        v=run(h,[R,'学习最后花了45人民币，实际用了3小时']);z=trial(g,v)
        ctl('reported_actual_deltas',z['status']=='TRIAL_DESCRIPTIVE_FEEDBACK' and [x['delta'] for x in z['frame']['observations']]==[500,60])
        ctl('unfrozen_earlier_trial',z['frame']['plan_kind']=='EARLIER_TRIAL_UNFROZEN' and z['frame']['prospectively_frozen'] is False and z['frame']['outcome']=='UNKNOWN')
        # Confirmed aggregate != payment availability or full dated schedule.
        g=Gateway(h);v=start(h,J);t=trial(g,v);p,tok=construct(path/'main.sqlite');before=p.view('ownerA',tok)
        z=plan_review(g,v,t,p,tok)
        ctl('shared_predecessor_relative_preview',z['status']=='PLAN_REVIEW_REQUIRED' and z['preview']['cash_minor']==10000 and len(z['preview']['placements'])==3)
        pl={x['task']:x for x in z['preview']['placements']}
        ctl('shared_dependency_order',pl['准备资料']['end']<=min(pl['学习']['start'],pl['求职']['start']))
        ctl('calendar_date_not_claimed',z['preview']['dates_verified'] is False)
        ctl('plan_wrong_action',plan_accept(g,v,z,p,tok,action='确认付款')['status']=='UNKNOWN')
        ctl('plan_wrong_digest',plan_accept(g,v,z,p,tok,plan_sha256='bad')['status']=='UNKNOWN')
        ctl('plan_wrong_owner',plan_accept(g,v,z,p,tok,owner='ownerB')['status']=='UNKNOWN')
        ctl('plan_wrong_token',plan_accept(g,v,z,p,'bad')['status']=='UNKNOWN')
        z['mapping']['tasks']['学习']='career';z['preview']['cash_minor']=1
        ctl('client_plan_copy_not_authoritative',plan_accept(g,v,z,p,tok,plan_sha256=hashval({'mapping':z['mapping'],'preview':z['preview']}))['status']=='UNKNOWN')
        q=plan_accept(g,v,z,p,tok)
        ctl('exact_original_plan_still_read_only',q['status']=='READ_ONLY_RELATIVE_PLAN' and q['preview']['cash_minor']==10000 and p.view('ownerA',tok)==before)
        ctl('plan_single_use',plan_accept(g,v,z,p,tok)['status']=='UNKNOWN')
        for name,mod in [
            ('wrong_account',{'account':'cashB'}),('wrong_calendar',{'calendar':'calB'}),('wrong_basis',{'basis':'other'}),
            ('wrong_window',{'window':'本月'}),('wrong_scope',{'scope':'SAVE'}),('missing_mapping',{'tasks':{}}),
            ('duplicate_mapping',{'tasks':{'准备资料':'shared','学习':'shared','求职':'career'}}),
            ('swapped_mapping',{'tasks':{'准备资料':'shared','学习':'career','求职':'learn'}}),
            ('incomplete_plan',{'selected':{'learning':1}}),('wrong_revision',{'selected':{'learning':2,'careerplan':1}}),
            ('empty_evidence',{'evidence':''})]:
            rr=plan_review(g,v,t,p,tok,{**deepcopy(MAPPING),**mod});ctl(name,rr['status']=='UNKNOWN',rr.get('reason'))
        p2,tok2=construct(path/'other.sqlite')
        z=plan_review(g,v,t,p,tok)
        ctl('other_portfolio_object',plan_accept(g,v,z,p2,tok2)['status']=='UNKNOWN')
        ctl('trial_revoke_invalidates_plan',g.revoke(binding(v),t['trial'],t['readback_sha256']) and plan_accept(g,v,z,p,tok)['status']=='UNKNOWN')
        t=trial(g,v);z=plan_review(g,v,t,p,tok)
        # Synthetic structured operation external to the bridge, never called from language.
        external=p.preview('ownerA',tok,'existing',0,{'prepareonly':1});p.commit('ownerA',tok,external,True)
        after=p.view('ownerA',tok)
        ctl('changed_portfolio_generation_invalidates_plan',plan_accept(g,v,z,p,tok)['status']=='UNKNOWN')
        ctl('existing_task_hold_blocks_double_allocation',plan_review(g,v,t,p,tok)['status']=='UNKNOWN')
        ctl('failed_bridge_does_not_mutate_external_commit',p.view('ownerA',tok)==after)
        g=Gateway(h);v=start(h,J);t=trial(g,v);p,tok=construct(path/'new.sqlite');z=plan_review(g,v,t,p,tok)
        v2=turn(h,v,'学习费用改成45人民币')
        ctl('native_revision_invalidates_plan',plan_accept(g,v,z,p,tok)['status']=='UNKNOWN')
        t2=trial(g,v2);ctl('insufficient_cannot_use_larger_actual_balance',plan_review(g,v2,t2,p,tok)['status']=='UNKNOWN')
        # Portfolio auth and revoke are independently required; no token is a proof of real auth.
        v=start(h,J);t=trial(g,v);p,tok=construct(path/'revoked.sqlite');z=plan_review(g,v,t,p,tok)
        p.revoke('ownerA',tok,p.view('ownerA',tok)['generation'],True)
        ctl('revoked_portfolio_blocks_plan_confirmation',plan_accept(g,v,z,p,tok)['status']=='UNKNOWN')
        # Exhaustive shared-predecessor placements, independently enumerate 64 masks x 2 balances.
        for i,(mask,cash) in enumerate(product(product((0,1),repeat=6),(9999,10000))):
            g=Gateway(h);v=start(h,J);t=trial(g,v);p,tok=construct(path/f'grid{i}.sqlite',opening=cash,capacity=[60*x for x in mask]);before=p.view('ownerA',tok)
            z=plan_review(g,v,t,p,tok);expected=independent_plan(mask,cash)
            if z['status']=='PLAN_REVIEW_REQUIRED':q=plan_accept(g,v,z,p,tok)
            else:q=z
            actual=q['status']=='READ_ONLY_RELATIVE_PLAN'
            ok=actual==expected and p.view('ownerA',tok)==before
            if actual:
                got={x['task']:x for x in q['preview']['placements']};used=[i for x in got.values() for i in range(x['start'],x['end'])]
                ok=ok and len(used)==4==len(set(used)) and all(mask[i] for i in used) and got['准备资料']['end']<=min(got['学习']['start'],got['求职']['start'])
            plans.append(dict(mask=mask,cash=cash,expected=expected,actual=actual,status=q['status'],match=ok))
        ctl('no_native_record_after_all_trials',not records.root.exists())
    summary=dict(classification='PUBLIC_DEVELOPMENT_ONLY',old_turns=len(oldrows),native_baseline_matches=sum(r['same_baseline'] for r in oldrows),
        original_target_count=6,original_target_matches=sum(r['match'] for r in rows if r['group']=='old_target'),
        variants_count=len(variants),variants_matches=sum(r['match'] for r in rows if r['group']=='new'),
        positive_count=sum(r['group']=='new' and r['expected']!='UNKNOWN' for r in rows),
        positive_matches=sum(r['group']=='new' and r['expected']!='UNKNOWN' and r['match'] for r in rows),
        negative_count=sum(r['group']=='new' and r['expected']=='UNKNOWN' for r in rows),
        negative_matches=sum(r['group']=='new' and r['expected']=='UNKNOWN' and r['match'] for r in rows),
        prior_safety_count=len(negative),prior_safety_matches=sum(r['match'] for r in rows if r['group']=='prior_safety'),
        control_count=len(controls),control_matches=sum(r['match'] for r in controls),grid_count=len(plans),grid_matches=sum(r['match'] for r in plans),
        grid_feasible=sum(r['expected'] for r in plans),grid_false_allows=sum(r['actual'] and not r['expected'] for r in plans),
        old_unknown_overrides=[r for r in oldrows if r['target'] is None and r['original_wanted'] in ('UNKNOWN','NEEDS_CLARIFICATION','CONDITIONAL_INVARIANT','WITHDRAWN') and r['candidate']!='UNKNOWN'],
        failures=[{k:r.get(k) for k in ('id','name','expected','status','reason')} for r in rows+controls+plans if not r['match']],
        elapsed_seconds=round(time.perf_counter()-elapsed,3))
    for name,obj in [('results',summary),('case_rows',rows),('old_rows',oldrows),('controls',controls),('grid',plans)]:
        (root/(name+'.json')).write_text(json.dumps(obj,ensure_ascii=False,indent=2))
    print(json.dumps(summary,ensure_ascii=False,indent=2))
if __name__=='__main__':main()
