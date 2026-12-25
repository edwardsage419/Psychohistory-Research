"""Independent enumeration bitmask oracle, no reliance on PF16 feasibility/selection."""
from itertools import product
from pathlib import Path
from settlement import recovery_options,clock,SCOPE,CAP_SCOPE
import json
ROOT=Path(__file__).parent
def ts(m):return f'2026-12-23T09:{m:02d}+08:00'
def main():
 n=0;match=0;errors=[];nonempty=0
 for a,b,cap,spent,minutes,costs in product(range(3),range(3),range(4),range(3),(15,30,45),product(range(2),repeat=3)):
  basis=dict(id='new',scope=SCOPE,cap_scope=CAP_SCOPE,cash_cap=max(0,cap-spent),time_cap=minutes,as_of=ts(0),through='2026-12-23T10:00+08:00',step=15,currency='CNY',calendar='cal',
   accounts={'a':dict(opening=a,reserve=0,basis='a-current',currency='CNY'),'b':dict(opening=b,reserve=0,basis='b-current',currency='CNY')},
   available=[[ts(0),'2026-12-23T10:00+08:00']],occupied=[],holds=[],due=[],receipts=[],transfers=[])
  bundles={str(i):dict(status='HELD',placements=[dict(task=str(i),account='a' if i!=1 else 'b',minor=c,minutes=15,start=ts(i*15),end=ts((i+1)*15))]) for i,c in enumerate(costs)}
  state=dict(portfolio=dict(basis=basis,bundles=bundles,reconciliation=dict(epoch=dict(cash_cap=cap,time_cap=minutes,through=basis['through']),items={'already':dict(versions=[dict(kind='COMPLETE',minor=spent,minutes=0)])},receipts={},windows=[])))
  # Direct all-keep-mask arithmetic with componentwise set inclusion.
  feasible=[]
  for mask in range(8):
   keep=[i for i in range(3) if mask&(1<<i)];cut=frozenset(str(i) for i in range(3) if i not in keep)
   if sum(costs[i] for i in keep if i!=1)<=a and sum(costs[i] for i in keep if i==1)<=b and sum(costs[i] for i in keep)+spent<=cap and 15*len(keep)<=minutes:feasible.append(cut)
  ref={x for x in feasible if not any(y<x for y in feasible)}
  got=recovery_options(state,clock(ts(0)))
  actual={frozenset(x['defer']) for x in got['options']};actual={()} if got['status']=='NO_CONFLICT' else actual
  if got['status']=='NO_CONFLICT':actual={frozenset()}
  n+=1;nonempty+=bool(ref and frozenset() not in ref)
  if actual==ref:match+=1
  else:errors.append(dict(input=[a,b,cap,spent,minutes,costs],ref=[sorted(x) for x in ref],actual=[sorted(x) for x in actual]))
 r=dict(classification='SAME_AUTHOR_SEPARATE_EXHAUSTIVE_REFERENCE',count=n,matches=match,nonempty_recovery=nonempty,error_count=len(errors),errors=errors[:25])
 (ROOT/'recovery_results.json').write_text(json.dumps(r,indent=2));print(json.dumps(r));assert not errors
if __name__=='__main__':main()
