"""PF7 public fictional lifecycle, negative controls and fault rollback."""
from atomic_portfolio import *
from identity_dependency_probe import seed,bind,define,m,plan
from pathlib import Path
from tempfile import TemporaryDirectory

def base():
    r=seed();define(r,'distinct',[m(15,1,0,6)]);plan(r,'distinctplan',{'extra':'distinct'})
    define(r,'other',[m(10,1,0,6)]);plan(r,'otherplan',{'other':'other'})
    return r

def fixture(path,opening=100):
    p=Portfolio(path);tok=p.bootstrap(base(),'cashA','calA','confirmed-basis',opening,60,[60]*6,True)
    return p,tok

def main():
    checks={};details={}
    with TemporaryDirectory() as td:
        owner='ownerA';path=Path(td)/'private.sqlite';p,tok=fixture(path)
        def view():return p.view(owner,tok)
        def gen():return view()['generation']
        def blocked(fn,types=(Blocked,PermissionError)):
            before=view()
            try:fn()
            except types:return view()==before
            return False
        def preview(b,selected,rev=0,unused=False):return p.preview(owner,tok,b,rev,selected,prior_unused=unused)
        joint=preview('portfolio',{'learning':1,'careerplan':1})
        checks['joint_deduplicated_shared_task']=joint['status']=='READY' and joint['body']['cash_cost']==90 and len(joint['body']['items'])==3
        checks['preview_has_no_write']=gen()==0 and not view()['state']['bundles']
        checks['confirmation_required']=blocked(lambda:p.commit(owner,tok,joint,False))
        checks['wrong_owner_token_rejected']=blocked(lambda:p.commit('ownerB',tok,joint,True))
        checks['wrong_token_rejected']=blocked(lambda:p.commit(owner,'invalid',joint,True))
        tampered=clone(joint);tampered['body']['cash_cost']=1
        checks['tampered_readback_rejected']=blocked(lambda:p.commit(owner,tok,tampered,True))
        for fault in ('before_state','after_state','after_audit'):
            checks['commit_rollback_'+fault]=blocked(lambda:p.commit(owner,tok,joint,True,_fault=fault),(InjectedFailure,))
        res=p.commit(owner,tok,joint,True);checks['joint_atomic_commit']=res['revision']==1 and view()['amounts']['cash_remaining']==10
        checks['replayed_offer_rejected']=blocked(lambda:p.commit(owner,tok,joint,True))
        checks['cross_bundle_shared_task_blocked']=preview('duplicate',{'learning':1})['reason']=='task_already_committed_in_another_bundle'
        checks['distinct_cash_shortfall']=preview('distinctb',{'distinctplan':1})['status']=='INFEASIBLE'
        checks['active_membership_edit_blocked']=blocked(lambda:p.edit(owner,tok,gen(),'plan',dict(pid='learning',expected_rev=1,options={'setup':'shared'},evidence='fictional'),True))
        checks['active_task_edit_blocked']=blocked(lambda:p.edit(owner,tok,gen(),'define',dict(ref='shared',expected_rev=1,account='cashA',calendar='calA',modes=[m(20,2)],predecessors=[],evidence='fictional'),True))
        checks['basis_retirement_blocked']=blocked(lambda:p.edit(owner,tok,gen(),'retire',dict(ref='cashA',evidence='fictional'),True))
        checks['replacement_without_unused_unknown']=preview('portfolio',{'learning':1},1)['status']=='UNKNOWN'
        replacement=preview('portfolio',{'learning':1},1,True)
        checks['unused_replacement_quote']=replacement['status']=='READY' and replacement['body']['cash_cost']==55
        checks['replacement_rollback_preserves_original']=blocked(lambda:p.commit(owner,tok,replacement,True,_fault='after_audit'),(InjectedFailure,))
        p.commit(owner,tok,replacement,True)
        checks['replacement_releases_only_explicit_unused']=view()['amounts']['cash_held']==55 and view()['state']['bundles']['portfolio']['rev']==2
        checks['original_forecast_retained']=view()['state']['bundles']['portfolio']['history'][0]['binding']['cash_cost']==90
        # Separate plans have a shared preparation dependency; cannot commit separately until actual verified.
        checks['shared_predecessor_in_other_bundle_blocks']=preview('careerB',{'careerplan':1})['reason']=='task_already_committed_in_another_bundle'
        other=preview('otherB',{'otherplan':1});p.commit(owner,tok,other,True)
        st=view()['state'];f=st['bundles']['portfolio']['items']['shared']['forecast'];learn=st['bundles']['portfolio']['items']['learn']['forecast']
        p.advance(owner,tok,gen(),f['end'],True)
        checks['elapsed_hold_visible']=any(x.startswith('ELAPSED_HELD:portfolio:shared') for x in view()['risks'])
        checks['elapsed_unused_release_rejected']=blocked(lambda:p.cancel(owner,tok,gen(),'portfolio',2,True,True))
        checks['elapsed_revision_unknown']=preview('portfolio',{'learning':1},2,True)['status']=='UNKNOWN'
        time={str(i):60 for i in range(f['start'],f['end'])}
        def settle_shared(*,amount=40,minutes=time,confirmed=True,fault=None):
            return p.settle(owner,tok,gen(),'portfolio',2,'shared',amount,minutes,f['start'],f['end'],['bank','TX1'],'obs1','fictional verified actual',confirmed,True,_fault=fault)
        checks['missing_actual_time_rejected']=blocked(lambda:settle_shared(minutes={}))
        checks['unconfirmed_actual_rejected']=blocked(lambda:settle_shared(confirmed=False))
        checks['actual_fault_rolls_back_all_dimensions']=blocked(lambda:settle_shared(fault='after_state'),(InjectedFailure,))
        settled=settle_shared(amount=85)
        a=view()['amounts'];checks['honest_overrun_recorded_without_erasing_other_holds']=a['cash_actual']==85 and a['cash_held']==35 and a['cash_remaining']==-20 and 'CASH_OVERCOMMITTED' in settled['risks']
        checks['new_commit_blocked_during_overrun']=preview('careerB',{'careerplan':1})['status']=='INFEASIBLE'
        checks['freeze_forecast_unchanged_after_actual']=p.feedback(owner,tok,'shared')['forecast']==f
        checks['actual_revision_type_strict']=blocked(lambda:p.correct(owner,tok,gen(),'shared',True,40,time,f['start'],f['end'],['bank','TX1'],'obs1','fictional',True))
        # Correct actual amount, preserve receipt and forecast; no duplicate re-occupation.
        def correction(amount,revision=1,receipt=['bank','TX1'],fault=None,minutes=time,start=f['start'],finish=f['end']):
            return p.correct(owner,tok,gen(),'shared',revision,amount,minutes,start,finish,receipt,'obs1','fictional corrected receipt',True,_fault=fault)
        checks['correction_cannot_change_economic_id']=blocked(lambda:correction(40,receipt=['bank','OTHER']))
        checks['correction_fault_rolls_back']=blocked(lambda:correction(40,fault='after_audit'),(InjectedFailure,))
        correction(40)
        checks['actual_correction_cash_delta_exact']=view()['amounts']['cash_remaining']==25 and p.feedback(owner,tok,'shared')['cash_error']==10
        checks['stale_actual_correction_rejected']=blocked(lambda:correction(30))
        # After actual predecessor the other bundle may schedule only its own task, if cash permits.
        checks['completed_predecessor_not_charged_twice_but_cash_still_insufficient']=preview('careerB',{'careerplan':1})['status']=='INFEASIBLE'
        correction(25,revision=2)
        career=preview('careerB',{'careerplan':1})
        checks['actual_predecessor_enables_cross_plan_remaining_only']=career['status']=='READY' and career['body']['cash_cost']==35 and set(career['body']['items'])=={'career'}
        p.commit(owner,tok,career,True)
        # Advance until learning task is complete; duplicate receipt must be rejected.
        if gen() and view()['state']['now']<learn['end']:p.advance(owner,tok,gen(),learn['end'],True)
        lm={str(i):60 for i in range(learn['start'],learn['end'])}
        def settle_learning(receipt,obs,amt=25):
            return p.settle(owner,tok,gen(),'portfolio',3,'learn',amt,lm,learn['start'],learn['end'],receipt,obs,'fictional',True,True)
        checks['duplicate_receipt_cross_task_rejected']=blocked(lambda:settle_learning(['bank','TX1'],'obs2'))
        checks['duplicate_observation_cross_task_rejected']=blocked(lambda:settle_learning(['bank','TX2'],'obs1'))
        settle_learning(['bank','TX2'],'obs2')
        checks['partial_bundle_then_closed']=view()['state']['bundles']['portfolio']['status']=='SETTLED'
        checks['completed_bundle_cannot_be_recommitted']=preview('portfolio',{'learning':1},4,True)['status']=='UNKNOWN'
        checks['all_done_new_request_no_commitment']=preview('newlearning',{'learning':1})['status']=='NO_NEW_COMMITMENT'
        checks['completed_task_revision_requires_reconciliation']=blocked(lambda:p.edit(owner,tok,gen(),'define',dict(ref='shared',expected_rev=1,account='cashA',calendar='calA',modes=[m(30,2)],predecessors=[],evidence='fictional'),True))
        # Correction of predecessor completion after a successor started: truthful observations
        # remain; the dependent completion is no longer a valid scheduling fact.
        now=view()['state']['now'];newfinish=learn['end']
        if newfinish<=now and newfinish>learn['start'] and newfinish>f['start']:
            correction(25,revision=3,finish=newfinish)
            checks['correction_invalidates_dependent_completion']=not p.feedback(owner,tok,'learn')['completion_valid'] and 'ACTUAL_DEPENDENCY_CONFLICT:learn' in view()['risks']
            checks['dependent_current_result_unknown']=preview('again',{'learning':1})['status']=='UNKNOWN'
            correction(25,revision=4,finish=f['end'])
            checks['chronology_reconciliation_restores_validity']=p.feedback(owner,tok,'learn')['completion_valid']
        # Persistence and full audit chain reopen.
        details['final_amounts']=view()['amounts'];details['feedback_shared']=p.feedback(owner,tok,'shared');details['feedback_learn']=p.feedback(owner,tok,'learn')
        details['event_count']=len(p.events(owner,tok))
        reopen=Portfolio(path);checks['reopen_state_matches']=reopen.view(owner,tok)==view()
        checks['audit_chain_consistent']=len(reopen.events(owner,tok))==gen()+1
        p.revoke(owner,tok,gen(),True)
        try:p.view(owner,tok);checks['revocation_blocks_reopened_reads']=False
        except PermissionError:checks['revocation_blocks_reopened_reads']=True
    out={'classification':'PUBLIC_SYNTHETIC_ATOMIC_PORTFOLIO_LIFECYCLE','passed':sum(checks.values()),'count':len(checks),'checks':checks,'details':details}
    print(json.dumps(out,ensure_ascii=False,indent=2));assert all(checks.values()),checks
if __name__=='__main__':main()
