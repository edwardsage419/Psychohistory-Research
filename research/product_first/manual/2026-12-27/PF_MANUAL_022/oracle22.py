"""Public same-author reference, separate arithmetic from PF22 event-state implementation."""
from gateway22 import *
from probe22 import setup,transfer,installment,late,salary,TR,DUE,HOLD,PENDING,READ,WRITE,ts,feb,march,budget,ctask,step,wrap,adjust,ext
from itertools import product
from tempfile import TemporaryDirectory
from time import perf_counter
from pathlib import Path
ROOT=Path(__file__).resolve().parent

def prefix(rows,opening):
    # Explicit direct per-account prefix and total; independent of PF kernel.
    b=dict(opening);least=dict(opening)
    for _,a,delta in sorted(rows,key=lambda e:(e[0],e[2]>=0,e[1])):
        b[a]+=delta;least[a]=min(least[a],b[a])
    return b,least

def short_reference():
    checks=matches=net_only=0;rows=[];transits=resolved=0;debt_partial=0
    with TemporaryDirectory() as d:
        x=setup(d);s=x['ss']();n=len(port(s)['basis_history']);snaps=stored_sources(s);now=clock(ts(10,12,30))
        for trans,pa,pb,late_yes,other,dep,receipt in product(('pending','arrived','returned','unknown','arrive_without_send','early_arrive'),(0,6000,20000,25000),(0,4000,14000),(False,True),(0,160000),(0,100000),(False,True)):
            events=[];mov=[];source='wallet';dest='spare'
            if trans not in ('unknown','arrive_without_send'):
                events.append(transfer(DISPATCH22,ts(2,12),'bank:out-oracle'));mov.append((clock(ts(2,12)),source,-30000))
            if trans in ('arrived','arrive_without_send','early_arrive'):
                date=ts(2,11) if trans=='early_arrive' else ts(5,9)
                events.append(transfer(ARRIVE22,date,'bank:in-oracle'));mov.append((clock(date),dest,30000))
            if trans=='returned':
                events.append(transfer(RETURN22,ts(5,9),'bank:return-oracle'));mov.append((clock(ts(5,9)),source,30000))
            if pa:
                events.append(installment(pa,ts(2,9),'bank:part-a'));mov.append((clock(ts(2,9)),source,-pa))
            if pb:
                events.append(installment(pb,ts(3,9),'bank:part-b'));mov.append((clock(ts(3,9)),source,-pb))
            unpaid=20000-pa-pb
            if late_yes:events.append(late(max(1,unpaid),ts(10,12,30)))
            if other:
                events.append(ext('OTHER_DEBIT',receipt='bank:other-oracle',account=source,minor=other,at=ts(2,8)));mov.append((clock(ts(2,8)),source,-other))
            if dep:
                events.append(ext('DEPOSIT',receipt='bank:dep-oracle',account=source,minor=dep,at=ts(6,8)));mov.append((clock(ts(6,8)),source,dep))
            if receipt:
                events.append(salary());mov.append((clock(ts(4,10)),source,20000))
            end,least=prefix(mov,{'wallet':165000,'spare':10000})
            semantic=trans in ('pending','arrived','returned') and unpaid>=0 and late_yes==(unpaid>0)
            expected=semantic and min(least.values())>=0
            net_only+=int(semantic and min(end.values())>=0 and not expected)
            hold=[HOLD]+([dict(id=DUE['id'],account=source,minor=unpaid,scope='UNREFLECTED_EXISTING_HOLD')] if unpaid>0 else [])
            q=step('oracle-single',n,ts(10,12,30),ts(13,12,30),end[source],external=events,carry=[ctask(READ,5000,60),ctask(WRITE,50000,60)],
                holds=hold,receipts=[] if receipt else [dict(PENDING,at=None)])
            adjust(q['transition'],end[dest]);r=wrap(x,[q]);got=False
            try:
                f,z=recovery_transition(s,r,now,snaps);got=True
                fv=flow_view22(port(f));tr=fv['transfers'][0];debt=fv['debts'][0];intransit=30000 if trans=='pending' else 0
                expected_gross=175000-pa-pb-other+dep+(20000 if receipt else 0)
                ok=expected and fv['in_transit_minor']==intransit and fv['in_transit_available_minor']==0 and fv['reported_account_plus_in_transit_minor']==expected_gross and fv['reported_account_total_minor']==sum(end.values())
                ok &= debt['remaining']==unpaid and debt['paid']==pa+pb and tr['state']==dict(pending='IN_TRANSIT',arrived='ARRIVED',returned='RETURNED').get(trans)
                ok &= overdue_status22(port(f))['new_commitments_blocked']==(unpaid>0) and z['resources']['caps']['cash_spent']==35000 and z['resources']['reserved']==dict(cash=55000,time=120)
                transits+=int(trans=='pending');resolved+=int(trans!='pending');debt_partial+=int(unpaid>0)
                detail=dict(flow_state=tr['state'],debt=debt['remaining'],gross=fv['reported_account_plus_in_transit_minor'],account_total=fv['reported_account_total_minor'])
            except (ValueError,TypeError,IndexError,KeyError,AttributeError) as e:ok=not expected;detail=str(e)
            checks+=1;matches+=int(ok);rows.append(dict(transfer=trans,payments=[pa,pb],overdue=late_yes,other_debit=other,deposit=dep,received=receipt,expected=expected,actual=got,end=end,minimum=least,consistent=ok,detail=detail))
    return dict(checks=checks,matches=matches,net_only_false_accepts=net_only,pending_accepted=transits,resolved_accepted=resolved,remaining_debt_accepted=debt_partial,rows=rows)

