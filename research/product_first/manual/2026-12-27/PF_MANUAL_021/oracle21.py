"""Same-author reference implemented by date walking and direct balance arithmetic.
Public synthetic; not an independent held-out evaluation.
"""
from recovery import *
from probe21 import setup,step,wrap,ts,feb,march,other_events,budget,ctask,READ,WRITE,PENDING,account,pay,labor,refund,update,ext
from tempfile import TemporaryDirectory
from itertools import product
from datetime import date
from pathlib import Path
from time import perf_counter
ROOT=Path(__file__).resolve().parent

def calendar_reference():
    checks=match=0;fail=[]
    for year,month,offset,days in product(range(2024,2030),range(1,13),(-720,-300,0,480,840),(0,1,27,28,29,30,31,61,119)):
        d=date(year,month,1)
        # Day-by-day calendar independent of the target monthly successor formula.
        next_first=d+timedelta(days=1)
        while next_first.day!=1:next_first+=timedelta(days=1)
        tz=timezone(timedelta(minutes=offset));start=datetime.combine(d,datetime.min.time(),tzinfo=tz)
        end=datetime.combine(next_first,datetime.min.time(),tzinfo=tz)
        b=dict(id='fixture',scope=MONTH_SCOPE,start=start.isoformat(),end=end.isoformat(),offset_minutes=offset,cash_cap=100,time_cap=100)
        now=start+timedelta(days=days);expected=[]
        for i in range(1,days+1):
            dt=start+timedelta(days=i)
            if dt.day==1:expected.append(dt)
        if not expected or expected[-1]!=now:expected.append(now)
        got=recovery_boundaries(b,now)
        ok=got==expected
        checks+=1;match+=int(ok)
        if not ok:fail.append(dict(budget=b,now=now.isoformat(),actual=[t.isoformat() for t in got],expected=[t.isoformat() for t in expected]))
    return dict(checks=checks,matches=match,failures=fail[:10])

def cash_reference():
    checks=matches=incorrect_net_only=observed_overcap=0;rows=[]
    with TemporaryDirectory() as d:
        x=setup(d);s=x['ss']();p=port(s);n=len(p['basis_history']);snaps=stored_sources(s);now=clock(ts(10,12,30))
        for cost,credit,debit,ordering,received,minutes in product((0,5000,55000,160000),(0,50000,180000),(0,50000,180000),('early_credit','early_debit','same_minute'),(False,True),(0,60)):
            pay_at=ts(10,9,15);cr=ts(2,8) if ordering!='early_debit' else ts(5,8)
            db=ts(2,8) if ordering!='early_credit' else ts(5,8)
            ex=[e for e in other_events() if received or e['kind']!='RECEIVE_PENDING']
            movement=[(clock(ts(2,11)),-20000)]
            if received:movement.append((clock(ts(4,10)),20000))
            if credit:
                ex.append(ext('DEPOSIT',receipt='bank:generic-credit',account='wallet',minor=credit,at=cr));movement.append((clock(cr),credit))
            if debit:
                ex.append(ext('OTHER_DEBIT',receipt='bank:generic-debit',account='wallet',minor=debit,at=db));movement.append((clock(db),-debit))
            if cost:movement.append((clock(pay_at),-cost))
            balance=165000;lowest=balance
            # Direct prefix, conservative debits before credits at the same time.
            for _,delta in sorted(movement,key=lambda e:(e[0],e[1]>=0)):
                balance+=delta;lowest=min(lowest,balance)
            allowed=lowest>=0
            incorrect_net_only+=int(balance>=0 and not allowed)
            active_read=not(cost or minutes);carry=[ctask(WRITE,50000,60)]
            if active_read:carry.insert(0,ctask(READ,5000,60))
            q=wrap(x,[step('oracle-gap',n,ts(10,12,30),ts(13,12,30),balance,
                cash=[pay(READ,cost,pay_at,'bank:retrospective')] if cost else [],
                work=[labor(READ,ts(10,9),ts(10,10),'work:retrospective')] if minutes else [],
                updates=[] if active_read else [update(READ,'COMPLETE')],external=ex,carry=carry,
                receipts=[] if received else [{**PENDING,'at':None}])])
            detail=None;got=False
            try:
                f,r=recovery_transition(s,q,now,snaps);got=True
                z=r['resources'];actual=z['caps']
                status_ok=actual==dict(cash_spent=35000+cost,time_spent=150+minutes,cash_remaining=55000-cost,time_remaining=11850-minutes)
                status_ok &= port(f)['basis']['accounts']['wallet']['opening']==balance
                status_ok &= z['reserved']==dict(cash=50000+(5000 if active_read else 0),time=60+(60 if active_read else 0))
                status_ok &= len(port(f)['basis']['receipts'])==int(not received)
                status_ok &= not z['whole_month_schedule_proven'] and z['status']=='REPLAN_REQUIRED'
                observed_overcap+=int(actual['cash_remaining']<0)
                detail=dict(caps=actual,balance=port(f)['basis']['accounts']['wallet']['opening'],reserved=z['reserved'],status=z['status'])
            except (ValueError,TypeError,KeyError,AttributeError,IndexError) as e:
                status_ok=not allowed;detail=str(e)
            ok=got==allowed and status_ok
            checks+=1;matches+=int(ok);rows.append(dict(cost=cost,credit=credit,debit=debit,ordering=ordering,received=received,minutes=minutes,expected=allowed,expected_balance=balance,minimum=lowest,actual=got,consistent=ok,detail=detail))
    return dict(checks=checks,matches=matches,net_only_false_accepts=incorrect_net_only,recorded_real_overcap_cases=observed_overcap,rows=rows)

