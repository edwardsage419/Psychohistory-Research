"""Confirmed receipt equivalents, per-owner isolation and overrun time controls."""
from atomic_portfolio import *
from portfolio_probe import fixture,base
from identity_dependency_probe import bind,define,m,plan
from pathlib import Path
from tempfile import TemporaryDirectory

def main():
    g={};detail={}
    with TemporaryDirectory() as td:
        path=Path(td)/'private.sqlite';p,tok=fixture(path,opening=150);owner='ownerA'
        def view():return p.view(owner,tok)
        def gen():return view()['generation']
        def fail(fn,types=(Blocked,PermissionError)):
            before=view()
            try:fn()
            except types:return view()==before
            return False
        p.alias_receipt(owner,tok,gen(),['csv','row27'],['bank','TX1'],'fictional statement reconciliation',True)
        g['confirmed_alias_persists']=len(view()['state']['receipt_aliases'])==1
        g['alias_requires_confirmation']=fail(lambda:p.alias_receipt(owner,tok,gen(),['csv','row28'],['bank','TX2'],'fictional',False))
        g['alias_cannot_rebind']=fail(lambda:p.alias_receipt(owner,tok,gen(),['csv','row27'],['bank','TX2'],'fictional',True))
        g['root_cannot_be_moved']=fail(lambda:p.alias_receipt(owner,tok,gen(),['bank','TX1'],['bank','TX2'],'fictional',True))
        g['alias_fault_rollback']=fail(lambda:p.alias_receipt(owner,tok,gen(),['csv','row28'],['bank','TX2'],'fictional',True,_fault='after_audit'),(InjectedFailure,))
        q=p.preview(owner,tok,'a',0,{'learning':1})
        p.alias_receipt(owner,tok,gen(),['email','receipt27'],['csv','row27'],'fictional confirmed alias chain',True)
        g['alias_change_invalidates_readback']=fail(lambda:p.commit(owner,tok,q,True))
        g['alias_chain_flattened']=len(set(view()['state']['receipt_aliases'].values()))==1
        q=p.preview(owner,tok,'a',0,{'learning':1});p.commit(owner,tok,q,True)
        f=view()['state']['bundles']['a']['items']['shared']['forecast']
        p.advance(owner,tok,gen(),f['end'],True)
        actual={str(k):60 for k in range(f['start'],f['end'])}
        actual[str(f['start'])]=75
        p.settle(owner,tok,gen(),'a',1,'shared',35,actual,f['start'],f['end'],['csv','row27'],'o1','fictional actual',True,True)
        g['actual_time_overrun_recorded']=view()['amounts']['time_remaining'][f['start']]==-15 and 'TIME_OVERCOMMITTED' in view()['risks']
        g['overrun_blocks_new_commitment']=p.preview(owner,tok,'new',0,{'otherplan':1})['status']=='INFEASIBLE'
        # Actual source is the alternate identity; direct bank receipt is rejected on another task.
        l=view()['state']['bundles']['a']['items']['learn']['forecast']
        p.advance(owner,tok,gen(),l['end'],True)
        lm={str(k):55 for k in range(l['start'],l['end'])}
        def close(receipt):return p.settle(owner,tok,gen(),'a',2,'learn',25,lm,l['start'],l['end'],receipt,'o2','fictional',True,True)
        g['canonical_bank_duplicate_rejected']=fail(lambda:close(['bank','TX1']))
        g['other_confirmed_alias_duplicate_rejected']=fail(lambda:close(['email','receipt27']))
        close(['bank','TX2'])
        g['different_known_transaction_accepted']=view()['amounts']['cash_actual']==60 and len(view()['state']['receipts'])==2
        g['already_consumed_identity_cannot_silently_merge']=fail(lambda:p.alias_receipt(owner,tok,gen(),['bank','TX2'],['bank','TX1'],'fictional correction',True))
        actual[str(f['start'])]=60
        p.correct(owner,tok,gen(),'shared',1,35,actual,f['start'],f['end'],['csv','row27'],'o1','fictional correction',True)
        g['actual_time_correction_resolves_overrun']='TIME_OVERCOMMITTED' not in view()['risks'] and view()['amounts']['time_remaining'][f['start']]==0
        # Separate synthetic owner with same local IDs is independent, cannot use the other token.
        r=Registry('ownerB');bind(r,'cashA','account');bind(r,'calA','calendar');bind(r,'shared','task');define(r,'shared',[m(20)]);plan(r,'planB',{'task':'shared'})
        other=p.bootstrap(r,'cashA','calA','otherbasis',100,60,[60]*6,True)
        g['owners_separate_identity_spaces']=p.view('ownerB',other)['amounts']['cash_remaining']==100 and view()['amounts']['cash_actual']==60
        g['cross_owner_credential_rejected']=fail(lambda:p.view('ownerB',tok))
        before=view();o=p.preview('ownerB',other,'b',0,{'planB':1});p.commit('ownerB',other,o,True)
        g['other_owner_write_does_not_change_first']=view()==before
        g['other_owner_receipt_space_is_separate']=not p.view('ownerB',other)['state']['receipts']
        g['integrity_and_actual_source_preserved']=view()['state']['actuals']['shared']['receipt']==['csv','row27'] and len(p.events(owner,tok))==gen()+1
        detail={'owner_a_final_cash_actual':60,'owner_b_held':20,'actual_time_overrun_minutes':15,'source_aliases':view()['state']['receipt_aliases'],'authority':'NONE'}
    print(json.dumps({'classification':'SYNTHETIC_EXPLICIT_RECEIPT_EQUIVALENCE_AND_OWNER_SCOPE','passed':sum(g.values()),'count':len(g),'checks':g,'detail':detail},ensure_ascii=False,indent=2));assert all(g.values()),g
if __name__=='__main__':main()
