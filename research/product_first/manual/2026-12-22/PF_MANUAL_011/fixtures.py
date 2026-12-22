"""Public authored fixtures. Exact expected statuses fixed before tests."""
from copy import deepcopy
def ts(day,hour):return f'2026-12-{day:02d}T{hour:02d}:00+08:00'
def base():
    return {'as_of':ts(22,10),'through':ts(23,12),'step':60,'currency':'CNY','calendar':'calendarA',
      'accounts':{'A':{'opening':4000,'reserve':0,'basis':'A_fixture_basis','currency':'CNY'},
                  'B':{'opening':6000,'reserve':0,'basis':'B_fixture_basis','currency':'CNY'}},
      'available':[[ts(22,10),ts(22,12)],[ts(23,10),ts(23,12)]],'occupied':[],'holds':[],'due':[],'receipts':[],
      'transfers':[{'id':'transfer1','from':'B','to':'A','minor':2500,'dispatch':ts(22,12),'arrival':ts(23,10),'kind':'PROPOSED_TRANSFER'}],
      'tasks':{'prep':{'account':'A','minor':2500,'minutes':120,'release':ts(22,10),'deadline':ts(23,12),'pay_at':'START','scope':'NEW_UNCOMMITTED_TASK'},
               'learn':{'account':'A','minor':4000,'minutes':60,'release':ts(22,10),'deadline':ts(23,12),'pay_at':'START','scope':'NEW_UNCOMMITTED_TASK'},
               'career':{'account':'B','minor':3500,'minutes':60,'release':ts(22,10),'deadline':ts(23,12),'pay_at':'START','scope':'NEW_UNCOMMITTED_TASK'}},
      'dependencies':[['learn','prep'],['career','prep']]}
def receipt(at=ts(23,9),minor=2500):
    return {'id':'earn1','account':'A','minor':minor,'at':at,'kind':'PENDING_EXTERNAL_RECEIPT'}
def hold(a='A',minor=1,id='hold1'):
    return {'id':id,'account':a,'minor':minor,'scope':'UNREFLECTED_EXISTING_HOLD'}
def due(a='A',minor=1,at=ts(23,11),id='due1'):
    return {'id':id,'account':a,'minor':minor,'at':at,'scope':'UNHELD_MANDATORY_DEBIT'}
