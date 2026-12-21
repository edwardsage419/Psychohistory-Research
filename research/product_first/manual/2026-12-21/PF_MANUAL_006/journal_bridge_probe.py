"""Actual PF5 temporary SQLite + native CG11 solver via PF6 identity contract."""
from canonical_journal_bridge import *
from identity_dependency_probe import seed,define,m,plan
from tempfile import TemporaryDirectory
from pathlib import Path
import json

def main():
    reg=seed();g={};details={}
    with TemporaryDirectory() as td:
        j=Journal(Path(td)/'journal.sqlite');owner=reg.owner;tok=j.grant(owner,True);day='2026-12-21'
        cash=j.create_pool(owner,tok,kind='cash',resource='cashA',unit='CNY',on=None,as_of=day,capacity=90,source='cashbasis',confirmed=True)
        days=[j.create_pool(owner,tok,kind='time',resource='calA',unit='min',on=(date.fromisoformat(day)+timedelta(days=i)).isoformat(),as_of=day,capacity=60,source=f'calbasis{i}',confirmed=True) for i in range(6)]
        def p(**kw):
            data=dict(reg=reg,journal=j,owner=owner,token=tok,selected={'learning':reg.plans['learning']['rev'],'careerplan':reg.plans['careerplan']['rev']},account='cashA',calendar='calA',cash_id=cash,days=days,as_of=day,block_minutes=60,bundle='jointPortfolio',confirmed_block_basis=True,confirmed_demand=True)
            return preview(**{**data,**kw})
        before=j.view(owner,tok)
        offer=p();g['joint_readonly_proposal']=offer['status']=='READ_ONLY_PROPOSAL'
        g['single_shared_cost']=offer['proposal']['allocation'][cash]==90
        g['four_exclusive_blocks']=sum(v==60 for k,v in offer['proposal']['allocation'].items() if k!=cash)==4
        g['no_raw_commit_offer']=offer['offer'] is None
        g['no_journal_mutation']=j.view(owner,tok)==before
        g['current_preview']=still_current(reg,j,owner,tok,offer)
        g['unconfirmed_block_basis_rejected']=p(confirmed_block_basis=False)['status']=='UNKNOWN'
        g['unconfirmed_demand_rejected']=p(confirmed_demand=False)['status']=='UNKNOWN'
        g['duplicate_pool_rejected']=p(days=[days[0]]*6)['status']=='UNKNOWN'
        g['misordered_date_rejected']=p(days=list(reversed(days)))['status']=='UNKNOWN'
        g['wrong_account_rejected']=p(account='cashB')['status']=='UNKNOWN'
        g['wrong_owner_rejected']=p(owner='ownerB')['status']=='UNKNOWN'
        # Independent pre-existing confirmed hypothetical resource hold in PF5.
        q=j.prepare(owner,tok,'existing',0,{days[0]:1},day)
        j.commit(owner,tok,q,True)
        g['journal_generation_invalidates_old']=not still_current(reg,j,owner,tok,offer)
        new=p();g['partially_held_day_is_conservatively_blocked']=new['status']=='READ_ONLY_PROPOSAL' and days[0] not in new['proposal']['allocation']
        q=j.prepare(owner,tok,'other',0,{cash:1},day);j.commit(owner,tok,q,True)
        g['joint_cash_shortfall']=p()['status']=='INFEASIBLE'
        j.release(owner,tok,'other',1,confirmed=True,no_actual_use=True)
        current=p();g['cash_release_restores_preview']=current['status']=='READ_ONLY_PROPOSAL'
        define(reg,'shared',[m(30,2)])
        g['registry_revision_invalidates_offer']=not still_current(reg,j,owner,tok,current)
        g['stale_dependency_blocks_quote']=p()['status']=='UNKNOWN'
        plan(reg,'learning',{'setup':'shared','study':'learn'});plan(reg,'careerplan',{'start':'shared','apply':'career'})
        g['reconfirmed_dependency_preview']=p()['status']=='READ_ONLY_PROPOSAL'
        # Proposal itself is read only; no new commitment or task journal entry.
        g['no_new_portfolio_hold']='jointPortfolio' not in j.view(owner,tok)['plans']
        details={'initial_cost_minor':offer['proposal']['allocation'][cash],'initial_allocated_minutes':sum(v for k,v in offer['proposal']['allocation'].items() if k!=cash),'calendar_fixed_slots_after_partial_hold':new['result']['binding']['problem']['fixed_slots'],'authority':'NONE','atomic_cross_store_commit':'UNIMPLEMENTED'}
        j.revoke(owner,tok,True);g['revoked_permission_blocks_preview']=p()['status']=='UNKNOWN'
    print(json.dumps({'classification':'RESEARCH_ONLY_ACTUAL_SQLITE_AND_NATIVE_SOLVER_READ_ONLY_BRIDGE','passed':sum(g.values()),'count':len(g),'checks':g,'details':details},ensure_ascii=False,indent=2));assert all(g.values()),g
if __name__=='__main__':main()
