"""Temporary synthetic SQLite actual transactions; post-development regression controls."""
import json,tempfile,copy
from pathlib import Path
from shared_journal import Journal
D='2026-12-21';O='fictional-owner'
def denied(fn):
    try:fn();return False
    except (ValueError,PermissionError,KeyError):return True
def setup(path,cash=10000,minutes=60):
    j=Journal(path);t=j.grant(O,True)
    c=j.create_pool(O,t,kind='cash',resource='canonical-account-A',unit='CNY',on=None,as_of=D,capacity=cash,source='statement-1',confirmed=True)
    m=j.create_pool(O,t,kind='time',resource='canonical-calendar-A',unit='min',on=D,as_of=D,capacity=minutes,source='calendar-1',confirmed=True)
    return j,t,c,m
def main():
    g={};detail={}
    with tempfile.TemporaryDirectory() as tmp:
        j,t,c,m=setup(Path(tmp)/'j.sqlite')
        def view():return j.view(O,t)
        def prep(plan,rev,a,b,prior=False):return j.prepare(O,t,plan,rev,{c:a,m:b},D,prior_unused=prior)
        def commit(p,confirmed=True):return j.commit(O,t,p,confirmed)
        def remaining():return [view()['pools'][k]['remaining'] for k in (c,m)]
        g['canonical_pool_cannot_clone']=denied(lambda:j.create_pool(O,t,kind='cash',resource='canonical-account-A',unit='CNY',on=None,as_of=D,capacity=10000,source='statement-duplicate',confirmed=True))
        g['read_requires_owner_token']=denied(lambda:j.view(O,'foreign'))
        g['unconfirmed_pool_binding_rejected']=denied(lambda:j.create_pool(O,t,kind='cash',resource='account-B',unit='CNY',on=None,as_of=D,capacity=10000,source='s2',confirmed=False))
        p=prep('plan-A',0,6000,30)
        g['offer_readonly']=remaining()==[10000,60] and p['status']=='READY'
        g['commit_confirmation_required']=denied(lambda:commit(p,False))
        stale=prep('plan-B',0,3000,25)
        a=commit(p);g['first_atomic_allocation']=a['rev']==1 and remaining()==[4000,30]
        g['old_global_offer_invalidated']=denied(lambda:commit(stale))
        b=commit(prep('plan-B',0,3000,25));g['second_atomic_allocation']=b['rev']==1 and remaining()==[1000,5]
        g['no_cross_record_duplicate_holds']=prep('plan-C',0,8000,45)['status']=='INSUFFICIENT'
        old=view();bad=prep('plan-A',1,8000,35,True);g['bad_revision_rejected']=bad['status']=='INSUFFICIENT' and denied(lambda:commit(bad)) and view()==old
        g['revision_requires_unused_prior_confirmation']=denied(lambda:prep('plan-A',1,5000,20))
        new=prep('plan-A',1,5000,20,True);forged=copy.deepcopy(new);forged['alloc'][c]=1000
        g['tampered_offer_rejected']=denied(lambda:commit(forged))
        a2=commit(new);g['net_revision_replaces_old_allocation']=a2['rev']==2 and remaining()==[2000,15]
        g['stale_plan_revision_rejected']=denied(lambda:prep('plan-A',1,5000,20,True))
        g['unknown_actual_not_zero']=denied(lambda:j.settle(O,t,'plan-B',1,{c:{'amount':7000,'ref':'receipt-b'}},as_of=D,confirmed=True,closed=True))
        g['settlement_requires_closure']=denied(lambda:j.settle(O,t,'plan-B',1,{c:{'amount':7000,'ref':'receipt-b'},m:{'amount':40,'ref':'time-b'}},as_of=D,confirmed=True,closed=False))
        g['impossible_day_actual_rejected']=denied(lambda:j.settle(O,t,'plan-B',1,{c:{'amount':7000,'ref':'receipt-b'},m:{'amount':1441,'ref':'time-b'}},as_of=D,confirmed=True,closed=True))
        old=view()
        settled=j.settle(O,t,'plan-B',1,{c:{'amount':7000,'ref':'receipt-b'},m:{'amount':40,'ref':'time-b'}},as_of=D,confirmed=True,closed=True)
        detail['after_actual_overrun']={'forecast':settled['forecast'],'difference':settled['difference'],'cash_remaining':remaining()[0],'time_remaining':remaining()[1]}
        g['truthful_overrun_preserved']=remaining()==[-2000,0] and view()['pools'][c]['overcommitted'] and settled['difference']=={c:4000,m:15}
        g['other_commitment_preserved']=view()['plans']['plan-A']['status']=='ACTIVE' and view()['plans']['plan-A']['alloc']=={c:5000,m:20}
        g['overcommitted_pool_blocks_new_plan']=prep('plan-C',0,100,1)['status']=='INSUFFICIENT'
        j.correct_actual(O,t,c,'receipt-b',actual_rev=1,new_amount=4500,confirmed=True)
        j.correct_actual(O,t,m,'time-b',actual_rev=1,new_amount=30,confirmed=True)
        f=j.feedback(O,t,'plan-B');detail['corrected_feedback']=f
        g['actual_correction_recalculates_without_rewriting_forecast']=remaining()==[500,10] and f['forecast']=={c:3000,m:25} and f['difference']=={c:1500,m:5} and f['training_allowed'] is False
        g['stale_observation_correction_rejected']=denied(lambda:j.correct_actual(O,t,c,'receipt-b',actual_rev=1,new_amount=4000,confirmed=True))
        g['release_requires_confirmed_unused']=denied(lambda:j.release(O,t,'plan-A',2,confirmed=True,no_actual_use=False))
        j.release(O,t,'plan-A',2,confirmed=True,no_actual_use=True);g['release_only_unused_allocation']=remaining()==[5500,30]
        commit(prep('plan-C',0,2000,10));before=view()
        g['duplicate_actual_identity_atomic_rollback']=denied(lambda:j.settle(O,t,'plan-C',1,{m:{'amount':5,'ref':'time-c'},c:{'amount':1000,'ref':'receipt-b'}},as_of=D,confirmed=True,closed=True)) and view()==before
        # Successful retry with distinct exact economic identity proves first attempted actual row rolled back.
        q=j.settle(O,t,'plan-C',1,{m:{'amount':5,'ref':'time-c'},c:{'amount':1000,'ref':'receipt-c'}},as_of=D,confirmed=True,closed=True)
        g['clean_retry_after_atomic_rollback']=remaining()==[4500,25] and q['difference']=={c:-1000,m:-5}
        g['hypothetical_balance_update_rejected']=denied(lambda:j.refresh(O,t,c,basis=1,as_of=D,capacity=900000,source='prediction-not-actual',confirmed=True,actual_basis=False))
        j.refresh(O,t,c,basis=1,as_of=D,capacity=4000,source='statement-2',confirmed=True,actual_basis=True)
        g['new_balance_statement_controls_current_cash']=remaining()==[4000,25]
        g['old_balance_source_replay_rejected']=denied(lambda:j.refresh(O,t,c,basis=2,as_of=D,capacity=10000,source='statement-1',confirmed=True,actual_basis=True))
        g['correction_across_rebased_balance_requires_reconciliation']=denied(lambda:j.correct_actual(O,t,c,'receipt-b',actual_rev=2,new_amount=4000,confirmed=True))
        old=prep('next-plan',0,2000,10);j.refresh(O,t,c,basis=2,as_of=D,capacity=3000,source='statement-3',confirmed=True,actual_basis=True)
        g['balance_refresh_invalidates_old_offer']=denied(lambda:commit(old))
        # Current balance decreases below active commitments; no automatic cancellation.
        commit(prep('plan-D',0,2500,15));j.refresh(O,t,c,basis=3,as_of=D,capacity=2000,source='statement-4',confirmed=True,actual_basis=True)
        g['capacity_correction_preserves_overcommitted_holds']=remaining()==[-500,10] and view()['plans']['plan-D']['status']=='ACTIVE'
        a=commit(prep('plan-D',1,1800,12,True));g['revision_restores_feasible_net_holds']=remaining()==[200,13] and a['rev']==2
        other='fictional-owner-B';other_token=j.grant(other,True)
        g['other_owner_cannot_use_canonical_pool']=denied(lambda:j.prepare(other,other_token,'foreign',0,{c:1},D))
        g['other_owner_token_cannot_read_owner_A']=denied(lambda:j.view(O,other_token))
        # Candidate from old grant must not survive revoke/regrant.
        stale=prep('plan-E',0,100,10);j.revoke(O,t,True);g['revoked_owner_denied']=denied(lambda:j.view(O,t))
        t2=j.grant(O,True);g['old_offer_invalidated_by_regrant']=denied(lambda:j.commit(O,t2,stale,True))
        g['new_grant_preserves_records']=j.view(O,t2)['plans']['plan-D']['rev']==2
        detail['final_generation']=j.view(O,t2)['generation'];detail['final_events']=j.view(O,t2)['events']
    print(json.dumps({'classification':'SYNTHETIC_RESEARCH_SQLITE_JOURNAL_NOT_NATIVE_STORAGE','checks':g,'passed':sum(g.values()),'count':len(g),'details':detail},indent=2))
if __name__=='__main__':main()
