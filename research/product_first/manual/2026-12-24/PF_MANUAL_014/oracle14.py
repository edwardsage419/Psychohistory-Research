"""Separate enumerable oracle for counterfactual interval arithmetic only.
All grid values invented, no empirical probability or independent sample.
"""
from itertools import product
from decision_history import feedback
import json
from pathlib import Path
ROOT=Path(__file__).parent
INTERVALS=[None]+[[lo,hi] for lo in range(4) for hi in range(lo,4)]
STATES=['FEASIBLE','INFEASIBLE','UNKNOWN']
def oracle(a,alt):
    if a is None or any(s=='UNKNOWN' for s,_ in alt):return None
    choices=[b for s,b in alt if s=='FEASIBLE']
    if not choices or any(b is None for b in choices):return None
    losses=[]
    for s in product(*(range(b[0],b[1]+1) for b in choices)):
        losses.append(max([0]+[x-a for x in s]))
    return [min(losses),max(losses)]
def midpoint(a,alt):
    # Deliberately bad: assumes unknown is zero, ignores uncertain feasibility.
    if a is None:return None
    xs=[(b[0]+b[1])//2 if b else 0 for s,b in alt if s!='INFEASIBLE']
    return [max([0]+[x-a for x in xs])]*2
def main():
    count=matched=negative=known=unknown=0;fail=[];negative_examples=[]
    options=list(product(STATES,INTERVALS))
    for a,x,y in product([None,0,1,2,3],options,options):
        alt=[x,y];f={'selected':'A','prediction':{'minor':40,'minutes':60,'benefit':[1,2]},
            'alternatives':[{'id':'A','base':'FEASIBLE','benefit':[1,2]}]+[{'id':k,'base':s,'benefit':b} for k,(s,b) in zip('BC',alt)]}
        o={'kind':'add','values':{'minor':None,'minutes':None,'score':a,'score_metric':None if a is None else 'USER_REPORTED_COMMON_0_100'}}
        z=feedback(f,o);expected=oracle(a,alt);got=(z['assumed_opportunity_loss'] or {}).get('bounds')
        expected_score=None if a is None else [a-2,a-1]
        ok=expected==got and z['score_difference_interval']==expected_score and all(z[k] is None for k in ('cost_delta_minor','time_delta_minutes','causal_effect','observed_counterfactual'))
        count+=1;matched+=ok;known+=expected is not None;unknown+=expected is None
        if not ok:fail.append([a,alt,expected,z])
        naive=midpoint(a,alt)
        if naive!=expected:
            negative+=1
            if len(negative_examples)<5:negative_examples.append(dict(actual=a,alternatives=alt,oracle=expected,midpoint=naive))
    ret=dict(classification='PUBLIC_SYNTHETIC_ARITHMETIC_GRID',count=count,matches=matched,determined=known,unknown=unknown,negative_control_disagreements=negative,negative_examples=negative_examples,failures=fail)
    (ROOT/'oracle_results.json').write_text(json.dumps(ret,indent=2))
    print(json.dumps({k:v for k,v in ret.items() if k!='negative_examples'},indent=2));assert count==matched
if __name__=='__main__':main()
