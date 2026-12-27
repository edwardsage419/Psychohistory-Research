"""PF22 exact, user-reported split transfer legs and installments of known mandatory debt.
Only integer same-currency amounts. No settlement authority, fees, interest or inferred credits.
"""
from overdue import *
DISPATCH22='TRANSFER_DISPATCH22'
ARRIVE22='TRANSFER_ARRIVE22'
RETURN22='TRANSFER_RETURN22'
INSTALL22='PAY_DEBT_INSTALLMENT22'
LATE22='CONFIRM_DEBT_REMAINDER_OVERDUE22'
TRANSFER_SCOPE22='CONFIRMED_ACTUAL_TRANSFER_LEG_SAME_PRINCIPAL'
INSTALL_SCOPE22='CONFIRMED_ACTUAL_PAYMENT_OF_KNOWN_DEBT'
LATE_SCOPE22='CONFIRMED_UNPAID_REMAINING_MANDATORY_DEBT'
SPECIAL22={DISPATCH22,ARRIVE22,RETURN22,INSTALL22,LATE22}
def source_rows(b,cat):return {v['id']:v for v in b[cat]}

def overdue_anchor(p,ref):
    found=[r for r in p.get('external19',{}).get('overdue21',[]) if r['body']['event']['ref']==ref]
    need(len(found)<=1,'duplicate_legacy_overdue_anchor')
    if not found:return None
    r=found[0];b=r['body'];e=b['event'];due=b['original_due']
    need(r['digest']==hashval(b) and e['scope']==OVERDUE_SCOPE and due['id']==ref and due['account']==e['account'] and due['minor']==e['minor'] and clock(due['at'])<=clock(b['effective_cutoff'])<=clock(b['recorded_at']) and clock(e['as_of'])==clock(b['effective_cutoff']),'legacy_overdue_anchor_invalid')
    need(any(due in x['due'] for x in p['basis_history']),'legacy_overdue_original_source_missing')
    need(b['hold']==dict(id=ref,account=due['account'],minor=due['minor'],scope='UNREFLECTED_EXISTING_HOLD'),'legacy_overdue_original_hold')
    return b

def event_time(e):
    return clock(e['as_of'] if e['kind']==LATE22 else e['at'])

def receipt_of(e):
    return e.get('debit_receipt') if e['kind']==DISPATCH22 else e.get('credit_receipt') if e['kind'] in (ARRIVE22,RETURN22) else e.get('receipt')

def movement_of(e):
    k=e['kind']
    if k==LATE22:return None
    if k==DISPATCH22:a,delta=e['from'],-e['minor']
    elif k==ARRIVE22:a,delta=e['to'],e['minor']
    elif k==RETURN22:a,delta=e['from'],e['minor']
    else:a,delta=e['account'],-e['minor']
    return event_time(e),a,delta,receipt_of(e)