def multi_reference():
    checks=matches=0;rows=[]
    with TemporaryDirectory() as d:
        x=setup(d);s=x['ss']();p=port(s);n=len(p['basis_history']);snaps=stored_sources(s);now=clock(march(1))
        for jpay,fpay,old_ref,feb_cap,feb_minutes in product((0,10000,50000),(0,5000,20000),(0,5000,35000),(0,10000,20000),(0,60)):
            # Writing completed only when declared with an actual payment. Otherwise still held.
            jbal=165000-jpay
            a=step('j-oracle',n,feb(1),feb(4),jbal,
                cash=[pay(WRITE,jpay,ts(20,10),'bank:j')] if jpay else [],
                updates=[update(WRITE,'COMPLETE')] if jpay else [],external=other_events(),
                carry=[ctask(READ,5000,60)]+([] if jpay else [ctask(WRITE,50000,60)]),
                nb=budget('feb-oracle',feb_cap,120,feb(1),march(1)),provenance=RECON_CAP)
            cash=[pay(READ,fpay,feb(10,10),'bank:f')] if fpay else []
            if old_ref:cash.append(refund(READ,old_ref,feb(11,10),'bank:refund','bank:read-first'))
            complete=bool(fpay or feb_minutes)
            carry=([] if complete else [ctask(READ,5000,60)])+([] if jpay else [ctask(WRITE,50000,60)])
            final=jbal-fpay+old_ref
            b=step('f-oracle',n+1,march(1),march(4),final,cash=cash,
                work=[labor(READ,feb(10,9),feb(10,10),'work:f')] if feb_minutes else [],
                updates=[update(READ,'COMPLETE')] if complete else [],carry=carry,
                nb=budget('mar-oracle',40000,200,march(1),ts(1,month=4)),provenance=CURRENT_CAP)
            expected_j=35000+jpay;expected_f=fpay;expected_life=expected_j+expected_f-old_ref
            q=wrap(x,[a,b]);detail=None
            try:
                f,r=recovery_transition(s,q,now,snaps)
                z=r['resources'];sums=r['checkpoints']
                ok=(sums[0]['closed_or_current_usage']['cash_spent']==expected_j and
                    sums[1]['closed_or_current_usage']==dict(cash_spent=expected_f,time_spent=feb_minutes,cash_remaining=feb_cap-expected_f,time_remaining=120-feb_minutes) and
                    z['lifetime']==dict(cash=expected_life,minutes=150+feb_minutes) and
                    z['caps']==dict(cash_spent=0,time_spent=0,cash_remaining=40000,time_remaining=200) and
                    port(f)['basis']['accounts']['wallet']['opening']==final and
                    z['reserved']==dict(cash=(0 if complete else 5000)+(0 if jpay else 50000),time=(0 if complete else 60)+(0 if jpay else 60)))
                detail=dict(jan=sums[0]['closed_or_current_usage'],feb=sums[1]['closed_or_current_usage'],lifetime=z['lifetime'],balance=final)
            except (ValueError,TypeError,KeyError,AttributeError,IndexError) as e:ok=False;detail=str(e)
            checks+=1;matches+=int(ok);rows.append(dict(jpay=jpay,fpay=fpay,old_ref=old_ref,feb_cap=feb_cap,feb_minutes=feb_minutes,expected_lifetime=expected_life,expected_final=final,consistent=ok,detail=detail))
    return dict(checks=checks,matches=matches,rows=rows)

