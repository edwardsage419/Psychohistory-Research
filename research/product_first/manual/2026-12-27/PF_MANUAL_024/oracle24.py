"""Separate direct evaluations, interval-corner and missing-field arithmetic. Synthetic only."""
from itertools import combinations,product
from pathlib import Path
import json
from workspace24 import preference,aggregate
from case24 import pref,item

def main():
    ids=['a','b','c'];subsets=[list(c) for n in range(4) for c in combinations(ids,n)]
    intervals=[([0,0],[0,0]),([1,3],[0,2]),([2,2],[1,4]),([0,4],[2,2])]
    cases=0;pairs=0;corner_evals=0;bad=[]
    for tuples in product(intervals,repeat=3):
        prefs=pref(ids,[v[0] for v in tuples],[v[1] for v in tuples])
        for feasibility in (subsets,[[],['a'],['b'],['c'],['a','b']],[[],['a','b'],['a','c'],['b','c']]):
            rows=[dict(tasks=s,status='FEASIBLE_FOR_LISTED_TOTALS' if s in feasibility else 'INSUFFICIENT') for s in subsets]
            a=preference(rows,ids,prefs);reported={(tuple(x['a']),tuple(x['b'])):x['difference'] for x in a['pairwise']}
            bounds={}
            # Full scores calculated afresh at each independent corner, rather than pairwise cancellation.
            for nums in product(*[x for pair in tuples for x in pair]):
                sc={tuple(s):sum(nums[2*i] if k in s else -nums[2*i+1] for i,k in enumerate(ids)) for s in feasibility}
                for x in feasibility:
                    for y in feasibility:
                        if x==y:continue
                        z=(tuple(x),tuple(y));d=sc[tuple(x)]-sc[tuple(y)]
                        bounds[z]=[min(bounds.get(z,[d,d])[0],d),max(bounds.get(z,[d,d])[1],d)]
                corner_evals+=1
            expected={tuple(x) for x in feasibility if all(x==y or bounds[(tuple(x),tuple(y))][0]>=0 for y in feasibility)}
            ok=bounds==reported and expected=={tuple(x) for x in a['conditional_weak_best']}
            cases+=1;pairs+=len(bounds)
            if not ok:bad.append(dict(tuples=tuples,feasible=feasibility))
    # Bounded small numerical completions of omitted nonnegative quantities.
    known_cases=0;completions=0;arith_bad=[]
    for c,m,a,b in product((None,0,1,3),repeat=4):
        f={'dimensions':['cash_minor'],'capacity':{'cash_minor':c},'mandatory':{'cash_minor':m},'items':[item('a','甲',a),item('b','乙',b)]}
        z=aggregate(f,['a','b']);all_status=[]
        for cap,mand,u,v in product(*[range(4) if x is None else [x] for x in (c,m,a,b)]):
            all_status.append(mand+u+v<=cap);completions+=1
        # With all completions within the chosen small domain, a hard gap is sound; full feasible requires all exact.
        ok=(z['status']!='INSUFFICIENT' or not any(all_status)) and (z['status']!='FEASIBLE_FOR_LISTED_TOTALS' or all(all_status) and None not in (c,m,a,b))
        known_cases+=1
        if not ok:arith_bad.append(dict(c=c,m=m,a=a,b=b,status=z['status']))
    result=dict(preference_cases=cases,preference_pairs=pairs,corner_evaluations=corner_evals,preference_pass=cases-len(bad),
        incomplete_resource_cases=known_cases,completion_checks=completions,incomplete_resource_pass=known_cases-len(arith_bad),failures=bad+arith_bad)
    Path(__file__).with_name('oracle24.json').write_text(json.dumps(result,ensure_ascii=False,indent=2))
    print(result);assert not result['failures']
if __name__=='__main__':main()