def transition22(p,states,e,old,cut,recorded,*,within_ref=False):
    """Deterministic one-event transition; used for write and replay. Does not modify inputs."""
    need(isinstance(e,dict),'flow_event_fields');kind=e['kind'];ref=label(e['ref']);label(e['evidence'])
    t=event_time(e);need(clock(old['as_of'])<t<=cut<=recorded,'flow_effective_time_outside_report')
    integer(e['minor'],1)
    prior=states.get(ref)
    if kind in (DISPATCH22,ARRIVE22,RETURN22):
        key='debit_receipt' if kind==DISPATCH22 else 'credit_receipt'
        exact(e,'kind ref '+key+' from to minor at scope evidence')
        need(e['scope']==TRANSFER_SCOPE22,'explicit_actual_transfer_leg_required');econ(e[key])
        need(e['from']!=e['to'] and e['from'] in old['accounts'] and e['to'] in old['accounts'],'transfer_account_identity')
        if kind==DISPATCH22:
            source=source_rows(old,'transfers').get(ref)
            need(prior is None and source and all(e[k]==source[k] for k in ('from','to','minor')),'dispatch_original_identity_or_amount')
            return dict(type='TRANSFER',original=deepcopy(source),state='IN_TRANSIT',dispatch_at=utcstamp(t),debit_receipt=e[key],resolved_at=None,credit_receipt=None)
        need(prior and prior['type']=='TRANSFER' and prior['state']=='IN_TRANSIT','arrival_or_return_requires_pending_dispatch')
        source=prior['original']
        need(all(e[k]==source[k] for k in ('from','to','minor')) and t>clock(prior['dispatch_at']),'transfer_principal_or_order_mismatch')
        need(within_ref or ref not in source_rows(old,'transfers'),'dispatched_transfer_must_not_be_reserved_twice')
        return dict(prior,state='ARRIVED' if kind==ARRIVE22 else 'RETURNED',resolved_at=utcstamp(t),credit_receipt=e[key])
    need(kind in (INSTALL22,LATE22,'PAY_DUE','PAY_HOLD'),'unknown_flow_kind')
    if kind==LATE22:
        exact(e,'kind ref account minor as_of scope evidence');need(e['scope']==LATE_SCOPE22 and t==cut,'explicit_overdue_remainder_confirmation')
    else:
        exact(e,'kind ref account minor at receipt scope evidence');econ(e['receipt'])
        need(e['scope']==(INSTALL_SCOPE22 if kind==INSTALL22 else EXT_SCOPE),'explicit_installment_scope')
    if prior is None:
        due=source_rows(old,'due').get(ref);hold=source_rows(old,'holds').get(ref)
        need(kind in (INSTALL22,LATE22),'legacy_settlement_requires_tracked_debt')
        if due:
            # First tracked installment uses a still full original obligation. Prior PF22 installments are replayed below.
            need(not hold,'duplicate_debt_basis_category')
            state=dict(type='DEBT',original_due=deepcopy(due),origin='KNOWN_DUE',remaining=due['minor'],paid=0,mode='DUE',overdue_at=None,payments=[])
        else:
            legacy=overdue_anchor(p,ref)
            need(hold and legacy and hold==legacy['hold'],'installment_requires_known_due_or_legacy_overdue')
            state=dict(type='DEBT',original_due=deepcopy(legacy['original_due']),origin='PF21_OVERDUE',remaining=hold['minor'],paid=0,mode='OVERDUE',overdue_at=legacy['effective_cutoff'],payments=[])
    else:
        need(prior['type']=='DEBT' and prior['remaining']>0,'debt_already_settled_or_wrong_type')
        state=deepcopy(prior)
        if not within_ref:
            cat='due' if state['mode']=='DUE' else 'holds';row=source_rows(old,cat).get(ref)
            need(row and row['minor']==state['remaining'] and row['account']==state['original_due']['account'],'debt_old_basis_remaining_mismatch')
    need(e['account']==state['original_due']['account'],'debt_account_mismatch')
    if kind==LATE22:
        need(state['mode']=='DUE' and state['remaining']==e['minor'] and clock(state['original_due']['at'])<=cut,'overdue_exact_remaining_and_due_time')
        state.update(mode='OVERDUE',overdue_at=utcstamp(t));return state
    if kind in ('PAY_DUE','PAY_HOLD'):
        need((state['mode']=='DUE' if kind=='PAY_DUE' else state['mode']=='OVERDUE') and e['minor']==state['remaining'],'legacy_full_payment_must_match_remainder')
    need(e['minor']<=state['remaining'],'debt_payment_exceeds_remaining')
    state['remaining']-=e['minor'];state['paid']+=e['minor'];state['payments'].append(dict(receipt=e['receipt'],minor=e['minor'],at=utcstamp(t)))
    if state['remaining']==0:state['mode']='SETTLED'
    return state

