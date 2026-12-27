"""Same-author independent reference, public synthetic combinations.
Run the production-shaped boundary transition and separately compute ordered balances.
"""
from periods import *
from probe19 import *
from itertools import product,permutations
from time import perf_counter

def order_cash(opening,events):
    # Reference: actual debit first at same timestamp; credit is never assumed in advance.
    cash=dict(opening);ok=True
    for time,acct,amount in sorted(events,key=lambda x:(x[0],x[2]>=0,x[1])):
        cash[acct]+=amount
        if cash[acct]<0:ok=False
    return ok,cash

def external_oracle():
    match=checks=feasible=net_false=0;fail=[]
    seqs=[x for x in permutations(('due','receipt','out','in')) if x.index('out')<x.index('in')]
    schedules=[dict(zip(order,range(4))) for order in seqs]+[
        dict(due=1,receipt=1,out=0,**{'in':2}),dict(due=1,receipt=0,out=1,**{'in':2}),
        dict(due=0,receipt=0,out=0,**{'in':1})]
    times=[dec(10),dec(10,15),dec(10,30),dec(10,45)]
    for wa,sp,due,rec,tr,sched in product(range(5),range(5),(1,2),(1,2),(1,2),schedules):
        opening=dict(wallet=wa*100,spare=sp*100)
        ev=[(sched['due'],'wallet',-due*100),(sched['receipt'],'wallet',rec*100),(sched['out'],'wallet',-tr*100),(sched['in'],'spare',tr*100)]
        ok,final=order_cash(opening,ev);checks+=1;feasible+=int(ok);net_false+=int(not ok and all(v>=0 for v in final.values()))
        d=dict(id='due:x',account='wallet',minor=due*100,at=times[sched['due']],scope='UNHELD_MANDATORY_DEBIT')
        r=dict(id='pending:x',account='wallet',minor=rec*100,at=times[sched['receipt']],kind='PENDING_EXTERNAL_RECEIPT')
        transfer=dict(id='transfer:x',kind='COMMITTED_UNSETTLED_TRANSFER',minor=tr*100,dispatch=times[sched['out']],arrival=times[sched['in']],**{'from':'wallet','to':'spare'})
        old=basis('old',dec(9),jan(0),account(opening['wallet'],opening['spare'],'old'),100,30,[[dec(10),dec(11)]],due=[d],receipts=[r],transfers=[transfer])
        state={'records':{},'portfolio':dict(basis=old,basis_history=[deepcopy(old)],bundles={},bindings={})}
        ac=account(final['wallet'],final['spare'],'new')
        new=basis('new',jan(0),jan2(0),ac,777,60,[[jan(9),jan(10)]])
        cl=request('close',1,jan(0),ac)
        external=[ext('PAY_DUE',ref=d['id'],receipt='bank:due',account='wallet',minor=d['minor'],at=times[sched['due']]),
                  ext('RECEIVE_PENDING',ref=r['id'],receipt='bank:receipt',account='wallet',minor=r['minor'],at=times[sched['receipt']]),
                  ext('TRANSFER_SETTLED',ref=transfer['id'],debit_receipt='bank:out',credit_receipt='bank:in',minor=transfer['minor'],dispatch=times[sched['out']],arrival=times[sched['in']],**{'from':'wallet','to':'spare'})]
        req=dict(scope=CLOSE_SCOPE,closing=cl,external=external,next_basis=new,carry=[])
        try:
            fresh,res=rollover_transition(state,req,clock(jan(0)),{});got=True
            proof=res['new_period']['caps']==dict(cash_spent=0,time_spent=0,cash_remaining=777,time_remaining=60) and res['closed']['body']['caps']['cash_spent']==0 and {a:v['opening'] for a,v in port(fresh)['basis']['accounts'].items()}==final and not port(fresh)['basis']['receipts'] and not port(fresh)['basis']['due'] and not port(fresh)['basis']['transfers'] and len(port(fresh)['external19']['receipts'])==4
            reason=None
        except (ValueError,TypeError,KeyError) as e:got=False;proof=True;reason=str(e)
        yes=got==ok and proof;match+=int(yes)
        if not yes and len(fail)<15:fail.append(dict(opening=opening,events=ev,expected=ok,got=got,reason=reason,proof=proof))
    return dict(checks=checks,matches=match,feasible=feasible,infeasible=checks-feasible,net_only_false_feasible=net_false,failures=fail)

def period_oracle():
    checks=matches=negative_cap=0;naive=0;fail=[]
    with TemporaryDirectory() as d:
        x=setup(d);x['t'][0]=clock(jan(0));source=x['ss']();snap=x['g'].snapshots(source,x['o'])
        for cap in (0,2000,5000,65000):
            fresh,res=rollover_transition(source,closing(x,cap=cap),clock(jan(0)),snap)
            for amount,older,own in product((1000,2000,4000,5000),(0,1000,5000,10000,35000),(0,1000,2000,4000,5000)):
                if own>amount:continue
                cash=[pay(READ,amount,jan(1,15),'bank:current')]
                if older:cash.append(refund(READ,older,jan(1,30),'bank:older','bank:dec-read',REF['id'] if older==5000 else None))
                if own:cash.append(refund(READ,own,jan(1,45),'bank:own','bank:current'))
                opened=165000-amount+older+own
                req=request('period-test',len(port(fresh)['basis_history']),jan(2),account(opened,20000,'period-test'),cash,updates=[update(READ,'PARTIAL',rem(5000-amount,45))])
                checks+=1;expected=dict(cash_spent=amount-own,time_spent=0,cash_remaining=cap-amount+own,time_remaining=150)
                negative_cap+=int(expected['cash_remaining']<0);naive+=int(older>0)
                try:
                    z,r=run_advance(fresh,req,clock(jan(2)))
                    ok=r['caps']==expected and r['prior_payment_refunds']==older and r['lifetime']==dict(cash=35000+amount-older-own,minutes=165) and port(z)['basis']['accounts']['wallet']['opening']==opened and port(z)['period_closures']==port(fresh)['period_closures'] and sum(v['minor'] for v in held(z))==55000-amount
                    why=r['caps']
                except (ValueError,TypeError,KeyError) as e:ok=False;why=str(e)
                matches+=int(ok)
                if not ok and len(fail)<15:fail.append(dict(cap=cap,new_payment=amount,old_refund=older,new_refund=own,expected=expected,actual=why))
    return dict(checks=checks,matches=matches,over_cap_actual_recorded=negative_cap,old_refund_naive_cap_overstatement=naive,failures=fail)

if __name__=='__main__':
    start_time=perf_counter();a=external_oracle();b=period_oracle()
    out=dict(classification='SAME_AUTHOR_REFERENCE_PUBLIC_SYNTHETIC',checks=a['checks']+b['checks'],matches=a['matches']+b['matches'],external_prefix=a,period_scope=b,elapsed_seconds=round(perf_counter()-start_time,6))
    Path(__file__).with_name('oracle_results.json').write_text(json.dumps(out,ensure_ascii=False,indent=2));print(json.dumps(out,ensure_ascii=False,indent=2));assert out['checks']==out['matches']
