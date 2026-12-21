"""Independent public generated state machine: arithmetic+explicit free slots.
No native solver, Registry, Portfolio internal projection, or SQL as reference.
Witness timing is accepted only after independent feasibility and consistency checks.
"""
from dataclasses import dataclass
import random,time,json
from tempfile import TemporaryDirectory
from pathlib import Path
from atomic_portfolio import Portfolio,Blocked
from canonical_plan import Registry
from identity_dependency_probe import bind,define,m,plan

class Reference:
    def __init__(self,opening,costs,horizon):
        self.opening=opening;self.costs=costs;self.horizon=horizon;self.now=0;self.bundles={};self.actual={}
    def held(self,exclude=None):
        return [(bid,t,f['slot']) for bid,b in self.bundles.items() if bid!=exclude for t,f in b['items'].items() if f['status']=='HELD']
    def amounts(self,exclude=None):
        held=self.held(exclude);cash_held=sum(self.costs[t] for _,t,_ in held)
        actual=sum(a['cost'] for a in self.actual.values())
        time_h=[sum(60 for _,_,s in held if s==k) for k in range(self.horizon)]
        time_a=[sum(a['minutes'] for a in self.actual.values() if a['slot']==k) for k in range(self.horizon)]
        return dict(cash_open=self.opening,cash_held=cash_held,cash_actual=actual,cash_remaining=self.opening-cash_held-actual,
                    time_held=time_h,time_actual=time_a,time_remaining=[60-a-b for a,b in zip(time_h,time_a)])
    def expect(self,bid,tasks,revision,unused):
        b=self.bundles.get(bid)
        if not b:
            if revision!=0 or unused:return 'UNKNOWN',None,[]
        elif b['revision']!=revision or not unused or b['status']!='ACTIVE' or any(f['status']!='HELD' or f['slot']<self.now for f in b['items'].values()):
            return 'UNKNOWN',None,[]
        pending=set(tasks)-self.actual.keys()
        if pending & {t for _,t,_ in self.held(bid)}:return 'UNKNOWN',None,[]
        if not pending:return 'NO_NEW_COMMITMENT',None,[]
        a=self.amounts(bid);free=[k for k in range(self.now,self.horizon) if not a['time_held'][k] and not a['time_actual'][k] and a['time_remaining'][k]>=60]
        cost=sum(self.costs[t] for t in pending)
        if a['cash_remaining']<cost or min(a['time_remaining'])<0 or len(free)<len(pending):return 'INFEASIBLE',None,[]
        return 'READY',cost,free
    def accept(self,bid,rev,offer,tasks,cost,free):
        items=offer['body']['items'];pending=set(tasks)-self.actual.keys()
        assert set(items)==pending and offer['body']['cash_cost']==cost
        slots=[]
        for t,x in items.items():
            f=x['forecast'];assert f['cost']==self.costs[t] and f['end']==f['start']+1 and f['start'] in free
            slots.append(f['start'])
        assert len(slots)==len(set(slots))
        self.bundles[bid]={'revision':rev+1,'status':'ACTIVE','items':{t:{'slot':x['forecast']['start'],'status':'HELD'} for t,x in items.items()}}
    def cancel(self,bid):
        b=self.bundles[bid];b['revision']+=1;b['status']='CANCELED'
        for f in b['items'].values():
            if f['status']=='HELD':f['status']='CANCELED'
    def settle(self,bid,t,cost,minutes):
        b=self.bundles[bid];f=b['items'][t];self.actual[t]={'cost':cost,'minutes':minutes,'slot':f['slot'],'revision':1}
        b['revision']+=1;f['status']='SETTLED'
        if all(x['status']=='SETTLED' for x in b['items'].values()):b['status']='SETTLED'
    def correct(self,t,cost,minutes):
        a=self.actual[t];a.update(cost=cost,minutes=minutes,revision=a['revision']+1)

