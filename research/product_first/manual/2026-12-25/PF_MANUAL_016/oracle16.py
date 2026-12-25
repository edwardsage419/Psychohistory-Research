"""Separate direct resource-token reference. Same-author synthetic mathematical oracle."""
from itertools import product
from pathlib import Path
from collections import Counter
from settlement import transition,hashval,clock,SCOPE,CAP_SCOPE,EXACT_SCOPE,WORK_SCOPE,CORRECTION,registry,port
import json,time
ROOT=Path(__file__).parent
def ts(h,m):return f'2026-12-23T{h:02d}:{m:02d}+08:00'
def fixture(a,b,planned,remain,cap,timecap):
    basis=dict(id='start',scope=SCOPE,cash_cap=cap,time_cap=timecap,cap_scope=CAP_SCOPE,as_of=ts(9,0),through=ts(10,0),step=15,currency='CNY',calendar='one',
      accounts={'a':dict(opening=a,reserve=0,basis='a-old',currency='CNY'),'b':dict(opening=b,reserve=0,basis='b-old',currency='CNY')},
      available=[[ts(9,0),ts(10,0)]],occupied=[],holds=[],due=[],receipts=[dict(id='pending:1',account='a',minor=2,at=ts(9,15),kind='PENDING_EXTERNAL_RECEIPT')],transfers=[])
    f={'fixture':'synthetic frozen forecast'};hf=hashval(f)
    row=dict(status='HELD',selection=[{'record':'r','revision':1}],source_hashes=[hf],placements=[
       dict(task='x',account='a',minor=planned,minutes=15,start=ts(9,0),end=ts(9,15)),
       dict(task='y',account='b',minor=remain,minutes=15,start=ts(9,45),end=ts(10,0))])
    return {'records':{'r':{'versions':[{'forecast':f,'forecast_hash':hf}]}},'portfolio':dict(basis=basis,basis_history=[basis],bundles={'g':row},bindings={})}
def request(a,b,x,d,delta=0,bdelta=0):
    return dict(id='new',prior=1,as_of=ts(9,30),scope=EXACT_SCOPE,accounts={
      'a':dict(opening=a-x+delta,reserve=0,basis='a-new',currency='CNY'),
      'b':dict(opening=b+bdelta,reserve=0,basis='b-new',currency='CNY')},
      events=[dict(kind='COMPLETE',bundle='g',task='x',account='a',minor=x,receipt='receipt:x',paid_at=ts(9,15),start=ts(9,0),end=ts(9,d),scope=WORK_SCOPE,evidence='fiction')])
def result(s,r):
    try:return transition(s,r,clock(r['as_of']))
    except (ValueError,TypeError,KeyError,OverflowError):return None
def token_feasible(a,b,period,timecap,x,d,y):
    # Independently allocate labeled tokens. The actual paid cost has already consumed
    # tokens from A and from the original common spending allowance. The remaining
    # obligation is entirely from B. Every 15 minutes costs one elapsed-effort token.
    accounts={'a':list(range(a)),'b':list(range(b))}
    funds=list(range(period));slots=list(range(timecap//15))
    for _ in range(x):
        if not accounts['a']:return None  # declared balance impossible
        accounts['a'].pop()
        if funds:funds.pop()
    for _ in range(d//15):
        if slots:slots.pop()
    if x>period or d>timecap:return False
    for _ in range(y):
        if not accounts['b'] or not funds:return False
        accounts['b'].pop();funds.pop()
    return bool(slots)
def main():
    c=Counter();errors=[];start=time.perf_counter()
    # Freeze universe: integer tokens, two accounts, feasible starting holds, one
    # complete task, one remaining task, exact/polluted new balances.
    for a,b,planned,y,period,timecap,x,d in product(range(4),range(3),range(3),range(3),range(5),(30,45),range(4),(15,30)):
        if planned>a or y>b or planned+y>period:continue
        c['starting_feasible_fixtures']+=1
        s=fixture(a,b,planned,y,period,timecap)
        ref=token_feasible(a,b,period,timecap,x,d,y)
        r=request(a,b,x,d);out=result(s,r);c['exact_rows']+=1
        expected=None if ref is None else 'CONSISTENT' if ref else 'OVERCOMMITTED'
        actual=None if out is None else out[1]['status']
        if actual!=expected:errors.append(('classification',a,b,planned,y,period,timecap,x,d,expected,actual))
        else:c['exact_agreement']+=1
        if ref is None:c['invalid_balance']+=1
        else:
            c['consistent' if ref else 'overcommitted']+=1
            if out:
                new,card=out
                expect=(a-x,b-y,period-x,timecap-d)
                got=(card['account_margin']['a'],card['account_margin']['b'],card['caps']['cash_remaining'],card['caps']['time_remaining'])
                if expect==got:c['arithmetic_agreement']+=1
                else:errors.append(('arithmetic',expect,got))
                # Naive restoration: remove task from holds, preserve old period cap,
                # regard expected refund as spendable. This baseline does not validate actual.
                naive=y<=b and y<=period and timecap>=15
                if naive and not ref:c['naive_false_allows']+=1
                # Incorrectly retain paid hold after new opening reflects debit.
                if ref and (a-x<planned or period-x<planned+y or timecap-d<30):c['retain_paid_hold_false_rejects']+=1
                # Corrective version updates existing economic identity; one delta only.
                for revised in (0,2,3):
                    if revised==x:continue
                    rr=dict(id='correction',prior=2,as_of=ts(9,30),scope=EXACT_SCOPE,
                        accounts={'a':dict(opening=a-revised,reserve=0,basis='a-corr',currency='CNY'),'b':dict(opening=b,reserve=0,basis='b-corr',currency='CNY')},
                        events=[dict(kind='CORRECT_DEBIT',bundle='g',task='x',prior=1,receipt='receipt:x',minor=revised,evidence='fiction',scope=CORRECTION)])
                    cr=result(new,rr);rrf=token_feasible(a,b,period,timecap,revised,d,y)
                    ee=None if rrf is None else 'CONSISTENT' if rrf else 'OVERCOMMITTED';aa=cr[1]['status'] if cr else None
                    c['correction_rows']+=1
                    if aa==ee and (not cr or (cr[1]['caps']['cash_spent']==revised and len(registry(port(cr[0]))['receipts'])==1)):c['correction_agreement']+=1
                    else:errors.append(('correction',ee,aa))
        # Independently inject balance inconsistency; even if amount is affordable,
        # report must reconcile on each account, not on combined total.
        for delta,bd in ((1,0),(1,-1)):
            c['polluted_rows']+=1
            if result(s,request(a,b,x,d,delta,bd)) is None:c['polluted_rejected']+=1
            else:errors.append(('polluted',a,b,x,delta,bd))
    result_obj=dict(classification='SAME_AUTHOR_INDEPENDENT_ARITHMETIC_REFERENCE_PUBLIC_SYNTHETIC',counts=dict(c),errors=errors[:50],error_count=len(errors),seconds=round(time.perf_counter()-start,3))
    (ROOT/'oracle_results.json').write_text(json.dumps(result_obj,indent=2));print(json.dumps(result_obj,indent=2));assert not errors
if __name__=='__main__':main()
