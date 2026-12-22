"""Read-only exact settlement-to-new-opening reconciliation proposal.
Cannot establish bank truth or write actuals. No automatic conversion of pending forecasts.
Caller supplies fixture-only complete observation scope, matched economic identities and
independent new opening evidence. Partial transfers/fees/in-transit/other movements require
a fresh reconciliation route, not assumptions. Prior consumed receipt IDs must be known.
"""
from dated_accounts import compile_problem,clock,integer,key,need,digest,strict,Unknown
from copy import deepcopy

def reconcile(problem,observation,prior_consumed):
    base=dict(status='UNKNOWN',authority='NONE',ledger_write=False,execution=False,schedule_authorized=False,handoff_eligible=False)
    try:
        c=compile_problem(problem)
        strict(observation,('as_of','scope','confirmed','new_accounts','events'))
        need(observation['scope']=='COMPLETE_EXACT_SETTLEMENTS_ONLY' and observation['confirmed'] is True,'explicit_complete_observation_scope_required')
        old=clock(problem['as_of']);new=clock(observation['as_of']);need(old<new<=clock(problem['through']),'new_cutoff_outside_basis_window')
        need(isinstance(prior_consumed,list) and all(isinstance(x,str) and x for x in prior_consumed) and len(set(prior_consumed))==len(prior_consumed),'prior_receipt_identity_scope_required')
        seen=set(prior_consumed);used=set();pending={x['id']:x for x in problem['receipts']};transfers={x['id']:x for x in problem['transfers']}
        opening={a:q['opening'] for a,q in problem['accounts'].items()};deltas={a:0 for a in opening};removed=[];events=[]
        need(isinstance(observation['events'],list) and 1<=len(observation['events'])<=32,'actual_event_scope')
        def timestamp(x):
            t=clock(x);need(old<t<=new,'actual_outside_observation_window');return t
        def receipt(r):
            key(r);need(':' in r and all(r.split(':',1)) and r not in seen,'duplicate_or_unscoped_receipt');seen.add(r)
        for x in observation['events']:
            kind=x.get('kind')
            if kind=='EXTERNAL_RECEIPT_SETTLED':
                strict(x,('kind','forecast','receipt','account','minor','actual_at'))
                f=pending[x['forecast']];need(x['forecast'] not in used and x['account']==f['account'] and integer(x['minor'])==f['minor'],'receipt_identity_or_amount_mismatch')
                receipt(x['receipt']);at=timestamp(x['actual_at']);deltas[x['account']]+=x['minor'];events.append((at,x['account'],x['minor'],x['receipt']))
            elif kind=='TRANSFER_PAIR_SETTLED':
                strict(x,('kind','forecast','debit_receipt','credit_receipt','from','to','minor','debited_at','credited_at'))
                f=transfers[x['forecast']];need(x['forecast'] not in used and x['from']==f['from'] and x['to']==f['to'] and integer(x['minor'],1)==f['minor'],'transfer_identity_or_amount_mismatch')
                receipt(x['debit_receipt']);receipt(x['credit_receipt']);a=timestamp(x['debited_at']);b=timestamp(x['credited_at']);need(a<b,'actual_transfer_order_unknown')
                deltas[x['from']]-=x['minor'];deltas[x['to']]+=x['minor'];events.extend(((a,x['from'],-x['minor'],x['debit_receipt']),(b,x['to'],x['minor'],x['credit_receipt'])))
            else:raise Unknown('unsupported_partial_or_other_observation')
            removed.append(x['forecast']);used.add(x['forecast'])
        # Due/new task payments inside the elapsed window may have occurred. This bounded
        # proof cannot assert their absence: require explicit no in-window mandatory debit
        # and no task release before/equal cutoff (new plans not yet begun).
        need(all(clock(x['at'])>new for x in problem['due']),'elapsed_mandatory_debit_needs_reconciliation')
        need(all(clock(x['release'])>new and (x['pay_at']=='START' or clock(x['pay_at'])>new) for x in problem['tasks'].values()),'elapsed_task_needs_actual_scope')
        # Other unsettled transfer dispatch may have occurred within window; require reconciliation.
        need(all(x['id'] in used or clock(x['dispatch'])>new for x in problem['transfers']),'other_elapsed_transfer_needs_reconciliation')
        available=dict(opening)
        for t,a,d,r in sorted(events,key=lambda y:(y[0],y[2]>=0,y[1],y[3])):
            available[a]+=d;need(available[a]>=0,'observed_movements_need_additional_cash_evidence')
        supplied=observation['new_accounts'];need(isinstance(supplied,dict) and set(supplied)==set(opening),'new_account_scope_mismatch')
        old_basis={x['basis'] for x in problem['accounts'].values()};fresh=set()
        for a,q in supplied.items():
            strict(q,('opening','reserve','basis','currency'));need(q['currency']=='CNY' and q['reserve']==problem['accounts'][a]['reserve'],'currency_reserve_scope_mismatch')
            k=key(q['basis']);need(k not in old_basis and k not in fresh,'fresh_account_basis_required');fresh.add(k)
            need(integer(q['opening'])==opening[a]+deltas[a]==available[a],'new_opening_does_not_reconcile')
        # No actual write. No transformation of dated tasks or calendar to new window.
        return dict(base,status='RECONCILIATION_PROPOSAL_ONLY',old_problem_sha256=digest(problem),new_cutoff=observation['as_of'],
                    account_deltas=deltas,new_accounts=deepcopy(supplied),remove_pending_or_transfer_ids=sorted(removed),
                    consumed_receipts=sorted(seen),credits_not_replayed=True,
                    qualification='MATCHED_EXPLICIT_REPORTED_SETTLEMENTS_NOT_BANK_VERIFICATION',
                    required_next=['independent_receipt_verification','fresh_full_dated_basis','actual_identity_registry_and_separate_storage_authorization'])
    except (Unknown,ValueError,KeyError,TypeError,IndexError) as e:return dict(base,reason=str(e))