def main():
    seed=2026122107;rng=random.Random(seed);F=64;steps=40;out=[];status_counts={};ops={};oracle_checks=0;t0=time.perf_counter()
    with TemporaryDirectory() as td:
        for i in range(F):
            horizon=6;opening=rng.randint(20,70);refs=[f't{j}' for j in range(5)];costs={t:rng.randint(5,22) for t in refs}
            r=Registry('ownerA');bind(r,'cashA','account');bind(r,'calA','calendar')
            for t in refs:bind(r,t,'task');define(r,t,[m(costs[t],1,0,horizon)]);plan(r,'p'+t,{'local':t})
            p=Portfolio(Path(td)/f'f{i}.sqlite');tok=p.bootstrap(r,'cashA','calA','fiction',opening,60,[60]*horizon,True);ref=Reference(opening,costs,horizon);owner='ownerA';nextbundle=0
            for j in range(steps):
                v=p.view(owner,tok);g=v['generation'];operation=rng.choice(['new','new','replace','cancel','advance','settle','correct','stale'])
                verdict='SKIP';changed=False
                try:
                    if operation in ('new','replace'):
                        if operation=='new':
                            bid=f'b{nextbundle}';nextbundle+=1;rev=0;unused=False
                        else:
                            eligible=[bid for bid,b in ref.bundles.items() if b['status']=='ACTIVE']
                            if not eligible:raise LookupError
                            bid=rng.choice(eligible);rev=ref.bundles[bid]['revision'];unused=True
                        tasks=rng.sample(refs,rng.randint(1,3));expected,cost,free=ref.expect(bid,tasks,rev,unused)
                        quote=p.preview(owner,tok,bid,rev,{'p'+t:1 for t in tasks},prior_unused=unused);verdict=quote['status'];assert verdict==expected,(i,j,expected,quote)
                        oracle_checks+=1;status_counts[verdict]=status_counts.get(verdict,0)+1
                        if verdict=='READY':
                            # Independently verify all items then commit; model uses that verified chosen allocation.
                            ref.accept(bid,rev,quote,tasks,cost,free);p.commit(owner,tok,quote,True);changed=True
                    elif operation=='cancel':
                        eligible=[bid for bid,b in ref.bundles.items() if b['status']=='ACTIVE']
                        if not eligible:raise LookupError
                        bid=rng.choice(eligible);b=ref.bundles[bid];ok=all(x['status']!='HELD' or x['slot']>=ref.now for x in b['items'].values())
                        try:p.cancel(owner,tok,g,bid,b['revision'],True,True);actual=True
                        except Blocked:actual=False
                        assert actual==ok;verdict='ACCEPT' if actual else 'REJECT';oracle_checks+=1
                        if ok:ref.cancel(bid);changed=True
                    elif operation=='advance':
                        if ref.now==horizon:raise LookupError
                        now=ref.now+1;p.advance(owner,tok,g,now,True);ref.now=now;verdict='ACCEPT';changed=True;oracle_checks+=1
                    elif operation=='settle':
                        held=[(bid,t,slot) for bid,t,slot in ref.held() if slot<ref.now]
                        if not held:raise LookupError
                        bid,t,slot=rng.choice(held);cost=max(0,costs[t]+rng.randint(-6,9));minutes=rng.randint(1,85)
                        p.settle(owner,tok,g,bid,ref.bundles[bid]['revision'],t,cost,{str(slot):minutes},slot,slot+1,['bank','receipt'+t],'obs'+t,'fictional verified',True,True)
                        ref.settle(bid,t,cost,minutes);verdict='ACCEPT';changed=True;oracle_checks+=1
                    elif operation=='correct':
                        if not ref.actual:raise LookupError
                        t=rng.choice(list(ref.actual));a=ref.actual[t];slot=a['slot'];cost=max(0,a['cost']+rng.randint(-4,7));minutes=rng.randint(1,85)
                        p.correct(owner,tok,g,t,a['revision'],cost,{str(slot):minutes},slot,slot+1,['bank','receipt'+t],'obs'+t,'fictional correction',True)
                        ref.correct(t,cost,minutes);verdict='ACCEPT';changed=True;oracle_checks+=1
                    else:
                        try:p.cancel(owner,tok,g-1,'not_existing',1,True,True);raise AssertionError('stale accepted')
                        except Blocked:verdict='REJECT';oracle_checks+=1
                except LookupError:pass
                a=p.view(owner,tok);same=a['amounts']==ref.amounts() and a['generation']==g+int(changed)
                independent_held=sorted(ref.held());actual_held=sorted((bid,t,x['forecast']['start']) for bid,b in a['state']['bundles'].items() for t,x in b['items'].items() if x['status']=='HELD')
                same=same and independent_held==actual_held and len({t for _,t,_ in actual_held})==len(actual_held) and set(ref.actual)==set(a['state']['actuals'])
                same=same and all(p.feedback(owner,tok,t)['actual_revision']==x['revision'] and p.feedback(owner,tok,t)['actual_cost']==x['cost'] and p.feedback(owner,tok,t)['actual_minutes']==x['minutes'] for t,x in ref.actual.items())
                if not same:raise AssertionError((i,j,operation,a['amounts'],ref.amounts()))
                ops[operation]=ops.get(operation,0)+int(verdict!='SKIP')
                out.append([i,j,operation,verdict,int(changed),a['amounts']['cash_remaining'],int(same)])
            assert len(p.events(owner,tok))==p.view(owner,tok)['generation']+1
    print(json.dumps({'classification':'PUBLIC_GENERATED_STATE_MACHINE_INDEPENDENT_ARITHMETIC_AND_EXHAUSTIVE_FREE_SLOT_COUNT','seed':seed,'fixtures':F,'steps':len(out),'non_skipped':sum(x[3]!='SKIP' for x in out),'skipped':sum(x[3]=='SKIP' for x in out),'independent_operation_decisions':oracle_checks,'state_and_feedback_matches':sum(x[-1] for x in out),'accepted_writes':sum(x[4] for x in out),'offer_status_counts':status_counts,'operations':ops,'elapsed_seconds':round(time.perf_counter()-t0,3),'row_columns':['fixture','step','operation','verdict','changed','cash_remaining','matched'],'rows':out},separators=(',',':')))
if __name__=='__main__':main()
