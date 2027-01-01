"""PF40 2027-01-01 synthetic research NOT_ADMITTED.
PYTHONPATH=check python PF40.py with PF37 dependencies, CG12 #80.
One window. Optional goals X,Y share prerequisite P. Z independent.
Integer cents, 60-minute slots. Fixed mandatory holds, no preference scoring.
"""
from itertools import product
from collections import Counter
from PF37 import funds,Plan,solve
spec={'P':('A',4000,1),'X':('A',6000,1),'Y':('B',7000,1),'Z':('B',4000,2)}
def alternatives(net,hours,busy):
    if net is None or min(net.values())<0:return None
    feasible={frozenset():dict(left=net,minutes=60*(hours-len(busy)),schedule=[])}
    for bits in range(1,8):
        goals=frozenset(g for i,g in enumerate('XYZ') if bits>>i&1)
        tasks=goals|({'P'} if goals&set('XY') else set())
        jobs=[dict(name=g,account=a,cash=c,minutes=60*m,days=['Sun'],
                   after=['P'] if g in 'XY' else []) for g,(a,c,m) in spec.items() if g in tasks]
        w=dict(day='Sun',start=0,end=hours*60,funds=net,busy=[[60*i,60*i+60] for i in busy])
        result=solve(Plan(currency='CNY',windows=[w],jobs=jobs))
        if result['status']=='UNKNOWN':return None
        if result['status']=='SCHEDULED':
            left={a:v-sum(j['cash'] for j in jobs if j['account']==a) for a,v in net.items()}
            feasible[goals]=dict(left=left,minutes=60*(hours-len(busy))-sum(j['minutes'] for j in jobs),schedule=result['schedule'])
    return {g:r for g,r in feasible.items() if not any(g<h for h in feasible)}

def oracle(a,b,h,blocked):
    # Enumerate timelines directly, idle allowed. No solver calls.
    possible=set()
    for seq in product('_PXYZ',repeat=h):
        if any(seq[i]!='_' for i in blocked):continue
        p,x,y,z=[seq.count(k) for k in 'PXYZ']
        if max(p,x,y)>1 or z not in (0,2) or z and 'ZZ' not in ''.join(seq):continue
        if p!=bool(x or y) or any(k in seq and seq.index(k)<seq.index('P') for k in 'XY'):continue
        if 40*p+60*x<=a and 70*y+20*z<=b:possible.add(frozenset(seq)&set('XYZ'))
    return {g for g in possible if not any(g<h for h in possible)}

def delta(first,second,choices):
    x,y=choices[first],choices[second]
    return dict(gain=sorted(second-first),give_up=sorted(first-second),
        extra_cents={k:x['left'][k]-y['left'][k] for k in x['left']},
        extra_minutes=x['minutes']-y['minutes'])

if __name__=='__main__':
    counts=Counter()
    for a,b,h,block in product((30,40,99,100),(39,40,70,110),(3,4,5),(False,True)):
        busy=[1] if block else []
        paid=('spent','A',-2000,'settled',None)
        events=[paid,paid,('refund','A',1000,'pending','spent')]
        net=funds({'A':a*100+3000,'B':b*100},events,{'A':1000,'B':0})
        out=alternatives(net,h,busy)
        assert set(out)==oracle(a,b,h,busy)
        counts[len(out) if any(out) else 0]+=1
    print(counts)
    options=alternatives({'A':10000,'B':11000},4,[])
    print(sorted(''.join(sorted(k)) for k in options))
    print(delta(frozenset('XY'),frozenset('YZ'),options))
# Results: no goal 23, one maximal set 46, two 25, three 2. 96/96 set matches.
