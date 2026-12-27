"""Public author-created development cases, all numbers/owner statements synthetic."""
from copy import deepcopy
from case25 import base
from risk26 import *
CASH=['periods','m2','capacity','cash_minor'];COST=['tasks','course','cash_minor'];TIME=['periods','m1','capacity','minutes']
ROBF='ROBUST_FEASIBLE_OUTER_BOX';ROBI='ROBUST_INFEASIBLE_OUTER_BOX';COND='CONDITIONAL_WITHIN_OUTER_BOX';PF='POINT_FEASIBLE_CONDITIONAL';PI='POINT_INFEASIBLE';UNK='UNKNOWN'
def entry(id,lo,hi,kind='USER_ASSUMPTION',state='ACTIVE',reported='2027-01-01',valid='2027-03-01',unit='minor:CNY'):
    t=f'Synthetic owner scenario {id}: range {lo} to {hi} {unit}; {kind}'
    return dict(id=id,kind=kind,state=state,lo=lo,hi=hi,unit=unit,reported_on=reported,valid_until=valid,statement=t,statement_hash=hashval(t))
def bind(s,*rows):return dict(scope=PROFILE_SCOPE,scenario_hash=hashval(s),bindings=[dict(field=f,entries=list(e)) for f,e in rows])
def definition(id,overrides):
    t='Synthetic explicitly confirmed conditional scenario '+id
    return dict(id=id,overrides=[dict(field=f,value=v,unit=unit) for f,v,unit in overrides],statement=t,statement_hash=hashval(t))
def pref():return dict(mode='MAXIMIZE_DECLARED_GOAL_METRIC',goal='learn',metric='完成练习',unit='题')
def cases():
    out=[]
    def emit(id,s,p,model,guided,self_):out.append(dict(id=id,scenario=s,profile=p,model=model,expected={'guided':guided,'self':self_}))
    s=base(False)
    emit('K01_point',s,empty_profile(s),POINT,PF,PF)
    emit('K02_box_robust',s,bind(s,(CASH,[entry('cap',60000,80000)])),BOX,ROBF,ROBF)
    emit('K03_box_conditional',s,bind(s,(CASH,[entry('cap',40000,80000)])),BOX,COND,ROBF)
    emit('K04_best_infeasible',s,bind(s,(CASH,[entry('cap',20000,40000)])),BOX,ROBI,COND)
    emit('K05_joint_ranges',s,bind(s,(CASH,[entry('cap',40000,80000)]),(COST,[entry('cost',40000,60000,'USER_ESTIMATE')])),BOX,COND,ROBF)
    emit('K06_conflicting_sources',s,bind(s,(CASH,[entry('cap1',40000,80000),entry('cap2',40000,60000)])),BOX,UNK,UNK)
    emit('K07_expired_source',s,bind(s,(CASH,[entry('old',70000,70000,reported='2026-12-01',valid='2026-12-31')])),POINT,UNK,UNK)
    emit('K08_withdrawn_source',s,bind(s,(CASH,[entry('gone',70000,70000,state='WITHDRAWN')])),BOX,UNK,UNK)
    emit('K09_future_dated_source',s,bind(s,(CASH,[entry('future',90000,90000,reported='2027-02-01')])),BOX,UNK,UNK)
    emit('K10_range_not_authorized',s,bind(s,(CASH,[entry('cap',40000,80000)])),POINT,UNK,UNK)
    t=base(False);t['periods'][0]['capacity']['minutes']=30
    emit('K11_known_hard_gap_even_if_other_unknown',t,bind(t,(CASH,[entry('gone',70000,70000,state='WITHDRAWN')]),(COST,[entry('cost',40000,60000)])),BOX,ROBI,ROBI)
    emit('K12_equal_declarations_no_false_conflict',s,bind(s,(CASH,[entry('a',70000,70000),entry('b',70000,70000)])),POINT,PF,PF)
    emit('K13_withdrawn_conflict_resolves_remaining',s,bind(s,(CASH,[entry('a',70000,70000),entry('b',50000,50000,state='WITHDRAWN')])),POINT,PF,PF)
    emit('K14_unbound_unknown_no_fabricated_value',s,bind(s,(CASH,[])),POINT,UNK,UNK)
    emit('K15_exact_range_withdrawal_no_fallback',s,bind(s,(CASH,[entry('a',100000,100000,state='WITHDRAWN')])),POINT,UNK,UNK)
    return out
if __name__=='__main__':
    import json
    print(json.dumps(cases(),ensure_ascii=False,indent=2))
