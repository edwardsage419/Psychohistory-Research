"""Public fixture settlement reconciliation, no actual ledger mutation."""
from settlement_check import reconcile
from fixtures import base,receipt,ts,due
from copy import deepcopy
from pathlib import Path
import json
def frame():
    p=base()
    # No planned task has begun by new cutoff; all release at 23 10, extended calendar.
    p['through']=ts(23,15);p['available']=[[ts(23,10),ts(23,14)]]
    for q in p['tasks'].values():q['release']=ts(23,10);q['deadline']=ts(23,15)
    p['transfers'][0]['dispatch']=ts(22,11);p['transfers'][0]['arrival']=ts(22,12);p['transfers'][0]['kind']='COMMITTED_UNSETTLED_TRANSFER'
    p['receipts']=[receipt(ts(22,12),500)]
    return p
def obs():
    return {'as_of':ts(22,13),'scope':'COMPLETE_EXACT_SETTLEMENTS_ONLY','confirmed':True,
      'new_accounts':{'A':{'opening':7000,'reserve':0,'basis':'A_new','currency':'CNY'},'B':{'opening':3500,'reserve':0,'basis':'B_new','currency':'CNY'}},
      'events':[{'kind':'TRANSFER_PAIR_SETTLED','forecast':'transfer1','debit_receipt':'fixture:debit1','credit_receipt':'fixture:credit1','from':'B','to':'A','minor':2500,'debited_at':ts(22,11),'credited_at':ts(22,12)},
        {'kind':'EXTERNAL_RECEIPT_SETTLED','forecast':'earn1','receipt':'fixture:earn1','account':'A','minor':500,'actual_at':ts(22,12)}]}
def main():
    rows=[]
    def ctl(name,p,o,expected,prior=None):
        z=reconcile(p,o,[] if prior is None else prior);assert z['authority']=='NONE' and not z['ledger_write'] and not z['execution']
        ok=z['status']==expected
        if expected=='RECONCILIATION_PROPOSAL_ONLY':ok=ok and z['account_deltas']=={'A':3000,'B':-2500} and z['remove_pending_or_transfer_ids']==['earn1','transfer1'] and z['credits_not_replayed']
        rows.append(dict(id=name,expected=expected,status=z['status'],reason=z.get('reason'),match=ok,result=z))
    p=frame();o=obs();ctl('exact_pair_and_external_credit',p,o,'RECONCILIATION_PROPOSAL_ONLY')
    for name,mut in [
      ('wrong_actual_amount',lambda q:q['events'][0].update(minor=2499)),('missing_credit',lambda q:q['events'][0].pop('credit_receipt')),
      ('wrong_counterparty',lambda q:q['events'][0].update(to='B')),('same_time_unordered',lambda q:q['events'][0].update(credited_at=ts(22,11))),
      ('outside_cutoff',lambda q:q['events'][0].update(credited_at=ts(22,14))),('before_old_cutoff',lambda q:q['events'][0].update(debited_at=ts(22,10))),
      ('duplicate_receipt',lambda q:q['events'][1].update(receipt='fixture:credit1')),('duplicate_economic_identity',lambda q:q['events'].append(deepcopy(q['events'][1]))),
      ('double_credit_opening',lambda q:q['new_accounts']['A'].update(opening=9500)),('missing_source_debit',lambda q:q['new_accounts']['B'].update(opening=6000)),
      ('old_opening_basis',lambda q:q['new_accounts']['A'].update(basis='A_fixture_basis')),('same_new_basis',lambda q:q['new_accounts']['B'].update(basis='A_new')),
      ('confirmation_false',lambda q:q.update(confirmed=False)),('partial_scope',lambda q:q.update(scope='PARTIAL')),
      ('unknown_event',lambda q:q['events'][0].update(kind='PARTIAL_TRANSFER')),('foreign_currency',lambda q:q['new_accounts']['B'].update(currency='USD'))]:
        q=obs();mut(q);ctl(name,p,q,'UNKNOWN')
    ctl('prior_receipt_reused',p,o,'UNKNOWN',['fixture:debit1'])
    q=frame();q['due']=[due('A',1,ts(22,12))];ctl('elapsed_due_requires_reconciliation',q,o,'UNKNOWN')
    q=frame();q['tasks']['learn']['release']=ts(22,12);ctl('elapsed_task_requires_actual_scope',q,o,'UNKNOWN')
    q=frame();q['transfers'].append({'id':'other','from':'A','to':'B','minor':1,'dispatch':ts(22,12),'arrival':ts(22,13),'kind':'PROPOSED_TRANSFER'});ctl('other_elapsed_transfer_unknown',q,o,'UNKNOWN')
    out=dict(classification='PUBLIC_AUTHOR_SETTLEMENT_CONTRACT_CONTROLS',count=len(rows),matches=sum(r['match'] for r in rows),rows=rows)
    Path(__file__).with_name('settlement_results.json').write_text(json.dumps(out,ensure_ascii=False,indent=2))
    print(json.dumps({k:v for k,v in out.items() if k!='rows'},ensure_ascii=False,indent=2))
if __name__=='__main__':main()