def replay_flows22(p,*,verify_current=True,verify_window=True):
    states={};chain=p.get('flows22',[]);prior='GENESIS';seen_receipts=set();seen_windows=set();hist={hashval(x):x for x in p['basis_history']}
    logs=p.get('external19',{}).get('receipts',{});windows=p.get('segment_log',{}).get('windows',[])
    log_by_basis={}
    for w in windows:
        if 'external' in w and 'old_basis_hash' in w:log_by_basis.setdefault(w['old_basis_hash'],[]).append(w)
    last_cut=None;last_record=None;last_event=None;last_basis=None
    for row in chain:
        b=row['body'];e=b['event'];ref=e['ref'];old=hist.get(b['old_basis_hash']);cut=clock(b['effective_cutoff']);rec=clock(b['recorded_at'])
        need(row['digest']==hashval(b) and b['prior']==prior and old is not None,'flow_chain_integrity')
        need(last_cut is None or cut>=last_cut and rec>=last_record,'flow_observation_order')
        t=event_time(e)
        need(last_basis!=b['old_basis_hash'] or (t,e['kind']==LATE22,ref,receipt_of(e) or '')>=last_event,'flow_event_order')
        key=(b['old_basis_hash'],ref);within=key in seen_windows;seen_windows.add(key)
        after=transition22(p,states,e,old,cut,rec,within_ref=within)
        need(after==b['after_state'],'flow_replay_state_mismatch')
        if verify_window:
            matching=[w for w in log_by_basis.get(b['old_basis_hash'],[]) if e in w['external'] and w.get('basis_hash') in hist and clock(hist[w['basis_hash']]['as_of'])==cut]
            need(len(matching)==1,'flow_window_provenance_missing_or_duplicate')
        rid=receipt_of(e)
        if rid:
            need(rid not in seen_receipts and logs.get(rid)==e,'flow_receipt_binding')
            seen_receipts.add(rid)
        states[ref]=after;prior=row['digest'];last_cut=cut;last_record=rec;last_basis=b['old_basis_hash'];last_event=(t,e['kind']==LATE22,ref,rid or '')
    if verify_window:
        # Every newly typed event stored in an external window has exactly one chain row.
        tagged=[(w['old_basis_hash'],e) for w in windows if 'external' in w and 'old_basis_hash' in w for e in w['external'] if e['kind'] in SPECIAL22]
        actual=[(r['body']['old_basis_hash'],r['body']['event']) for r in chain if r['body']['event']['kind'] in SPECIAL22]
        need(len(tagged)==len(actual) and sorted(map(hashval,tagged))==sorted(map(hashval,actual)),'flow_window_chain_coverage')
    if verify_current:
        old=p['basis'];dues=source_rows(old,'due');holds=source_rows(old,'holds');transfers=source_rows(old,'transfers');pending=source_rows(old,'receipts')
        for ref,state in states.items():
            if state['type']=='TRANSFER':
                need(ref not in transfers and ref not in pending and ref not in holds and ref not in dues,'dispatched_transfer_not_reintroduced')
            else:
                due=state['original_due'];remaining=state['remaining'];need(state['paid']+remaining==due['minor'],'debt_principal_conservation')
                if state['mode']=='DUE':
                    need(ref not in holds and dues.get(ref)==dict(due,minor=remaining) and remaining>0,'due_remainder_basis_integrity')
                elif state['mode']=='OVERDUE':
                    need(ref not in dues and holds.get(ref)==dict(id=ref,account=due['account'],minor=remaining,scope='UNREFLECTED_EXISTING_HOLD') and remaining>0,'overdue_remainder_basis_integrity')
                else:need(remaining==0 and ref not in dues and ref not in holds,'paid_debt_must_be_absent')
    return states,prior

def overdue_status22(p):
    states,_=replay_flows22(p)
    # Legacy PF21 items that have not entered installment protocol retain their original validator.
    migrated={ref for ref,v in states.items() if v['type']=='DEBT' and v['origin']=='PF21_OVERDUE'}
    if migrated:
        copy=deepcopy(p);copy['external19']['overdue21']=[r for r in copy['external19'].get('overdue21',[]) if r['body']['event']['ref'] not in migrated];result=overdue_status(copy)
    else:result=overdue_status(p)
    for ref,v in sorted(states.items()):
        if v['type']!='DEBT' or v['overdue_at'] is None:continue
        summary=dict(id=ref,account=v['original_due']['account'],minor=v['remaining'],original_minor=v['original_due']['minor'],paid=v['paid'],original_due=v['original_due']['at'],reported_unpaid_as_of=v['overdue_at'])
        if v['remaining']:result['active'].append(dict(**summary,status='OVERDUE_REPORTED_UNPAID'))
        else:result['resolved'].append(dict(**summary,status='SETTLED_REPORTED_ONLY',paid_at=v['payments'][-1]['at'],receipt=v['payments'][-1]['receipt']))
    result['new_commitments_blocked']=bool(result['active'])
    return result