def cases():
    rows=[]
    def add(name,p,base='INFEASIBLE',conditional='INFEASIBLE'):rows.append({'id':name,'problem':p,'expected':[base,conditional]})
    p=base();add('transfer_arrives_before_later_payment',p,conditional='FEASIBLE')
    p=base();p['transfers'][0]['arrival']=ts(23,11);add('transfer_arrives_too_late_same_slot',p)
    p=base();p['transfers'][0]['arrival']=ts(23,12);add('transfer_outside_horizon',p)
    p=base();p['transfers'][0]['arrival']=None;add('unknown_transfer_arrival',p,conditional='UNKNOWN')
    p=base();p['transfers']=[];add('pooled_balance_not_account_liquidity',p)
    p=base();p['accounts']['A']['opening']=6500;p['accounts']['B']['opening']=3500;p['transfers']=[];add('direct_account_balance',p,'FEASIBLE','FEASIBLE')
    p=base();p['accounts']['A']['opening']=6500;p['accounts']['B']['opening']=3500;add('unnecessary_transfer_starves_B',p,'FEASIBLE','INFEASIBLE')
    p=base();p['holds']=[hold()];add('additional_cash_hold_blocks',p)
    p=base();p['due']=[due()];add('mandatory_later_debit_blocks',p)
    p=base();p['accounts']['A']['reserve']=1;add('per_account_reserve_floor',p)
    p=base();p['occupied']=[[ts(23,10),ts(23,11)]];add('date_specific_time_conflict',p)
    p=base();p['available']+=[[ts(22,10),ts(22,11)],[ts(23,10),ts(23,12)]];add('overlapping_availability_union',p,conditional='FEASIBLE')
    p=base();p['tasks']['learn']['pay_at']=ts(23,10);add('fixed_payment_tied_to_arrival',p)
    p=base();p['tasks']['learn']['pay_at']=ts(22,11);add('payment_precedes_arrival',p)
    p=base();p['transfers'][0]['kind']='COMMITTED_UNSETTLED_TRANSFER';add('committed_outgoing_once_at_cutoff',p,conditional='FEASIBLE')
    p=base();p['transfers'][0]['kind']='COMMITTED_UNSETTLED_TRANSFER';p['transfers'][0]['arrival']=None;add('committed_unknown_arrival_hold',p,conditional='UNKNOWN')
    p=base();p['transfers']=[];p['receipts']=[receipt()];add('external_pending_never_base_cash',p,conditional='FEASIBLE')
    p=base();p['transfers']=[];p['receipts']=[receipt(None)];add('external_pending_unknown_arrival',p,conditional='UNKNOWN')
    p=base();p['transfers']=[];p['receipts']=[receipt(ts(23,12))];add('external_receipt_after_horizon',p)
    p=base();p['transfers']=[];p['accounts']['A']['opening']=6500;p['accounts']['B']['opening']=3500;p['receipts']=[receipt(None)];add('base_success_despite_unknown_credit',p,'FEASIBLE','UNKNOWN')
    p=base();p['accounts']['A']['opening']=0;p['transfers'][0]['dispatch']=ts(22,10);p['transfers'][0]['arrival']=ts(22,11);add('initial_prep_cannot_use_future_arrival',p)
    p=base();p['transfers'][0]['from']='A';p['transfers'][0]['to']='A';add('self_transfer',p,'UNKNOWN','UNKNOWN')
    p=base();p['transfers'][0]['arrival']=p['transfers'][0]['dispatch'];add('zero_transit_time_unknown_order',p,'UNKNOWN','UNKNOWN')
    p=base();p['accounts']['B']['currency']='USD';add('mixed_currency',p,'UNKNOWN','UNKNOWN')
    p=base();p['accounts']['B']['basis']=p['accounts']['A']['basis'];add('ambiguous_account_basis',p,'UNKNOWN','UNKNOWN')
    p=base();p['holds']=[hold(id='same')];p['due']=[due(id='same')];add('duplicate_held_due_event',p,'UNKNOWN','UNKNOWN')
    p=base();p['receipts']=[receipt()];p['receipts'][0]['id']='transfer1';add('duplicate_transfer_receipt',p,'UNKNOWN','UNKNOWN')
    p=base();p['receipts']=[receipt()];p['receipts'][0]['kind']='ALREADY_SETTLED';add('already_reflected_receipt_refused',p,'UNKNOWN','UNKNOWN')
    p=base();p['holds']=[hold(minor=-1)];add('negative_hold',p,'UNKNOWN','UNKNOWN')
    p=base();p['dependencies'].append(['prep','learn']);add('dependency_cycle',p,'UNKNOWN','UNKNOWN')
    p=base();p['tasks']['learn']['minutes']=65;add('non_grid_duration',p,'UNKNOWN','UNKNOWN')
    p=base();p['available'][0][0]='2026-12-22T10:00';add('missing_offset',p,'UNKNOWN','UNKNOWN')
    p=base();p['available'][0][0]='2026-12-22T10:30+08:00';add('off_grid_window',p,'UNKNOWN','UNKNOWN')
    p=base();p['available']=None;add('unknown_calendar_not_empty',p,'UNKNOWN','UNKNOWN')
    p=base();p['available']=[];add('explicit_empty_calendar',p)
    p=base();p['tasks']['learn']['account']='C';add('unknown_payment_account',p,'UNKNOWN','UNKNOWN')
    p=base();p['tasks']['learn']['scope']='ALREADY_COMMITTED';add('already_committed_task_scope',p,'UNKNOWN','UNKNOWN')
    p=base();p['tasks']['learn']['pay_at']=ts(23,11);p['tasks']['learn']['deadline']=ts(23,11);add('payment_after_task_window',p)
    p=base();p['tasks']['prep']['minor']=0;p['accounts']['A']['opening']=4000;p['accounts']['B']['opening']=3500;p['transfers']=[];add('zero_cost_task',p,'FEASIBLE','FEASIBLE')
    p=base();p['tasks']['prep']['release']=ts(22,23);p['available']=[[ts(22,23),ts(23,1)],[ts(23,10),ts(23,12)]];add('explicit_contiguous_cross_midnight',p,conditional='FEASIBLE')
    # Post-first-run targeted transfer-chain controls, frozen before second run.
    p=base();p['accounts']['B']['opening']=0;p['accounts']['C']={'opening':6000,'reserve':0,'basis':'C_fixture_basis','currency':'CNY'}
    p['transfers'].append({'id':'chain1','from':'C','to':'B','minor':6000,'dispatch':ts(22,10),'arrival':ts(22,11),'kind':'PROPOSED_TRANSFER'})
    add('three_account_chain_arrives_before_dispatch',p,conditional='FEASIBLE')
    q=deepcopy(p);q['transfers'][0]['dispatch']=ts(22,11);add('chain_same_instant_credit_not_spendable',q)
    q=deepcopy(p);q['accounts']['C']['reserve']=1;add('chain_source_reserve',q)
    q=deepcopy(p);q['transfers'][1]['minor']=5999;add('chain_one_minor_short',q)
    q=deepcopy(p);q['transfers'].append({'id':'chain2','from':'B','to':'C','minor':1,'dispatch':ts(22,12),'arrival':ts(23,9),'kind':'PROPOSED_TRANSFER'});add('two_outgoing_source_shared',q)
    q=deepcopy(p);q['transfers'][1]['arrival']=ts(22,12);q['transfers'][0]['dispatch']=ts(22,12);add('chain_tied_receipt_before_debit_refused',q)
    p=base();p['transfers']=[];p['receipts']=[receipt(ts(23,9),2499)];add('partial_external_receipt_one_minor_short',p)
    p=base();p['transfers']=[];p['receipts']=[receipt(ts(23,9),2500)];p['due']=[due('B',1)];add('pending_receipt_B_has_existing_headroom',p,conditional='FEASIBLE')
    q=deepcopy(p);q['accounts']['B']['opening']=3500;add('pending_receipt_cannot_cover_other_account',q)
    return rows
