"""Read-only composition with PF5 shared journal. No commit authority.
One exclusive contiguous block per civil day; existing time holds block whole day.
Fresh joint portfolio only, no prior bundle replacement. Owner confirms all demand
is new, or completed demand already reflected; no reliance on daily minutes alone.
"""
from datetime import date,timedelta
from canonical_plan import need,integer,digest,evaluate,verify_current,Blocked
from shared_journal import Journal

def preview(reg,journal,owner,token,selected,account,calendar,cash_id,days,as_of,block_minutes,bundle,*,confirmed_block_basis,confirmed_demand):
    try:
        need(owner==reg.owner,'owner_mismatch');need(confirmed_block_basis is True and confirmed_demand is True,'explicit_block_and_demand_basis_required')
        integer(block_minutes,1,1440);need(isinstance(days,list) and 1<=len(days)<=12 and len(set(days))==len(days),'unique_day_pool_binding_required')
        v=journal.view(owner,token);pools=v['pools'];need(bundle not in v['plans'],'existing_bundle_requires_usage_reconciliation')
        need(cash_id in pools,'unknown_cash_pool');cash=pools[cash_id]
        need(cash['kind']=='cash' and cash['unit']=='CNY' and cash['resource']==account and cash['as_of']==as_of,'cash_identity_or_basis_mismatch')
        need(cash['remaining']>=0,'cash_overcommitted')
        fixed=[];basis=[(cash_id,cash['basis'],cash['source'])]
        start=date.fromisoformat(as_of)
        for i,pid in enumerate(days):
            need(pid in pools,'unknown_calendar_pool');p=pools[pid]
            need(p['kind']=='time' and p['unit']=='min' and p['resource']==calendar and p['as_of']==as_of and p['day']==(start+timedelta(days=i)).isoformat(),'calendar_identity_or_basis_mismatch')
            basis.append((pid,p['basis'],p['source']))
            if p['held'] or p['remaining']<block_minutes:fixed.append((i,i+1))
        basis_ref=digest({'as_of':as_of,'account':account,'calendar':calendar,'block_minutes':block_minutes,'pools':basis})
        result=evaluate(reg,selected,account,calendar,len(days),cash['remaining'],fixed,basis_ref=basis_ref,scope='NEW_UNRESERVED_OR_RECONCILED_BUNDLE')
        out={'status':result['status'],'result':result,'journal_generation':v['generation'],'offer':None,'authority':'NONE','execution':False,'basis_ref':basis_ref}
        if result['status']!='FEASIBLE':return out
        alloc={}
        if result['cost']:alloc[cash_id]=result['cost']
        for placement in result['placements']:
            for slot in range(placement['start'],placement['end']):
                need(days[slot] not in alloc,'duplicate_slot_witness');alloc[days[slot]]=block_minutes
        if not alloc:return {**out,'status':'NO_NEW_ALLOCATION'}
        offer=journal.prepare(owner,token,bundle,0,alloc,as_of)
        if offer['generation']!=v['generation'] or offer['status']!='READY' or not verify_current(reg,result):
            return {**out,'status':'STALE_OR_INSUFFICIENT'}
        # Deliberately do not expose raw commit-ready offer. This prototype has
        # no atomic identity+resource commit or cross-bundle task membership ledger.
        return {**out,'proposal':{'allocation':alloc,'resource_offer_sha256':offer['offer_sha256'],'bundle':bundle},'status':'READ_ONLY_PROPOSAL'}
    except (Blocked,ValueError,PermissionError,KeyError) as e:
        return {'status':'UNKNOWN','reason':str(e),'authority':'NONE','execution':False,'offer':None}

def still_current(reg,journal,owner,token,proposal):
    """Informational, not atomic; cannot authorize commit."""
    try:
        return (proposal['status']=='READ_ONLY_PROPOSAL' and verify_current(reg,proposal['result'])
                and journal.view(owner,token)['generation']==proposal['journal_generation'])
    except (PermissionError,ValueError,KeyError):return False