def flow_view22(p):
    st,head=replay_flows22(p);transfers=[];debts=[]
    for ref,v in sorted(st.items()):
        row=dict(id=ref,**deepcopy(v))
        if v['type']=='TRANSFER':
            expected=v['original']['arrival']
            row.update(available_minor=0 if v['state']=='IN_TRANSIT' else None,principal_in_transit=v['original']['minor'] if v['state']=='IN_TRANSIT' else 0,
                expected_arrival=expected,expected_arrival_elapsed=bool(v['state']=='IN_TRANSIT' and expected is not None and clock(expected)<=clock(p['basis']['as_of'])))
            transfers.append(row)
        else:debts.append(row)
    in_transit=sum(v['principal_in_transit'] for v in transfers);liquid=sum(v['opening'] for v in p['basis']['accounts'].values())
    return dict(transfers=transfers,debts=debts,in_transit_minor=in_transit,in_transit_available_minor=0,
        reported_account_total_minor=liquid,reported_account_plus_in_transit_minor=liquid+in_transit,
        outstanding_tracked_debt_minor=sum(v['remaining'] for v in debts),chain_head=head,qualification='REPORTED_TRACKED_ACCOUNTS_ONLY_NOT_SPENDABLE_TOTAL_OR_NET_WORTH')

def external_apply22(s,old,before,after,cash_events,settled,events,recorded_at):
    need(isinstance(events,list) and len(events)<=MAX_EXTERNAL,'external_event_limit')
    p=port(s)
    # Validate previous snapshot and history before processing new event receipts, which task kernel may already have staged.
    states,prior=replay_flows22(p);log=ext_rows(p);l=log_init(p)
    special=[];ordinary=[];typed_refs={e.get('ref') for e in events if isinstance(e,dict) and e.get('kind') in SPECIAL22}
    for e in events:
        need(isinstance(e,dict),'external_event_fields');kind=e.get('kind');ref=e.get('ref')
        if kind in SPECIAL22 or kind in ('PAY_DUE','PAY_HOLD') and ref in states:
            special.append(e)
        else:
            need(ref not in typed_refs and ref not in states,'legacy_and_new_flow_identity_cannot_mix');ordinary.append(e)
    if not special:return external_apply21(s,old,before,after,cash_events,settled,ordinary,recorded_at)
    used=set(log['receipts'])|set(l['payments'])|set(l['refunds'])|historical_external(p)|set(registry(p)['receipts'])
    officially=deepcopy(old);seen=set()
    # Sequence by actual time; late-state declaration comes after all actual debits at cutoff.
    for e in sorted(special,key=lambda v:(event_time(v),v['kind']==LATE22,v['ref'],receipt_of(v) or '')):
        ref=e['ref'];kind=e['kind'];rid=receipt_of(e)
        # Task/source IDs and all known receipts share one economic namespace.
        if rid:
            econ(rid);need(rid not in used,'external_receipt_identity_reused');used.add(rid)
        nextstate=transition22(p,states,e,old,after,recorded_at,within_ref=ref in seen);seen.add(ref)
        if kind==DISPATCH22:officially['transfers']=[v for v in officially['transfers'] if v['id']!=ref]
        elif nextstate['type']=='DEBT':
            officially['due']=[v for v in officially['due'] if v['id']!=ref];officially['holds']=[v for v in officially['holds'] if v['id']!=ref]
            if nextstate['mode']=='DUE':officially['due'].append(dict(nextstate['original_due'],minor=nextstate['remaining']))
            elif nextstate['mode']=='OVERDUE':officially['holds'].append(dict(id=ref,account=nextstate['original_due']['account'],minor=nextstate['remaining'],scope='UNREFLECTED_EXISTING_HOLD'))
        states[ref]=nextstate
        cash=movement_of(e)
        if cash:cash_events.append(cash);log['receipts'][rid]=deepcopy(e)
        body=dict(prior=prior,old_basis_hash=hashval(old),effective_cutoff=utcstamp(after),recorded_at=utcstamp(recorded_at),event=deepcopy(e),after_state=deepcopy(nextstate))
        row=dict(body=body,digest=hashval(body));p.setdefault('flows22',[]).append(row);prior=row['digest']
    result=external_apply21(s,officially,before,after,cash_events,settled,ordinary,recorded_at)
    log['events'].extend(deepcopy(special));result['events']=deepcopy(events)
    return result

