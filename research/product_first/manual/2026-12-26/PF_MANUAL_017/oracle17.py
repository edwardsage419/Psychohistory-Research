"""Separate finite cash-token and work-minute reference; same-author synthetic."""
from itertools import product
from pathlib import Path
from collections import Counter
from segments import *
import json,time
ROOT=Path(__file__).parent
def ts(h,m):return f'2026-12-23T{h:02d}:{m:02d}+08:00'
def fixture(a,b,cap):
    bs=dict(id='old',scope=SCOPE,cash_cap=cap,time_cap=75,cap_scope=CAP_SCOPE,as_of=ts(9,0),through=ts(10,30),step=15,currency='CNY',calendar='cal',
        accounts={'a':dict(opening=a,reserve=0,basis='old-a',currency='CNY'),'b':dict(opening=b,reserve=0,basis='old-b',currency='CNY')},available=[[ts(9,0),ts(10,30)]],occupied=[],holds=[],due=[],receipts=[dict(id='possible:refund',account='a',minor=3,at=ts(9,15),kind='PENDING_EXTERNAL_RECEIPT')],transfers=[])
    f={'fixture':'synthetic frozen forecast'};hf=hashval(f)
    def bundle(t,acct,minor,minutes,start,end,r):return dict(status='HELD',selection=[dict(record=r,revision=1)],source_hashes=[hf],placements=[dict(task=t,account=acct,minor=minor,minutes=minutes,start=start,end=end)])
    return dict(records={r:dict(versions=[dict(forecast=f,forecast_hash=hf)]) for r in ('x','y')},portfolio=dict(basis=bs,basis_history=[bs],bundles={'g':bundle('x','a',1,60,ts(9,0),ts(10,0),'x'),'h':bundle('y','b',1,15,ts(10,0),ts(10,15),'y')},bindings={}))
def pay(rid,minor,at):return dict(kind='PAY',bundle='g',task='x',receipt=rid,account='a',minor=minor,at=at,scope=PAID,evidence='fiction')
def refund(minor):return dict(kind='REFUND',bundle='g',task='x',receipt='bank:refund',account='a',minor=minor,at=ts(9,40),scope=REFUND,evidence='fiction',ref_payment='bank:one',pending_id=None)
def work(id,start,end):return dict(bundle='g',task='x',segment=id,start=start,end=end,scope=WORK,evidence='fiction')
def part(rem,mins,start,end):return dict(bundle='g',task='x',status='PARTIAL',scope=PART,evidence='fiction',remaining=dict(minor=rem,minutes=mins,schedule='SCHEDULED',start=start,end=end))
def req(i,prior,cut,a,b,cash,work,up):return dict(id=i,prior=prior,as_of=cut,scope=WINDOW,accounts={'a':dict(opening=a,reserve=0,basis=i+'-a',currency='CNY'),'b':dict(opening=b,reserve=0,basis=i+'-b',currency='CNY')},cash=cash,work=work,updates=up)
def actual(s,r):
    try:return advance(s,r,clock(r['as_of']))
    except (ValueError,TypeError,KeyError,AttributeError,IndexError,OverflowError):return None
def token_reference(a,b,cap,p1,p2,rf,w1,w2,rem,remtime):
    # Distinct receipt tokens and remaining cash/effort tokens. Debit-first prefix matters.
    wallet=list(range(a));other=list(range(b));gross=[]
    for amount in (p1,p2):
        for _ in range(amount):
            if not wallet:return None
            gross.append(wallet.pop())
    if rf>p1:return None
    for i in range(rf):wallet.append(gross.pop(0))
    # Current spending is net of actually received refund tokens, never forecast refunds.
    net=len(gross)
    budget=list(range(cap));time_tokens=list(range(75))
    for _ in gross:
        if budget:budget.pop()
    for _ in range(w1+w2):
        if time_tokens:time_tokens.pop()
    ok=net<=cap and w1+w2<=75
    if len(wallet)<rem or len(other)<1 or len(budget)<rem+1 or len(time_tokens)<remtime+15:ok=False
    return dict(status='CONSISTENT' if ok else 'OVERCOMMITTED',net=net,wallet=len(wallet),time=w1+w2,cash_margin=len(wallet)-rem,other_margin=len(other)-1)
