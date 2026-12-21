"""Research preflight for declared external receipt identity.
No actual receipt verification, no mutation; current host revision must be rechecked
by native operation. Canonical source identity is a proposed explicit contract.
"""
import re
from decimal import Decimal
from datetime import date
from hashlib import sha256
from copy import deepcopy
from bridge import require,Closed
from pf_contract import digest
from psychohistory.decision_resources import ResourceState, CashEvent, ACTUAL

KEY=re.compile(r'[A-Za-z0-9][A-Za-z0-9_.]{0,47}')
ISSUER=re.compile(r'[a-z0-9][a-z0-9_.]{0,47}')
SOURCE=re.compile(r'receipt:([a-z0-9][a-z0-9_.]{0,47}):([A-Za-z0-9][A-Za-z0-9_.]{0,47})')
def preflight(view,as_of,*,currency,issuer,reference,kind,amount,event_date,refund_of=None,identity_confirmed=False,event_confirmed=False,corrects=None):
    base={'authority':'NONE','ledger_write':False,'native_fact_release':False,'status':'REJECT'}
    try:
        require(identity_confirmed is True,'receipt_identity_not_confirmed')
        require(event_confirmed is True,'actual_event_amount_date_and_link_not_confirmed')
        require(ISSUER.fullmatch(issuer) and KEY.fullmatch(reference),'missing_canonical_receipt_identity')
        require(kind in ACTUAL,'not_actual_event')
        r=view['resources'];require(r and not r.get('reused') and r['state']['cash'],'no_owned_cash_ledger')
        state=ResourceState.model_validate(r['state']);cash=state.cash
        require(state.as_of==date.fromisoformat(as_of) and cash.currency==currency and r['result']['cash']['status']=='KNOWN','stale_or_currency_unknown')
        source=f'receipt:{issuer}:{reference}';events={}
        for event in cash.events:
            if event.kind not in ACTUAL:continue
            require(SOURCE.fullmatch(event.source),'existing_actual_identity_unresolved')
            require(event.source not in events,'duplicate_economic_receipt_identity_in_ledger')
            events[event.source]=event
        prior=events.get(source);native_id=prior.id if prior else 'rx-'+sha256(source.encode()).hexdigest()[:24]
        require(not any(e.id==native_id and e.source!=source for e in cash.events),'native_id_collision')
        event=CashEvent.model_validate({'id':native_id,'kind':kind,'amount':amount,'date':event_date,'source':source,'refund_of':refund_of})
        if prior:
            if prior==event and corrects is None:return {**base,'status':'ALREADY_RECORDED','event_id':native_id}
            require(corrects==prior.id,'explicit_correction_required')
            require((prior.kind,prior.date,prior.refund_of)==(event.kind,event.date,event.refund_of),'correction_identity_changed')
        else:require(corrects is None,'correction_target_missing')
        data=state.model_dump(mode='python')
        if prior:
            data['cash']['events']=[event.model_dump(mode='python') if e['id']==prior.id else e for e in data['cash']['events']]
        else:data['cash']['events'].append(event.model_dump(mode='python'))
        # Native structured validation, including chronology, refund linkage and cumulative refund cap.
        ResourceState.model_validate(data)
        payload={'session_id':view['session_id'],'session_instance':view['session_instance'],'revision':view['revision'],'event':event.model_dump(mode='json'),'corrects':corrects,'confirmed':True}
        return {**base,'status':'READY_FOR_EXPLICIT_NATIVE_OPERATION','payload':payload,'dependency':digest({'view':r['state'],'session':view['session_instance'],'revision':view['revision'],'as_of':as_of,'payload':payload}),'qualification':'DECLARED_CANONICAL_IDENTITY_ONLY_NOT_EXTERNAL_VERIFICATION'}
    except (Closed,ValueError,TypeError,KeyError,AttributeError) as exc:return {**base,'reason':str(exc)}
def current(preflight_receipt,view,as_of,kwargs):
    return preflight_receipt.get('status')=='READY_FOR_EXPLICIT_NATIVE_OPERATION' and digest(preflight_receipt)==digest(preflight(view,as_of,**kwargs))
