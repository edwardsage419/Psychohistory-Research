"""Independent finite Cartesian oracle, no solver helpers used in reference.
All balances and slots synthetic. For this grid every payment is nonpositive
and no pending receipt is a current credit; final balance is sharp cash test.
"""
from portfolio import solve_group,shortlist,SCOPE,CAP_SCOPE,MAX_NODES
from itertools import product
from copy import deepcopy
from datetime import datetime,timedelta,timezone
from pathlib import Path
import json,time
ROOT=Path(__file__).parent
ORIGIN=datetime(2026,12,23,2,tzinfo=timezone.utc)
def stamp(i):return (ORIGIN+timedelta(minutes=15*i)).isoformat(timespec='minutes')
def ints(mask):
 return [[stamp(i),stamp(i+1)] for i in sorted(mask)]
def fixture(a,b,account,masks,durations,reserve,occ,existing,caps,pending):
 basis=dict(id='fictional',scope=SCOPE,cash_cap=caps[0],time_cap=caps[1],cap_scope=CAP_SCOPE,as_of=stamp(0),through=stamp(6),step=15,currency='CNY',calendar='calendar',
  accounts={'A':dict(opening=a,reserve=reserve,basis='source-a',currency='CNY'),'B':dict(opening=b,reserve=0,basis='source-b',currency='CNY')},
  available=[[stamp(0),stamp(6)]],occupied=ints(occ),holds=[],due=[dict(id='due-a',account='A',minor=1,at=stamp(5),scope='UNHELD_MANDATORY_DEBIT')],
  receipts=[dict(id='pending-b',account='B',minor=100,at=stamp(1),kind='PENDING_EXTERNAL_RECEIPT')] if pending else [],transfers=[])
 desc=[]
 for i,(acc,length,mask,cost) in enumerate(zip(('A',account),durations,masks,(2,3),strict=True)):
  k=f't{i}';p=deepcopy({k:v for k,v in basis.items() if k not in ('id','scope','cap_scope','cash_cap','time_cap')})
  p.update(available=ints(mask),occupied=[],due=[],receipts=[],tasks={k:dict(account=acc,minor=cost,minutes=length*15,release=stamp(0),deadline=stamp(6),pay_at='START',scope='NEW_UNCOMMITTED_TASK')},dependencies=[])
  # The source's individual reported balance/reserve are not a current opening basis.
  for x in p['accounts'].values():x['reserve']=0
  desc.append(dict(record=str(i),revision=1,tasks={k:k},accounts={'A':'A','B':'B'},events={},problem=p))
 old=[dict(task='existing',account='B',minor=1,minutes=15,start=stamp(3),end=stamp(4))] if existing else []
 return basis,desc,old
def oracle(a,b,account,masks,durations,reserve,occ,existing,caps,pending):
 # Separate enumeration from parameter grid; no calls into PF15/PF11 reference.
 used=set(occ)
 if existing:
  if 3 in used:return False
  used.add(3)
 costs={'A':2+1,'B':int(existing)}
 costs[account]+=3
 if a-costs['A']<reserve or b-costs['B']<0:return False
 if 5+int(existing)>caps[0] or 15*(sum(durations)+int(existing))>caps[1]:return False
 for s,t in product(range(6),repeat=2):
  x=set(range(s,s+durations[0]));y=set(range(t,t+durations[1]))
  if x<=masks[0] and y<=masks[1] and not (x&y or (x|y)&used):return True
 return False
