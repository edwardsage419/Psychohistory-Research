# Cross-plan factor dependency and bounded replanning
2026-11-29. Fixed main 32ce3c01564d0340f606b24b8d235bb7fe6310e5; v3.2 blob 7cee2ec8e740ef3b89c0b5d4b2fc7336fac19b85, sync blob 26c4d946e48f01858fb8e8c2cb06e4f7ba91bf05. Recent 20 commits and 16 open PRs checked. New draft PR64 head 0e485ec731c37e3f9bf886917ce1d99728187989; its description reports joint resource and limited policy paths, but persistent cross-revision continuation remains a gap. No native re-execution. Handoff and dependency replan search returned empty; unique handoff and full dedup unverified. Companion rolling-suffix-dependency-cache. Narrow complementary study of structural factor changes, not a new general optimization algorithm.

## Contract
Six binary prospective tasks, three initial pairs, local cash and slot constraints, prerequisite implication and confirmed mandatory tasks 0 and 4. A factor scope is the set of variables it constrains. Rebuild connected components from every current factor. A component cache key includes variable identities and exact local factors; compute Cartesian product of feasible component masks. If every factor is contained in one component, each combined assignment satisfies every factor iff its local assignments do. This establishes exact decomposition for a fully supplied finite factor model. It does not establish completeness of extracted natural language constraints. Adding a shared resource or prerequisite may merge components; removing a factor may split them. Old partition alone is not a valid cache key. Exact cached internal results have no publication authority and do not convey permission to retain or reuse private information. Native host must independently qualify complete scope, units, identities, consent, inputs and revision.
Reference directly checks all 64 assignments as sets, no component reuse. Weak comparator intentionally fixes the old partition and discards newly crossing factors; this is not a measured product defect. Inclusion-maximal masks are displayed as optional alternatives only in this binary completion model, not a general Pareto frontier over costs or personal utility. No scalar preference, temporal scheduling, causal inference, uncertainty, actual ledger, real user or independent acceptance. All grid configurations researcher-selected and synthetic. Enumeration counts exclude graph traversal, factor checks, Cartesian join, output serialization and memory. No latency claim or general minimum replan proof; large connected components and outputs can be exponential. No training, method admission, merge, deployment or added expense.

## Executed Python result
432 grids x eight variants = 3456 exact complete feasible-set matches for warm/cold/reference. 1784 feasible configuration-revisions, 68 with multiple inclusion-maximal masks. Warm local assignment enumerations 98496 vs cold 112320, reduction 13824 (12.3077%); 3456 local cache hits. Weak wrong set 972, false feasibility 536, inadmissible masks summed across configurations 2949 (not distinct real decisions). Per variant (checks always 432): initial warm/cold 5184/5184; local budget 1728/5184; bridge 6912/8640, 224 false feasible; shared 27648/27648, 312 false feasible; remove bridge 27648/27648; optional tradeoff 27648/27648 with 68 multi-maximal; restore 0/5184; new hard 1728/5184. All other variants zero weak false feasibility; some still include invalid assignments. The shared variant is structurally impossible because the bridge forces selection of 2 in addition to mandatory 0 and 4 while shared cap is 2. Next: connect factor extraction completeness, committed resource ledger, compressed separators and bounded publication to native host. No changes to current product or prior frozen results.

## Reproducer
```python
"""Synthetic six-job factor decomposition; standard library only."""
from itertools import product
from collections import Counter
import json

# Factor: (kind, scope, parameters). All variables are binary prospective jobs.
def valid(f,m):
    kind, ids, args=f
    x=[(m>>i)&1 for i in ids]
    if kind=='budget': return sum(a*b for a,b in zip(x,args[:-1]))<=args[-1]
    if kind=='requires': return x[0]<=x[1]
    if kind=='hard': return x[0]==1
    raise ValueError(kind)

def components(fs):
    groups=[{i} for i in range(6)]
    for _,ids,_ in fs:
        s=set(ids); touched=[g for g in groups if g&s]
        groups=[g for g in groups if not g&s]+[set.union(s,*touched)]
    return sorted(tuple(sorted(g)) for g in groups)

def solve(fs,cache,stats,old_groups=None):
    groups=components(fs) if old_groups is None else old_groups
    rows=[0]
    for g in groups:
        # A weak comparator retains original components, omitting cross-component factors.
        local=tuple(sorted(f for f in fs if set(f[1])<=set(g)))
        key=(g,local)
        if key not in cache:
            vals=[]
            for bits in product((0,1),repeat=len(g)):
                stats['assignments']+=1
                m=sum(b<<i for b,i in zip(bits,g))
                if all(valid(f,m) for f in local): vals.append(m)
            cache[key]=vals
        else: stats['hits']+=1
        rows=[a|b for a in rows for b in cache[key]]
    return set(rows)

def reference(fs):
    # Independent direct set formulation, no component or local cache.
    result=set()
    for selected in (set(i for i in range(6) if mask&(1<<i)) for mask in range(64)):
        ok=True
        for kind,ids,args in fs:
            if kind=='budget': ok &= sum(cost for i,cost in zip(ids,args) if i in selected)<=args[-1]
            elif kind=='requires': ok &= ids[0] not in selected or ids[1] in selected
            elif kind=='hard': ok &= ids[0] in selected
        if ok: result.add(sum(1<<i for i in selected))
    return result

def maximal(s):
    return {x for x in s if not any(x!=y and x&y==x for y in s)}

def run():
    total=Counter(); by={}
    for ca,cb,cc,ha,hb,hc,cost in product(range(1,4),range(1,4),range(1,4),(1,2),(1,2),(1,2),(1,2)):
        fs=[]
        for j,(cap,h) in enumerate(zip((ca,cb,cc),(ha,hb,hc))):
            ids=(2*j,2*j+1)
            fs += [('budget',ids,(cost,1,cap)),('budget',ids,(1,1,h)),('requires',(ids[1],ids[0]),())]
        fs += [('hard',(0,),()),('hard',(4,),())]
        fs=tuple(fs); warm={}; old=components(fs); total['grids']+=1
        bridge=('requires',(4,3),())
        shared=('budget',(0,2,4),(1,1,1,2))
        variants=[('initial',fs),('local_budget', (('budget',(0,1),(cost,1,ca+1)),)+fs[1:]),
                  ('bridge',fs+(bridge,)),('shared',fs+(bridge,shared)),('remove_bridge',fs+(shared,)),
                  ('optional_tradeoff',fs+(('budget',(1,3,5),(1,1,1,1)),)),('restore',fs),('new_hard',fs+(('hard',(3,),()),))]
        for name,q in variants:
            st=Counter(); cold=Counter(); w=solve(q,warm,st); c=solve(q,{},cold); ref=reference(q)
            assert w==c==ref,(name,q,w,c,ref)
            assert maximal(w)==maximal(ref)
            weak=solve(q,{},Counter(),old)
            assert ref<=weak
            row=by.setdefault(name,Counter())
            for dst in (row,total):
                dst['checks']+=1; dst['warm_assignments']+=st['assignments']; dst['cold_assignments']+=cold['assignments']; dst['hits']+=st['hits']
                dst['weak_unsafe_masks']+=len(weak-ref);dst['weak_false_feasible']+=bool(weak) and not ref
                dst['weak_wrong_set']+=weak!=ref;dst['feasible']+=bool(ref)
                dst['multi_frontier']+=len(maximal(ref))>1
    return {'total':dict(total),'by_revision':{k:dict(v) for k,v in by.items()}}
if __name__=='__main__': print(json.dumps(run(),indent=2,sort_keys=True))
```
