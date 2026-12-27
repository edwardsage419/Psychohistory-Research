"""Public synthetic independent reference calculations for monthly date, lower bounds and reserve partition."""
from monthly import *
from probe20 import ts,win,account,budget
import calendar
from itertools import product
from time import perf_counter
from pathlib import Path

def calendar_reference():
    checks=matches=0;fail=[];leap=0
    for year,month,off in product(range(2023,2029),range(1,13),(-720,-300,0,480,840)):
        tz=timezone(timedelta(minutes=off));a=datetime(year,month,1,tzinfo=tz);days=calendar.monthrange(year,month)[1];z=a+timedelta(days=days)
        b=dict(id=f'{year}-{month}',scope=MONTH_SCOPE,start=a.isoformat(),end=z.isoformat(),offset_minutes=off,cash_cap=100,time_cap=days*1440)
        for expected,v in [(True,b),(False,{**b,'end':(z-timedelta(minutes=15)).isoformat()}),(False,{**b,'start':(a+timedelta(minutes=15)).isoformat()}),(False,{**b,'time_cap':days*1440+1})]:
            checks+=1
            try:q,w=calendar_month(v);got=q==a.astimezone(timezone.utc) and w==z.astimezone(timezone.utc)
            except (ValueError,TypeError,KeyError):got=False
            yes=got==expected;matches+=int(yes);leap+=int(expected and month==2 and days==29)
            if not yes and len(fail)<10:fail.append(dict(budget=v,expected=expected,actual=got))
    return dict(checks=checks,matches=matches,valid_leap_february_offsets=leap,failures=fail)

def temporal_reference():
    names=('a','b','c');H=5;now=clock(ts(1))
    T=lambda i:utcstamp(now+timedelta(minutes=i*15))
    lengths=list(product((1,2),repeat=3));windows=[((0,5),(0,5),(0,5)),((0,2),(1,4),(2,5)),((3,5),(0,2),(1,3)),((2,4),(2,4),(2,4)),((0,1),(1,2),(2,3)),((1,5),(0,3),(0,4)),((3,4),(0,2),(2,5))]
    edge_sets=[[],[('a','b')],[('b','a')],[('a','b'),('b','c')],[('c','b'),('a','b')],[('a','b'),('b','a')],[('a','b'),('b','c'),('c','a')]]
    checks=matches=naive=0;fail=[]
    for lens,w,edges in product(lengths,windows,edge_sets):
        d={k:list(range(a,z-l+1)) for k,(a,z),l in zip(names,w,lens)}
        ok=False
        # Independent brute force; overlap intentionally allowed. Only necessary precedence/windows checked.
        for xs in product(*(d[k] for k in names)):
            assign=dict(zip(names,xs));duration=dict(zip(names,lens))
            if all(assign[a]+duration[a]<=assign[b] for a,b in edges):ok=True;break
        acts={k:dict(placement=dict(minutes=l*15)) for k,l in zip(names,lens)}
        rules={k:dict(windows=[dict(release=T(a),deadline=T(z))]) for k,(a,z) in zip(names,w)}
        bounds,bad=temporal_bounds20(acts,rules,edges,now,lambda _: 'COMPLETE')
        got=not bad;checks+=1;matches+=int(got==ok);naive+=int(not ok and all(d.values()))
        if got!=ok and len(fail)<15:fail.append(dict(lengths=lens,windows=w,edges=edges,expected=ok,actual=got,bad=bad))
    return dict(checks=checks,matches=matches,ignore_precedence_false_feasible=naive,failures=fail)

