"""Independent full Cartesian enumeration, all modes and offsets, no native DP.
Public generated development checks, independent computational method only.
"""
from canonical_plan import *
from identity_dependency_probe import bind,define,m,plan,calc
import itertools,random,time

def exhaustive(problem):
    possible=[]
    for task in problem.tasks:
        options=[]
        for mode in task.modes:
            for start in range(mode.release,mode.deadline-mode.duration+1):
                options.append((mode.cost,start,start+mode.duration,mode.mode_id))
        possible.append(options)
    best=None
    for choices in itertools.product(*possible):
        occupied=set(problem.fixed_slots);cost=0;timing={};valid=True
        for task,(amount,start,end,mid) in zip(problem.tasks,choices):
            slots=set(range(start,end))
            if occupied&slots:valid=False;break
            occupied|=slots;cost+=amount;timing[task.task_id]=(start,end,mid)
        if not valid or cost>problem.budget:continue
        if any(timing[p][1]>timing[t.task_id][0] for t in problem.tasks for p in t.predecessors):continue
        if best is None or cost<best:best=cost
    return best

def witness_valid(problem,result):
    if result['status']!='FEASIBLE':return result['placements']==[] and result['cost'] is None
    tasks={t.task_id:t for t in problem.tasks};seen={};occupied=set(problem.fixed_slots);cost=0
    for x in result['placements']:
        ref=x['task_id']
        if ref not in tasks or ref in seen:return False
        modes={m.mode_id:m for m in tasks[ref].modes}
        mode=modes.get(x['mode_id'])
        if not mode:return False
        start,end=x['start'],x['end'];slots=set(range(start,end))
        if not(mode.release<=start<end<=mode.deadline and end-start==mode.duration) or occupied&slots:return False
        occupied|=slots;seen[ref]=(start,end);cost+=mode.cost
    return (seen.keys()==tasks.keys() and cost==result['cost'] and cost<=problem.budget
            and all(seen[p][1]<=seen[t.task_id][0] for t in problem.tasks for p in t.predecessors))

def main():
    seed=2026122106;rng=random.Random(seed);n=640;t0=time.perf_counter();rows=[];mismatches=[]
    feasible=0;solves=0;shared=0
    for i in range(n):
        r=Registry('ownerA');bind(r,'cashA','account');bind(r,'calA','calendar')
        count=rng.randint(1,4);horizon=rng.randint(3,6);refs=[f't{x}' for x in range(count)]
        for ref in refs:bind(r,ref,'task')
        for j,ref in enumerate(refs):
            modes=[]
            for k in range(rng.randint(1,2)):
                release=rng.randrange(horizon);deadline=rng.randint(release+1,horizon)
                modes.append(m(rng.randint(0,9),rng.randint(1,3),release,deadline,f'm{k}'))
            pred=[p for p in refs[:j] if rng.random()<0.35];define(r,ref,modes,pred)
        a=rng.sample(refs,rng.randint(1,count));b=rng.sample(refs,rng.randint(1,count))
        shared+=bool(set(a)&set(b))
        plan(r,'a',{f'x{x}':ref for x,ref in enumerate(a)});plan(r,'b',{f'y{x}':ref for x,ref in enumerate(b)})
        occupied=[(j,j+1) for j in range(horizon) if rng.random()<0.23]
        if occupied and rng.random()<0.4:occupied+=occupied[:1]
        for budget in (rng.randint(0,22),sum(max(x['cost'] for x in t['modes']) for t in r.tasks.values())):
            p,_=compile_problem(r,{'a':1,'b':1},'cashA','calA',horizon,budget,occupied,basis_ref='fixture',scope='NEW_UNRESERVED_OR_RECONCILED_BUNDLE')
            actual=calc(r,budget=budget,horizon=horizon,occupied=occupied,basis='fixture')
            exact=exhaustive(p);match=actual['status']==('FEASIBLE' if exact is not None else 'INFEASIBLE') and actual['cost']==exact
            valid=witness_valid(p,actual);feasible+=exact is not None;solves+=1
            rows.append({'fixture':i,'budget':budget,'expected':exact,'actual':actual['cost'],'status':actual['status'],'match':match,'witness_valid':valid})
            if not match or not valid:mismatches.append(rows[-1])
    out={'classification':'PUBLIC_GENERATED_DEVELOPMENT_COMPUTATIONAL_ORACLE','seed':seed,'fixtures':n,'fixtures_shared_root':shared,'comparisons':solves,'feasible':feasible,'infeasible':solves-feasible,'matched':sum(x['match'] for x in rows),'witness_checks_passed':sum(x['witness_valid'] for x in rows),'mismatches':mismatches,'elapsed_seconds':round(time.perf_counter()-t0,4),'rows':rows}
    print(json.dumps(out,ensure_ascii=False,separators=(',',':')));assert not mismatches
if __name__=='__main__':main()
