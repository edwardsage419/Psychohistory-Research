"""Independent arithmetic state model vs SQLite research journal for synthetic lifetimes."""
from shared_journal import Journal
from journal_probe import setup,D,O,denied
from pathlib import Path
import tempfile,random,json

def main():
    failures=[];checks=0;counts={k:0 for k in ('commit','revise','reject','release','refresh','settle','correct')};steps=0
    with tempfile.TemporaryDirectory() as tmp:
        for run in range(12):
            rng=random.Random(505000+run);j,t,c,m=setup(Path(tmp)/f'{run}.sqlite',cash=10000,minutes=60)
            u=j.create_pool(O,t,kind='cash',resource='canonical-account-B',unit='USD',on=None,as_of=D,capacity=4000,source='statement-B',confirmed=True)
            keys=[c,m,u];cap={c:10000,m:60,u:4000};basis={k:1 for k in keys};plans={};acts={};events=3
            def held(exclude=None):
                return {k:sum(p['alloc'].get(k,0) for name,p in plans.items() if name!=exclude and p['status']=='ACTIVE') for k in keys}
            def demand():
                ks=rng.sample(keys,rng.randrange(1,4));return {k:rng.randrange(1,45) if k==m else rng.randrange(1,6001) for k in ks}
            def match():
                observed=j.view(O,t);h=held()
                expected_pools={k:(cap[k],h[k],cap[k]-h[k],h[k]>cap[k],basis[k]) for k in keys}
                actual_pools={k:(v['capacity'],v['held'],v['remaining'],v['overcommitted'],v['basis']) for k,v in observed['pools'].items()}
                actual_plans={k:{i:v[i] for i in ('rev','status','alloc','forecast')} for k,v in observed['plans'].items()}
                return expected_pools==actual_pools and actual_plans==plans and observed['events']==events
            for step in range(64):
                steps+=1;active=[k for k,v in plans.items() if v['status']=='ACTIVE']
                candidates=[(k,ref) for k,ref in acts if acts[(k,ref)]['basis']==basis[k]]
                op=rng.choice(['new','new','revision','release','refresh','settle','correct'])
                if op=='new' or op=='revision' and active:
                    name=f'p{step}' if op=='new' else rng.choice(active);prior=plans.get(name);version=prior['rev'] if prior else 0;allocation=demand();h=held(name)
                    expected=all(cap[k]-h[k]-a>=0 for k,a in allocation.items());offer=j.prepare(O,t,name,version,allocation,D,prior_unused=bool(prior))
                    checks+=1
                    if (offer['status']=='READY')!=expected:failures.append({'run':run,'step':step,'error':'offer status'});continue
                    if expected:
                        j.commit(O,t,offer,True);plans[name]={'rev':version+1,'status':'ACTIVE','alloc':allocation,'forecast':allocation};events+=1;counts['revise' if prior else 'commit']+=1
                    else:
                        old=j.view(O,t);blocked=denied(lambda:j.commit(O,t,offer,True));checks+=1
                        if not blocked or old!=j.view(O,t):failures.append({'run':run,'step':step,'error':'atomic refusal'})
                        counts['reject']+=1
                elif op=='release' and active:
                    name=rng.choice(active);p=plans[name];j.release(O,t,name,p['rev'],confirmed=True,no_actual_use=True);p['rev']+=1;p['status']='RELEASED';events+=1;counts['release']+=1
                elif op=='refresh':
                    k=rng.choice(keys);amount=rng.randrange(0,80) if k==m else rng.randrange(0,12001)
                    j.refresh(O,t,k,basis=basis[k],as_of=D,capacity=amount,source=f'basis{run}_{step}',confirmed=True,actual_basis=True);basis[k]+=1;cap[k]=amount;events+=1;counts['refresh']+=1
                elif op=='settle' and active:
                    name=rng.choice(active);p=plans[name];actual={}
                    for idx,k in enumerate(p['alloc']):
                        val=rng.randrange(0,80) if k==m else rng.randrange(0,8000);ref=f'obs{run}_{step}_{idx}';actual[k]={'amount':val,'ref':ref}
                    j.settle(O,t,name,p['rev'],actual,as_of=D,confirmed=True,closed=True)
                    for k,x in actual.items():
                        cap[k]-=x['amount'];acts[(k,x['ref'])]={'amount':x['amount'],'rev':1,'basis':basis[k]}
                    p['rev']+=1;p['status']='SETTLED';events+=1;counts['settle']+=1
                elif op=='correct' and candidates:
                    k,ref=rng.choice(candidates);a=acts[(k,ref)];val=rng.randrange(0,80) if k==m else rng.randrange(0,8000)
                    j.correct_actual(O,t,k,ref,actual_rev=a['rev'],new_amount=val,confirmed=True);cap[k]+=a['amount']-val;a['amount']=val;a['rev']+=1;events+=1;counts['correct']+=1
                checks+=1
                if not match():failures.append({'run':run,'step':step,'error':'state mismatch'})
    print(json.dumps({'classification':'SYNTHETIC_POST_DEVELOPMENT_INDEPENDENT_ARITHMETIC_STATE_REFERENCE','seeds':12,'steps':steps,'checks':checks,'operation_counts':counts,'failures':failures},indent=2))
if __name__=='__main__':main()
