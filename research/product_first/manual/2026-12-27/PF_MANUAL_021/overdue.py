"""Explicit overdue, unpaid external obligations. No cash movement or implicit cancellation."""
from monthly import *
OVERDUE_SCOPE='CONFIRMED_OVERDUE_UNPAID_FULL_AMOUNT_UNREFLECTED'
OVERDUE_KIND='REPORT_OVERDUE_UNPAID'

def external_apply21(s,old,before,after,cash_events,settled,events,recorded_at):
    need(isinstance(events,list) and len(events)<=MAX_EXTERNAL,'external_event_limit')
    p=port(s);ordinary=[];special=[];official=deepcopy(old);due={x['id']:x for x in old['due']};refs=set()
    for e in events:
        if e.get('kind')!=OVERDUE_KIND:ordinary.append(e);continue
        exact(e,'kind ref account minor as_of scope evidence')
        label(e['evidence']);ref=label(e['ref']);row=due.get(ref)
        need(row and ref not in refs and e['scope']==OVERDUE_SCOPE,'explicit_known_overdue_unpaid_required')
        integer(e['minor'],1)
        need(e['account']==row['account'] and e['minor']==row['minor'],'overdue_amount_account_unchanged')
        need(clock(row['at'])<=after and clock(e['as_of'])==after,'overdue_cutoff_required')
        need(not any(v.get('ref')==ref for v in events if v is not e),'overdue_cannot_also_be_paid')
        refs.add(ref)
        hold=dict(id=ref,account=row['account'],minor=row['minor'],scope='UNREFLECTED_EXISTING_HOLD')
        official['holds'].append(hold)
        special.append(dict(event=deepcopy(e),original_due=deepcopy(row),hold=hold,recorded_at=utcstamp(recorded_at),effective_cutoff=utcstamp(after)))
    official['due']=[x for x in official['due'] if x['id'] not in refs]
    result=external_apply(s,official,before,after,cash_events,settled,ordinary)
    log=ext_rows(p)
    for r in special:
        log.setdefault('overdue21',[]).append(dict(body=r,digest=hashval(r)))
        log['events'].append(deepcopy(r['event']))
    result['events']=deepcopy(events)
    return result

def overdue_status(p):
    rows=p.get('external19',{}).get('overdue21',[]);seen=set();active=[];resolved=[]
    current={x['id']:x for x in p['basis']['holds']}
    original={x['id']:x for b in p['basis_history'] for x in b['due']}
    actual=p.get('external19',{}).get('receipts',{})
    for row in rows:
        b=row['body'];e=b['event'];ref=e['ref']
        need(row['digest']==hashval(b) and ref not in seen and b['original_due']==original.get(ref),'overdue_record_integrity')
        seen.add(ref)
        need(e['scope']==OVERDUE_SCOPE and clock(b['original_due']['at'])<=clock(b['effective_cutoff'])<=clock(b['recorded_at']) and clock(e['as_of'])==clock(b['effective_cutoff']),'overdue_effective_time_integrity')
        matches=[v for v in actual.values() if v.get('kind')=='PAY_HOLD' and v.get('ref')==ref]
        summary=dict(id=ref,account=e['account'],minor=e['minor'],original_due=b['original_due']['at'],reported_unpaid_as_of=b['effective_cutoff'],reported_at=b['recorded_at'])
        if ref in current:
            need(current[ref]==b['hold'] and not matches,'overdue_reserve_integrity')
            active.append(dict(**summary,status='OVERDUE_REPORTED_UNPAID'))
        else:
            need(len(matches)==1 and matches[0]['account']==e['account'] and matches[0]['minor']==e['minor'] and clock(matches[0]['at'])>clock(b['effective_cutoff']),'overdue_cannot_disappear_without_actual_payment')
            resolved.append(dict(**summary,status='SETTLED_REPORTED_ONLY',paid_at=matches[0]['at'],receipt=matches[0]['receipt']))
    return dict(active=active,resolved=resolved,new_commitments_blocked=bool(active))