def valid_witness(result,params):
 a,b,account,masks,durations,reserve,occ,existing,caps,pending=params
 q=sorted(result['placements'],key=lambda x:x['task'])
 if len(q)!=2:return False
 ss=[]
 for i,x in enumerate(q):
  s=int((datetime.fromisoformat(x['start'])-ORIGIN).total_seconds()//900)
  e=int((datetime.fromisoformat(x['end'])-ORIGIN).total_seconds()//900)
  slots=set(range(s,e));ss.append(slots)
  if len(slots)!=durations[i] or not slots<=masks[i] or slots&occ or (existing and 3 in slots):return False
  if x['account']!=('A',account)[i] or x['minor']!=(2,3)[i]:return False
 return not ss[0]&ss[1]
def pooled_naive(a,b,account,masks,durations,reserve,occ,existing,caps,pending):
 # Bad comparison: pools accounts and admits pending receipt; counts total time only.
 return a+b+100*pending-reserve>=6+existing and 6-len(occ)-existing>=sum(durations) and 5+existing<=caps[0] and 15*(sum(durations)+existing)<=caps[1]
def main():
 masks=[(set(range(6)),set(range(6))),(set(range(3)),set(range(3,6))),(set([0,2,4]),set([1,3,5]))]
 grid=product([2,4,7],[0,3,6],['A','B'],masks,[(1,2),(2,1)],[0,1],[set(),{2}],[False,True],[(4,60),(8,60)],[False,True])
 count=match=feasible=negative_false=0;fail=[];negative=[];start=time.monotonic()
 for params in grid:
  expected=oracle(*params);b,ds,old=fixture(*params);got=solve_group(b,ds,old);actual=got['status']=='FEASIBLE'
  ok=(got['status'] in ('FEASIBLE','INFEASIBLE') and actual==expected and (not actual or valid_witness(got,params)))
  count+=1;match+=ok;feasible+=expected
  if not ok and len(fail)<15:fail.append(dict(index=count,expected=expected,actual=got))
  if pooled_naive(*params) and not expected:
   negative_false+=1
   if len(negative)<4:negative.append(dict(index=count,expected=False,naive=True,reason=got['reason']))
 # Explicit shared task identical, mismatching and intersecting domains; dependency cycle and search cap.
 p=(7,6,'B',(set(range(6)),set(range(6))),(1,2),0,set(),False,(8,60),False)
 b,ds,old=fixture(*p)
 # make two source descriptors describe same canonical task exactly, with disjoint windows.
 d1=deepcopy(ds[0]);d2=deepcopy(ds[0]);d2['record']='other'
 controls=[]
 def ctl(name,result,want):controls.append(dict(id=name,expected=want,actual=result['status'],pass_=result['status']==want))
 ctl('shared_once',solve_group(b,[d1,d2],[]),'FEASIBLE')
 d2['problem']['available']=ints({5});d1['problem']['available']=ints({0})
 ctl('shared_domain_intersection_empty',solve_group(b,[d1,d2],[]),'INFEASIBLE')
 d2['problem']['tasks']['t0']['minor']=3
 ctl('shared_different_cost',solve_group(b,[d1,d2],[]),'UNKNOWN')
 ctl('node_limit_safe_unknown',solve_group(b,ds,[],limit=1),'UNKNOWN')
 # Same aggregate time, but separated intervals cannot host contiguous duration.
 b2,ds2,_=fixture(7,6,'B',(set([0,2,4]),set([1,3,5])),(2,1),0,set(),False,(8,60),False)
 ctl('fragmented_window',solve_group(b2,ds2,[]),'INFEASIBLE')
 # Joint dependency cycle from individually acyclic plan views.
 d=deepcopy(ds[0]);d['problem']['tasks'].update(ds[1]['problem']['tasks']);d['tasks']['t1']='t1';d['problem']['dependencies']=[['t1','t0']]
 e=deepcopy(d);e['record']='reverse';e['problem']['dependencies']=[['t0','t1']]
 ctl('separate_valid_dependencies_union_cycle',solve_group(b,[d,e],[]),'UNKNOWN')
 # Maximal subset with unresolved superset is not certified as maximal.
 z=shortlist(b,[d,e],[])
 controls.append(dict(id='unknown_superset_not_certified',expected=[],actual=z['certified_maximal'],pass_=z['certified_maximal']==[] and z['unresolved']==[['0','reverse']]))
 res=dict(classification='PUBLIC_SYNTHETIC_FINITE_GRID',count=count,matches=match,feasible=feasible,infeasible=count-feasible,naive_false_allows=negative_false,negative_examples=negative,failures=fail,controls=len(controls),control_matches=sum(x['pass_'] for x in controls),control_rows=controls,elapsed_seconds=round(time.monotonic()-start,3))
 (ROOT/'oracle_results.json').write_text(json.dumps(res,indent=2));print(json.dumps(res,indent=2));assert count==match and all(x['pass_'] for x in controls)
if __name__=='__main__':main()