def main():
 c=Counter();errs=[];start=time.perf_counter()
 for a,b,cap,p1,w1,r1 in product(range(1,5),(1,2),(2,3,4),(1,2),(15,30),(0,2)):
    s=fixture(a,b,cap);r=req('one',1,ts(9,30),a-p1,b,[pay('bank:one',p1,ts(9,15))],[work('w1',ts(9,0),ts(9,w1))],[part(r1,30,ts(9,30),ts(10,0))])
    ref=token_reference(a,b,cap,p1,0,0,w1,0,r1,30);out=actual(s,r);c['first_windows']+=1
    if (None if out is None else out[1]['status']) != (None if ref is None else ref['status']):errs.append(('first',a,b,cap,p1,w1,r1,ref));continue
    c['first_agreement']+=1
    if out is None:continue
    nxt=out[0]
    for p2,rf,w2,r2 in product((0,1,2),(0,1,2),(0,15),(0,2)):
        cash=([pay('bank:two',p2,ts(9,35))] if p2 else [])+([refund(rf)] if rf else [])
        wk=[work('w2',ts(9,30),ts(9,45))] if w2 else []
        r=req('two',2,ts(9,45),a-p1-p2+rf,b,list(reversed(cash)),wk,[part(r2,15,ts(9,45),ts(10,0))])
        ref=token_reference(a,b,cap,p1,p2,rf,w1,w2,r2,15);out2=actual(nxt,r);c['second_windows']+=1
        expected=None if ref is None else ref['status'];got=None if out2 is None else out2[1]['status']
        if expected!=got:errs.append(('second',a,b,cap,p1,w1,r1,p2,rf,w2,r2,expected,got))
        else:c['second_agreement']+=1
        if ref is None:c['invalid_prefix_or_refund']+=1
        else:
            c['consistent' if ref['status']=='CONSISTENT' else 'overcommitted']+=1
            if out2:
                ns,card=out2
                vv=(card['caps']['cash_spent'],card['caps']['time_spent'],card['account_margin']['a'],card['account_margin']['b'],port(ns)['basis']['accounts']['a']['opening'])
                ee=(ref['net'],ref['time'],ref['cash_margin'],ref['other_margin'],ref['wallet'])
                c['arithmetic_rows']+=1
                if vv==ee:c['arithmetic_agreement']+=1
                else:errs.append(('math',ee,vv))
                naive_no_paid_cap=(r2+1<=cap and r2<=ref['wallet']+3)
                if naive_no_paid_cap and ref['status']=='OVERCOMMITTED':c['naive_release_and_pending_false_allow']+=1
                if ref['status']=='CONSISTENT' and p1+p2+r2+1>cap:c['gross_without_confirmed_refund_false_reject']+=1
        # Same total across accounts, different identity; and an inflated opening.
        for da,db in ((1,-1),(1,0)):
            bad=deepcopy(r);bad['accounts']['a']['opening']+=da;bad['accounts']['b']['opening']+=db
            c['polluted_rows']+=1
            if actual(nxt,bad) is None:c['polluted_rejected']+=1
            else:errs.append(('polluted',a,b,p1,p2,rf,da,db))
 j=dict(classification='SAME_AUTHOR_INDEPENDENT_ARITHMETIC_PUBLIC_SYNTHETIC',counts=dict(c),error_count=len(errs),errors=errs[:30],seconds=round(time.perf_counter()-start,3))
 (ROOT/'oracle_results.json').write_text(json.dumps(j,indent=2));print(json.dumps(j,indent=2));assert not errs
if __name__=='__main__':main()