def fixture(wallet,cap,future_cost,scheduled_cost,time_cap,future_minutes):
    start=ts(1);end=ts(1,4);ac=account(wallet,0,'initial')
    ext_hold=dict(id='future:outside',account='wallet',minor=100,scope='UNREFLECTED_EXISTING_HOLD')
    window=win('opening',start,end,ac,[[ts(1,1),ts(1,4)]],[ext_hold])
    s,_=initialize_month({'records':{}},dict(budget=budget(cash=cap,time=time_cap),window=window),clock(start))
    p=port(s)
    for bid,name,cost,mins,hour in [('future-group','future-task',future_cost,future_minutes,1),('now-group','now-task',scheduled_cost,15,3)]:
        f=dict(fiction=name,source='constructed_mathematical_fixture');vh=hashval(f);s['records'][bid]=dict(versions=[dict(forecast=f,forecast_hash=vh)])
        ent=dict(record=bid,revision=1,tasks={name:name},accounts={'A':'wallet'},events={},scope=NEW_SCOPE)
        a=ts(1,hour);z=utcstamp(clock(a)+timedelta(minutes=mins))
        orig=dict(task=name,account='wallet',minor=cost,minutes=mins,start=utcstamp(clock(a)),end=z)
        problem=dict(tasks={name:dict(account='A',minor=cost,minutes=mins,release=ts(1,1),deadline=ts(1,4),pay_at='START')},available=[[ts(1,1),ts(1,4)]],occupied=[],dependencies=[])
        ds=[dict(**ent,forecast_hash=vh,problem=problem)];snap=dict(descriptors=ds,digest=hashval(ds),method='SYNTHETIC_ORACLE_FIXTURE')
        x=deepcopy(orig)
        if bid=='future-group':x['schedule_status']='UNSCHEDULED'
        p['bundles'][bid]=dict(status='HELD',selection=[ent],source_hashes=[vh],placements=[x],original_placements=[orig],source_snapshot=snap)
        if bid=='future-group':
            body=dict(task=[bid,name],prior='GENESIS',source_digest=snap['digest'],period_basis='opening',evidence='fiction',scope=LONG_SCOPE,calendar_policy=LONG_POLICY,window=dict(release=ts(2,9),deadline=ts(3,9),available=[],occupied=[]))
            p.setdefault('period_windows',{})[uid(bid,name)]=[dict(body=body,digest=hashval(body))]
    return s

def reserve_reference():
    checks=matches=naive=0;fail=[];witness=0
    for w,cap,f,s,t,fmin in product(range(0,7),range(0,7),range(0,3),range(0,3),(15,30,45),(15,30)):
        wallet=w*100;cap*=100;f*=100;s*=100
        state=fixture(wallet,cap,f,s,t,fmin)
        ok=wallet>=100+f+s and cap>=f+s and t>=fmin+15
        # A naive near-window-only decision omits future money and minutes.
        naive+=int(not ok and wallet>=100+s and cap>=s and t>=15)
        try:
            r=remaining20(state);got=r['status']=='CONSISTENT_WITH_FUTURE_COMMITMENTS'
            proof=got==ok and len(r['future_commitments'])==1 and r['future_commitments'][0]['minor']==f and r['reserved']==dict(cash=f+s,time=fmin+15) and r['uncommitted_cap']==dict(cash=cap-f-s,time=t-fmin-15) and not r['whole_month_schedule_proven']
            if ok:
                vb,scheduled,future,res=local_projection(state)
                proof &= vb['cash_cap']==cap-f and vb['time_cap']==t-fmin and len(scheduled)==1 and len(future)==1 and sum(x['minor'] for x in vb['holds'])==100+f
            # Actual joint solver: all commitments consume money/time while only current task gets a witness.
            req=dict(id='oracle',scope=FLEX,movable=[['now-group','now-task']],links=[],source=None)
            fresh,z=replan20(state,req,clock(ts(1)),stored_sources(state));actual=z['status']=='FEASIBLE';witness+=int(actual)
            proof &= actual==ok
            if actual:proof &= len(z['placements'])==1 and z['placements'][0]['task']=='now-task' and len(remaining20(fresh)['future_commitments'])==1
            why=z['status']
        except (ValueError,TypeError,KeyError,AttributeError) as e:proof=False;why=str(e)
        checks+=1;matches+=int(proof)
        if not proof and len(fail)<15:fail.append(dict(wallet=wallet,cap=cap,future=f,scheduled=s,time=t,future_minutes=fmin,expected=ok,got=why))
    return dict(checks=checks,matches=matches,feasible_witnesses=witness,near_window_only_false_feasible=naive,failures=fail)

if __name__=='__main__':
    start=perf_counter();c=calendar_reference();t=temporal_reference();r=reserve_reference()
    out=dict(classification='SAME_AUTHOR_INDEPENDENT_REFERENCE_PUBLIC_SYNTHETIC',checks=c['checks']+t['checks']+r['checks'],matches=c['matches']+t['matches']+r['matches'],calendar=c,temporal=t,reserves=r,elapsed_seconds=round(perf_counter()-start,6))
    Path(__file__).with_name('oracle_results.json').write_text(json.dumps(out,ensure_ascii=False,indent=2));print(json.dumps(out,ensure_ascii=False,indent=2));assert out['checks']==out['matches']