def overdue_reference():
    checks=matches=0;rows=[]
    with TemporaryDirectory() as d:
        x=setup(d,cash=200000);s=x['ss']();p=port(s);n=len(p['basis_history']);snaps=stored_sources(s);now=clock(ts(10,12,30))
        due=next(v for v in p['basis']['due'] if v['id']=='ext:bill')
        hold=dict(id=due['id'],account=due['account'],minor=due['minor'],scope='UNREFLECTED_EXISTING_HOLD')
        external_hold=p['basis']['holds']
        for state,cost,dep,received in product(('paid','unpaid','unknown'),(0,5000,120000,180000),(0,50000,100000),(False,True)):
            outflow=(due['minor'] if state=='paid' else 0)
            balance=165000+dep-outflow+(20000 if received else 0)-cost
            # Outflows to the bill precede receipt, and task cost is last.
            expected=state!='unknown' and 165000+dep-outflow>=0 and balance>=0
            ex=[]
            if dep:ex.append(ext('DEPOSIT',receipt='bank:deposit-oracle',account='wallet',minor=dep,at=ts(2,8)))
            if state=='paid':ex.append(other_events()[0])
            if state=='unpaid':ex.append(dict(kind=OVERDUE_KIND,ref=due['id'],account=due['account'],minor=due['minor'],as_of=ts(10,12,30),scope=OVERDUE_SCOPE,evidence='fiction'))
            if received:ex.append(other_events()[1])
            carry=[ctask(WRITE,50000,60)]+([] if cost else [ctask(READ,5000,60)])
            q=wrap(x,[step('overdue-oracle',n,ts(10,12,30),ts(13,12,30),balance,
                cash=[pay(READ,cost,ts(10,9,15),'bank:oracle-task')] if cost else [],
                updates=[update(READ,'COMPLETE')] if cost else [],external=ex,carry=carry,
                receipts=[] if received else [{**PENDING,'at':None}],holds=external_hold+([hold] if state=='unpaid' else []))])
            try:
                f,r=recovery_transition(s,q,now,snaps);got=True;z=r['resources']
                ok=got==expected and z['caps']['cash_spent']==35000+cost and z['overdue_obligations']['new_commitments_blocked']==(state=='unpaid') and port(f)['basis']['accounts']['wallet']['opening']==balance
                detail=z['overdue_obligations']
            except (ValueError,TypeError,KeyError,AttributeError,IndexError) as e:got=False;ok=not expected;detail=str(e)
            checks+=1;matches+=int(ok);rows.append(dict(state=state,cost=cost,deposit=dep,received=received,expected=expected,actual=got,expected_balance=balance,consistent=ok,detail=detail))
    return dict(checks=checks,matches=matches,rows=rows)

if __name__=='__main__':
    started=perf_counter();c=calendar_reference();a=cash_reference();b=multi_reference();d=overdue_reference()
    summaries=[]
    for name,o in [('calendar',c),('cash',a),('multi',b),('overdue',d)]:
        summaries.append(dict(name=name,**{k:v for k,v in o.items() if k not in ('rows','failures')},failures=[r for r in o.get('rows',[]) if not r['consistent']][:10] if 'rows' in o else o.get('failures',[])))
    out=dict(classification='SAME_AUTHOR_SEPARATE_REFERENCE_PUBLIC_SYNTHETIC',checks=sum(v['checks'] for v in (c,a,b,d)),matches=sum(v['matches'] for v in (c,a,b,d)),summaries=summaries,elapsed_seconds=round(perf_counter()-started,6))
    (ROOT/'oracle_results.json').write_text(json.dumps(out,ensure_ascii=False,indent=2));(ROOT/'oracle_rows.json').write_text(json.dumps(dict(calendar=c,cash=a,multi=b,overdue=d),ensure_ascii=False,indent=2))
    print(json.dumps(out,ensure_ascii=False,indent=2));assert out['checks']==out['matches']
