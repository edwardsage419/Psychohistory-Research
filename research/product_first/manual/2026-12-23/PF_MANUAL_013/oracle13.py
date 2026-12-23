"""Independent rational sampling of affine lower envelope + live generated cases.
Only public synthetic mechanism comparison, not independent evaluation data."""
from fractions import Fraction
from itertools import product,combinations
from random import Random
from tempfile import TemporaryDirectory
from pathlib import Path
from probe13 import host,start,binding,NOW
from option_trial import optimal_intervals,OptionGateway
import json,time

def affine_oracle(rows,lo,hi):
    knots={Fraction(lo),Fraction(hi)}
    for a,b in combinations(rows,2):
        d=a['minutes']-b['minutes']
        if d:
            w=Fraction(60*(b['minor']-a['minor']),d)
            if lo<=w<=hi:knots.add(w)
    ss=sorted(knots);samples=set(ss)|{(a+b)/2 for a,b in zip(ss,ss[1:])}
    winners={}
    for w in sorted(samples):
        costs=[60*r['minor']+w*r['minutes'] for r in rows];best=min(costs)
        for r,c in zip(rows,costs):
            if c==best:winners.setdefault(r['id'],[]).append(w)
    return {n:[[min(v).numerator,min(v).denominator],[max(v).numerator,max(v).denominator]] for n,v in winners.items()}

def envelope_cases():
    # Known constructed boundary: middle line optimal only in interior;
    # exact tie-only, identical lines, fractional crossing and rate zero.
    specials=[
      ([(200,480),(400,240),(700,120)],0,300),
      ([(100,180),(200,120),(300,60)],100,100),
      ([(100,60),(100,60),(100,120)],0,100),
      ([(13,90),(14,45),(20,15)],0,15),
      ([(0,120),(0,60),(1,15)],0,0),
      ([(400,180),(500,120),(600,60)],0,300),
    ];rng=Random(20261223)
    for _ in range(512):
        n=rng.randrange(2,5);a=rng.randrange(0,201);b=rng.randrange(a,301)
        specials.append(([(rng.randrange(0,501),rng.randrange(1,25)*15) for _ in range(n)],a,b))
    for pairs,lo,hi in specials:
        yield [dict(id=str(i),minor=c,minutes=t) for i,(c,t) in enumerate(pairs)],lo,hi

def resource_oracle(a,b,res,transfer,arr,rate):
    # Two independently chosen plans: reading A cost20 duration120,
    # writing B cost30 duration60, one shared contiguous 120min horizon.
    # Conditional transfer B→A at minute0, receipt minute15 or60.
    def feasible(plan,scenario):
        account,amount,length=plan
        for start in range(0,120-length+1,15):
            bal={'A':a,'B':b};floors={'A':res,'B':0};ev=[(start,account,-amount)]
            if scenario and transfer:ev.extend([(0,'B',-transfer),(arr,'A',transfer)])
            passed=all(bal[k]>=floors[k] for k in bal)
            for _,k,delta in sorted(ev,key=lambda x:(x[0],x[2]>=0)):
                bal[k]+=delta;passed &= bal[k]>=floors[k]
            if passed:return True
        return False
    def keep(scenario):
        costs={'甲':60*20+rate*120,'乙':60*30+rate*60};states={n:feasible(p,scenario) for n,p in [('甲',('A',20,120)),('乙',('B',30,60))]}
        eligible={n:c for n,c in costs.items() if states[n]};best=min(eligible.values()) if eligible else None
        return dict(states={n:'FEASIBLE' if z else 'INFEASIBLE' for n,z in states.items()},keep=sorted(n for n,c in eligible.items() if c==best))
    return [keep(False),keep(True) if transfer else None]

def host_grid():
    for a,b,res,transfer,arr,rate in product([19,20,50],[29,40],[0,1],[0,10],[15,60],[5,10,15]):
        if not transfer and arr==60:continue
        text=f'本周我有100人民币和2小时，阅读要20人民币和2小时，写作要30人民币和1小时，A账户余额{a}人民币，B账户余额{b}人民币，A账户保留{res}人民币，B账户保留0人民币，阅读从A账户付款，写作从B账户付款，今天10点到12点有空，只用上述账户，各任务开始时付款，按列出时段试算，仅试算列出的新任务和事项，方案甲包含阅读，方案乙包含写作，这些方案互斥只选一个，收益按同一口径0到100分，方案甲收益80分，方案乙收益80分，每省1小时愿意多花{rate}人民币'
        if transfer:text+=f'，计划今天10点从B账户转{transfer}人民币到A账户今天{"10:15" if arr==15 else "11点"}到账'
        yield text+'，这些方案怎么选？',resource_oracle(a,b,res,transfer,arr,rate)

def main():
    er=[];hr=[];t=time.perf_counter()
    for p,lo,hi in envelope_cases():
        expected=affine_oracle(p,lo,hi);actual=optimal_intervals(p,lo,hi)
        er.append(dict(plans=p,lo=lo,hi=hi,expected=expected,actual=actual,match=actual==expected))
    with TemporaryDirectory() as d:
        h=host(d,[NOW]);g=OptionGateway(h)
        for s,expected in host_grid():
            v=start(h,s);z=g.review(binding(v));p=z.get('preview',{});actual=[]
            for k in ('base','conditional'):
                actual.append(dict(states={r['id']:r[k] for r in p.get('rows',[])},keep=sorted(p[k]['retained'])) if p.get(k) else None)
            hr.append(dict(text=s,status=z['status'],reason=z.get('reason'),expected=expected,actual=actual,match=z['status']=='REVIEW_REQUIRED' and actual==expected))
    res=dict(classification='PUBLIC_GENERATED_MECHANISM_ONLY',affine_count=len(er),affine_matches=sum(r['match'] for r in er),host_count=len(hr),host_matches=sum(r['match'] for r in hr),seconds=time.perf_counter()-t,failures=[r for r in er+hr if not r['match']],affine_rows=er,host_rows=hr)
    Path(__file__).with_name('oracle_results.json').write_text(json.dumps(res,ensure_ascii=False,indent=2))
    print(json.dumps({k:v for k,v in res.items() if k not in ('affine_rows','host_rows')},ensure_ascii=False,indent=2))
if __name__=='__main__':main()
