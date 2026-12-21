"""Independent direct integer arithmetic vs PF1 shared-resource solver.
Structured synthetic vectors; never counts as language or independent heldout evaluation.
"""
import json,random,time
from pf_contract import Anchor,Pool,Fact,Snapshot,evaluate,compare
from itertools import combinations

def oracle(cap,mandatory,demands,subset):
    spent=mandatory[0]+sum(demands[i][0] for i in subset)
    minimum=mandatory[1]+sum(demands[i][1] or 0 for i in subset)
    unknown=any(demands[i][1] is None for i in subset)
    cash=cap[0]-spent; upper_time=cap[1]-minimum
    status='INSUFFICIENT' if cash<0 or upper_time<0 else 'UNKNOWN' if unknown else 'FEASIBLE'
    return status,[cash,cash],[None if unknown else upper_time,upper_time]

def state(cap,mandatory,demands,pending):
    a=Anchor.make('fictional vector','fictional vector')
    cp=Pool('self','cash','yuan_local','cash');tp=Pool('self','time','min','time')
    f=[Fact('cash','opening',cp,0,cap[0],cap[0],a),Fact('time','capacity',tp,0,cap[1],cap[1],a),
       Fact('commcash','committed',cp,0,mandatory[0],mandatory[0],a),Fact('commtime','committed',tp,0,mandatory[1],mandatory[1],a),
       Fact('refund','pending',cp,0,pending,pending,a)]
    for i,(cost,dur) in enumerate(demands):
        f += [Fact(f'c{i}','demand',cp,0,cost,cost,a,plan=str(i)),Fact(f't{i}','demand',tp,0,dur or 0,dur,a,plan=str(i))]
    return Snapshot(tuple(f),1)

def main():
    rng=random.Random(31031221);t0=time.perf_counter();vectors=1024;cases=0;maximal_checks=0;fail=[];unknown=0;pending_invariance=0
    for v in range(vectors):
        n=2+v%3;cap=(rng.randrange(0,2001),rng.randrange(0,721));mandatory=(rng.randrange(0,601),rng.randrange(0,361))
        demands=[(rng.randrange(0,751),None if v%4==0 and i==0 else rng.randrange(0,361)) for i in range(n)]
        p=rng.randrange(0,10001);s=state(cap,mandatory,demands,p);s0=state(cap,mandatory,demands,0)
        safe=[]
        for mask in range(1<<n):
            subset=[i for i in range(n) if mask>>i&1];selected=list(map(str,subset))
            exp=oracle(cap,mandatory,demands,subset);actual=evaluate(s,selected)
            rows={r['pool']['kind']:r['slack'] for r in actual['rows']};got=(actual['status'],rows['cash'],rows['time'])
            cases+=1;unknown+=exp[0]=='UNKNOWN'
            if exp[0]=='FEASIBLE':safe.append(set(selected))
            if got!=exp:fail.append({'vector':v,'subset':selected,'expected':exp,'actual':got})
            zero=evaluate(s0,selected)
            if zero['status']==actual['status'] and [r['slack'] for r in zero['rows']]==[r['slack'] for r in actual['rows']]:pending_invariance+=1
        expected=sorted(sorted(x) for x in safe if not any(x<y for y in safe));got=compare(s)['maximal_guaranteed_feasible']
        maximal_checks+=expected==got
        if got!=expected:fail.append({'vector':v,'maximal_expected':expected,'maximal_actual':got})
    print(json.dumps({'classification':'STRUCTURED_SYNTHETIC_DIRECT_ARITHMETIC_REFERENCE','seed':31031221,'vectors':vectors,'subset_checks':cases,'unknown_outcomes':unknown,
                      'maximal_checks_passed':maximal_checks,'pending_amount_invariance':pending_invariance,'failures':fail,'elapsed_seconds':round(time.perf_counter()-t0,3)},indent=2))
if __name__=='__main__': main()
