"""Structured direct cross-month example + independent small finite scheduling oracle.
Independent reference enumerates allocations by demand vector, not native EDF.
"""
import json,random,itertools,functools
from datetime import date,timedelta
from dated_plan import solve,compare

def oracle_time(cap,tasks):
    # State of remaining task minute units; enumerate all spend allocations per day.
    n=len(cap)
    @functools.lru_cache(None)
    def dp(i,remaining):
        if i==n:return all(x==0 for x in remaining)
        if any(x and tasks[j][1]<i for j,x in enumerate(remaining)):return False
        choices=[range(x+1) if tasks[j][0]<=i<=tasks[j][1] else (0,) for j,x in enumerate(remaining)]
        for allocation in itertools.product(*choices):
            if sum(allocation)<=cap[i] and dp(i+1,tuple(x-a for x,a in zip(remaining,allocation))):return True
        return False
    return dp(0,tuple(t[2] for t in tasks))

def run():
    a='2026-12-21';z='2027-01-04';start=date.fromisoformat(a);end=date.fromisoformat(z)
    dates=[(start+timedelta(days=i)).isoformat() for i in range((end-start).days+1)]
    p={'as_of':a,'through':z,'currency':'CNY','balance_minor':100000,'reserve_minor':20000,'plans':['course','tool'],
       'costs':[{'id':'existing','date':'2026-12-28','minor':25000,'plan':None},{'id':'course-cost','date':'2026-12-30','minor':45000,'plan':'course'},{'id':'tool-cost','date':'2027-01-04','minor':22000,'plan':'tool'}],
       'forecasts':[{'id':'pending','date':'2027-01-01','minor':20000,'kind':'ESTIMATED_RECEIPT'}],
       'capacity':{d:0 for d in dates},
       'tasks':[{'id':'existing-task','plan':None,'release':'2026-12-28','deadline':'2026-12-29','minutes':180},{'id':'course-task','plan':'course','release':'2026-12-29','deadline':'2026-12-31','minutes':240},{'id':'tool-task','plan':'tool','release':'2027-01-01','deadline':'2027-01-04','minutes':300}]}
    p['capacity'].update({'2026-12-28':120,'2026-12-29':120,'2026-12-30':120,'2026-12-31':120,'2027-01-02':180,'2027-01-03':120})
    actual=compare(p);hyp=compare(p,True)
    both=lambda x:next(v for v in x['variants'] if v['selected']==['course','tool'])
    g={'actual_short':both(actual)['status']=='INSUFFICIENT' and both(actual)['minimum_reserve_margin_minor']==-12000,
       'hypothesis_feasible':both(hyp)['status']=='FEASIBLE' and both(hyp)['minimum_reserve_margin_minor']==8000,
       'hypothesis_never_today_cash':all(r['hypothetical_credit_minor']==0 for r in both(actual)['cash_rows']),
       'credit_only_next_day':next(r for r in both(hyp)['cash_rows'] if r['hypothetical_credit_minor'])['date']=='2027-01-02',
       'no_arbitrary_choice':actual['chosen'] is None and hyp['chosen'] is None}
    # A late expected receipt cannot cure a prior deficit.
    early=json.loads(json.dumps(p));early['costs'][2]['date']='2026-12-30'
    e=solve(early,['course','tool'],True);g['future_credit_does_not_cure_earlier_shortfall']=e['status']=='INSUFFICIENT' and e['minimum_reserve_margin_minor']==-12000
    unknown=json.loads(json.dumps(p));del unknown['capacity']['2027-01-03'];u=solve(unknown,['course','tool'],True)
    g['unknown_day_not_assumed_available']=u['status']=='UNKNOWN'
    continuous=json.loads(json.dumps(p));continuous['tasks'][2]['mode']='continuous';c=solve(continuous,['course','tool'],True);g['unsupported_continuity_unknown']=c['status']=='UNKNOWN'
    rng=random.Random(41221);count=0;time_checks=0;cash_checks=0;maximal_checks=0;failures=[];unknown_count=0
    for i in range(384):
        days=3+i%3;ds=[(start+timedelta(days=k)).isoformat() for k in range(days)];names=['a','b','c'][:2+i%2]
        caps=[rng.randrange(0,4) for _ in ds];capacity={d:c for d,c in zip(ds,caps) if not(i%5==0 and d==ds[1])}
        q={'as_of':ds[0],'through':ds[-1],'currency':'CNY','balance_minor':rng.randrange(0,25),'reserve_minor':rng.randrange(0,5),'plans':names,'costs':[],'tasks':[],'forecasts':[{'id':'maybe','date':ds[rng.randrange(days)],'minor':rng.randrange(0,12),'kind':'ESTIMATED_RECEIPT'}],'capacity':capacity}
        for j,name in enumerate([None,*names]):
            release=rng.randrange(days);deadline=rng.randrange(release,days)
            q['tasks'].append({'id':f't{j}','plan':name,'release':ds[release],'deadline':ds[deadline],'minutes':rng.randrange(0,6)})
            q['costs'].append({'id':f'c{j}','plan':name,'date':ds[rng.randrange(days)],'minor':rng.randrange(0,10)})
        for hypothesis in (False,True):
            safe=[]
            for k in range(len(names)+1):
                for selected in itertools.combinations(names,k):
                    tasks=[(ds.index(t['release']),ds.index(t['deadline']),t['minutes']) for t in q['tasks'] if t['plan'] is None or t['plan'] in selected]
                    low=[capacity.get(d,0) for d in ds];upper=[capacity.get(d,sum(t[2] for t in tasks)) for d in ds]
                    et='FEASIBLE' if oracle_time(low,tasks) else 'UNKNOWN' if oracle_time(upper,tasks) else 'INFEASIBLE'
                    # Independent direct prefix arithmetic; forecasts available next day only in hypothesis.
                    margins=[q['balance_minor']-q['reserve_minor']]
                    for d in ds:
                        spent=sum(x['minor'] for x in q['costs'] if (x['plan'] is None or x['plan'] in selected) and x['date']<=d)
                        positive=sum(x['minor'] for x in q['forecasts'] if hypothesis and x['date']<d)
                        margins.append(q['balance_minor']-q['reserve_minor']-spent+positive)
                    ec='INSUFFICIENT' if min(margins)<0 else 'FEASIBLE'
                    expected='INSUFFICIENT' if ec=='INSUFFICIENT' or et=='INFEASIBLE' else 'UNKNOWN' if et=='UNKNOWN' else 'FEASIBLE'
                    if expected=='FEASIBLE':safe.append(set(selected))
                    v=solve(q,selected,hypothesis);count+=1;unknown_count+=et=='UNKNOWN'
                    time_checks+=v['time']['status']==et;cash_checks+=v['cash_status']==ec and v['minimum_reserve_margin_minor']==min(margins)
                    if (v['status'],v['time']['status'],v['cash_status'],v['minimum_reserve_margin_minor'])!=(expected,et,ec,min(margins)):failures.append({'vector':i,'selected':list(selected),'hypothesis':hypothesis,'expected':[expected,et,ec,min(margins)],'actual':[v['status'],v['time']['status'],v['cash_status'],v['minimum_reserve_margin_minor']]})
            ex=sorted(sorted(x) for x in safe if not any(x<y for y in safe));got=compare(q,hypothesis)['maximal'];maximal_checks+=got==ex
            if got!=ex:failures.append({'vector':i,'hypothesis':hypothesis,'expected_maximal':ex,'actual':got})
    print(json.dumps({'classification':'STRUCTURED_SYNTHETIC_NATIVE_EDF_PLUS_INDEPENDENT_ENUMERATION','example':{'problem':p,'conservative':actual,'hypothesis':hyp,'early_deficit':e,'unknown_capacity':u,'continuous':c},'checks':g,
                      'metrics':{'vectors':384,'subset_scenario_checks':count,'time_agreement':time_checks,'cash_agreement':cash_checks,'unknown_time':unknown_count,'maximal_agreement':maximal_checks,'maximal_total':768,'failures':failures}},indent=2))
if __name__=='__main__':run()