def flow_actions22(p,now):
    """Read-only compact follow-up card; never promotes an expectation to an observation."""
    now=now.replace(second=0,microsecond=0);b=p['basis'];view=flow_view22(p);overdue=overdue_status22(p);actions=[]
    for v in view['transfers']:
        if v['state']!='IN_TRANSIT':continue
        due=v['expected_arrival'];elapsed=due is not None and clock(due)<=now
        actions.append(dict(kind='CHECK_TRANSFER_ARRIVAL',id=v['id'],minor=v['original']['minor'],source=v['original']['from'],destination=v['original']['to'],
            status='LAST_REPORTED_IN_TRANSIT',expected_arrival=due,expected_arrival_elapsed=elapsed,
            options=['STILL_IN_TRANSIT','ACTUAL_ARRIVAL','ACTUAL_RETURN'],required_for_credit=True,
            question='这笔款已到账、退回，还是仍在途中？只有实际到账或退回才能增加对应账户余额。'))
    for v in b['transfers']:
        if clock(v['dispatch'])<=now:
            actions.append(dict(kind='CHECK_TRANSFER_DISPATCH',id=v['id'],minor=v['minor'],source=v['from'],destination=v['to'],status='DISPATCH_NOT_CONFIRMED',
                options=['ACTUAL_DISPATCH','ACTUAL_FULL_SETTLEMENT','PROPOSED_NOT_EXECUTED'] if v['kind']=='PROPOSED_TRANSFER' else ['ACTUAL_DISPATCH','ACTUAL_FULL_SETTLEMENT'],
                required_for_reconciliation=True,question='已到原汇出时间，请核对实际是否汇出；没有确认的到账不能使用。'))
    for v in b['due']:
        if clock(v['at'])<=now:
            actions.append(dict(kind='CHECK_DUE_PAYMENT',id=v['id'],account=v['account'],remaining_minor=v['minor'],status='PAYMENT_NOT_CONFIRMED',
                options=['ACTUAL_FULL_PAYMENT','ACTUAL_PARTIAL_PAYMENT_AND_UNPAID_REMAINDER','CONFIRMED_UNPAID'],required_for_reconciliation=True,
                question='这笔到期账单已付多少？如仍欠款，请核对剩余欠款。'))
    for v in overdue['active']:
        actions.append(dict(kind='CHECK_OVERDUE_PAYMENT',id=v['id'],account=v['account'],remaining_minor=v['minor'],status='LAST_REPORTED_UNPAID',
            options=['STILL_UNPAID','ACTUAL_PARTIAL_PAYMENT','ACTUAL_FULL_PAYMENT'],required_for_new_commitment=True,
            question='这笔逾期欠款目前是否有实际付款？余款保留，付清前不新增承诺。'))
    return norm(dict(as_of=b['as_of'],requested_at=utcstamp(now),last_confirmed_only=clock(b['as_of'])!=now,
        current_balance=None if clock(b['as_of'])!=now else {k:v['opening'] for k,v in b['accounts'].items()},
        actions=actions,recorded_flows=view,whole_balance_verified=False,can_commit_new=False if overdue['active'] or clock(b['as_of'])!=now else None))
