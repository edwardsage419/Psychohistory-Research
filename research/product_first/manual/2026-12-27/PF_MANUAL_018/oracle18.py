"""Author-side direct enumeration, independently implemented from DFS. Public synthetic."""
import json,itertools,time
from pathlib import Path
from replan import solve_domains
names=('a','b','c');H=5
def ref(ds,length,old,move,edges):
    best=None;assignment=None;ignore=False
    for vals in itertools.product(*(ds[k] for k in names)):
        d=dict(zip(names,vals));blocks=[set(range(d[k],d[k]+length[k])) for k in names]
        if any(blocks[i]&blocks[j] for i in range(len(names)) for j in range(i)):continue
        ignore=True
        if any(d[a]+length[a]>d[b] for a,b in edges):continue
        changed=[k for k in move if old[k] is not None and d[k]!=old[k]]
        cost=(len(changed),sum(abs(d[k]-old[k]) for k in changed),vals)
        if best is None or cost<best:best=cost;assignment=d
    return best,assignment,ignore
def main():
    cases=matches=feasible=0;false_ignore=fixed_miss=0;fail=[];begin=time.perf_counter()
    edge_sets=[[],[('a','b')],[('b','a')],[('a','b'),('b','c')],[('a','c'),('b','c')],[('c','a'),('a','b')],[('a','b'),('b','a')]]
    windows=[((0,5),(0,5),(0,5)),((0,3),(1,5),(2,5)),((1,5),(0,4),(0,3))]
    blocked=[set(),{0},{1},{2},{3},{4},{0,4},{1,3}]
    for lens,win,blk,pat,edge in itertools.product(itertools.product((1,2),repeat=3),windows,blocked,range(8),edge_sets):
        length=dict(zip(names,lens));d={};old={};mo=set()
        for i,k in enumerate(names):
            lo,hi=win[i];legal=[a for a in range(lo,hi-length[k]+1) if not set(range(a,a+length[k]))&blk]
            if pat&(1<<i):
                mo.add(k);old[k]=None if (i+pat)%3==0 else (i+pat)%H;d[k]=legal
            else:
                old[k]=(i+pat)%H;d[k]=[old[k]] if old[k] in legal else []
        exp,places,ig=ref(d,length,old,mo,edge);got=solve_domains(d,length,old,mo,edge);cases+=1
        ok=(got['status']=='INFEASIBLE' and got['optimal'] and got['placements'] is None) if places is None else (got['status']=='FEASIBLE' and got['optimal'] and got['placements']==places and got['objective']==dict(moved=exp[0],shift_slots=exp[1]))
        matches+=int(ok);feasible+=int(places is not None);false_ignore+=int(places is None and ig)
        fixed_miss+=int(places is not None and any(old[k] is None or places[k]!=old[k] for k in names))
        if not ok and len(fail)<20:fail.append(dict(domains=d,length=length,previous=old,movable=sorted(mo),edges=edge,expected=places,actual=got))
    out=dict(classification='SAME_AUTHOR_INDEPENDENT_IMPLEMENTATION_SYNTHETIC_GRID',checks=cases,matches=matches,feasible=feasible,infeasible=cases-feasible,ignore_precedence_false_feasible=false_ignore,old_fixed_schedule_no_witness_despite_feasible=fixed_miss,elapsed_seconds=round(time.perf_counter()-begin,6),failures=fail)
    Path(__file__).with_name('oracle_results.json').write_text(json.dumps(out,indent=2));print(json.dumps(out,indent=2));assert cases==matches
if __name__=='__main__':main()