def cross_reference():
    checks=matches=0;rows=[]
    with TemporaryDirectory() as d:
        x=setup(d);s=x['ss']();n=len(port(s)['basis_history']);snaps=stored_sources(s);now=clock(feb(5,12,30))
        for janpay,febpay,outcome,salary_yes,prior_cap in product((0,6000,14000,20000),(0,4000,14000,20000),('pending','arrived','returned'),(False,True),(10000,60000)):
            jan_rem=20000-janpay;feb_rem=jan_rem-febpay
            ev=[transfer(DISPATCH22,ts(2,12),'bank:j-out')]
            if janpay:ev.append(installment(janpay,ts(2,9),'bank:j-pay'))
            if jan_rem:ev.append(late(jan_rem,feb(1)))
            if salary_yes:ev.append(salary())
            janwallet=165000-30000-janpay+(20000 if salary_yes else 0)
            a=step('oracle-jan',n,feb(1),feb(4),janwallet,external=ev,carry=[ctask(READ,5000,60),ctask(WRITE,50000,60)],
                holds=[HOLD]+([dict(id=DUE['id'],account='wallet',minor=jan_rem,scope='UNREFLECTED_EXISTING_HOLD')] if jan_rem else []),
                receipts=[] if salary_yes else [dict(PENDING,at=None)],nb=budget('feb-oracle',prior_cap,4800,feb(1),march(1)),provenance=RECON_CAP)
            ev2=[]
            if febpay:ev2.append(installment(febpay,feb(3,9),'bank:f-pay'))
            if outcome=='arrived':ev2.append(transfer(ARRIVE22,feb(2,9),'bank:f-in'))
            if outcome=='returned':ev2.append(transfer(RETURN22,feb(2,9),'bank:f-return'))
            wallet=janwallet-febpay+(30000 if outcome=='returned' else 0);spare=10000+(30000 if outcome=='arrived' else 0)
            b=step('oracle-feb',n+1,feb(5,12,30),feb(8,12,30),wallet,external=ev2,carry=[ctask(READ,5000,60),ctask(WRITE,50000,60)],
                holds=[HOLD]+([dict(id=DUE['id'],account='wallet',minor=feb_rem,scope='UNREFLECTED_EXISTING_HOLD')] if feb_rem>0 else []),
                receipts=[] if salary_yes else [dict(PENDING,at=None)])
            adjust(b['transition'],spare)
            q=wrap(x,[a,b]);expected=feb_rem>=0;got=False
            try:
                f,z=recovery_transition(s,q,now,snaps);got=True;v=flow_view22(port(f));debt=v['debts'][0];intransit=30000 if outcome=='pending' else 0
                expected_total=175000-janpay-febpay+(20000 if salary_yes else 0)
                ok=expected and z['checkpoints'][0]['cash_flows22']['in_transit_minor']==30000 and z['checkpoints'][0]['cash_flows22']['outstanding_tracked_debt_minor']==jan_rem
                ok &= debt['remaining']==feb_rem and debt['paid']==janpay+febpay and v['in_transit_minor']==intransit and v['reported_account_plus_in_transit_minor']==expected_total
                ok &= z['resources']['caps']==dict(cash_spent=0,time_spent=0,cash_remaining=prior_cap,time_remaining=4800) and z['resources']['lifetime']==dict(cash=35000,minutes=150)
                ok &= overdue_status22(port(f))['new_commitments_blocked']==(feb_rem>0)
                detail=dict(gross=v['reported_account_plus_in_transit_minor'],outstanding=debt['remaining'],in_transit=v['in_transit_minor'])
            except (ValueError,TypeError,KeyError,AttributeError,IndexError) as e:ok=not expected;detail=str(e)
            checks+=1;matches+=int(ok);rows.append(dict(janpay=janpay,febpay=febpay,outcome=outcome,salary=salary_yes,cap=prior_cap,expected=expected,actual=got,consistent=ok,detail=detail))
    return dict(checks=checks,matches=matches,rows=rows)
if __name__=='__main__':
    start=perf_counter();a=short_reference();b=cross_reference()
    summaries=[]
    for name,v in [('single_gap',a),('cross_month',b)]:summaries.append(dict(name=name,**{k:w for k,w in v.items() if k!='rows'},failures=[r for r in v['rows'] if not r['consistent']][:10]))
    result=dict(classification='SAME_AUTHOR_SEPARATE_REFERENCE_PUBLIC_SYNTHETIC',checks=a['checks']+b['checks'],matches=a['matches']+b['matches'],summaries=summaries,elapsed_seconds=round(perf_counter()-start,6))
    (ROOT/'oracle_results.json').write_text(json.dumps(result,indent=2,ensure_ascii=False));(ROOT/'oracle_rows.json').write_text(json.dumps(dict(single=a,cross=b),indent=2,ensure_ascii=False))
    print(json.dumps(result,indent=2,ensure_ascii=False));assert result['checks']==result['matches']
