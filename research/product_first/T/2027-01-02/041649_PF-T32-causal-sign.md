# PF-T32 causal sign ambiguity
2027-01-02 UTC. Parent d909b8b77e18067afa40223a34fb1cd82afe4de7. Original synthetic proof, no external data or third-party license. AGENTS, v3.3, START_HERE, evaluation contract and N E read. T31 strengthened to opposite signs. Actual Python execution:
```python
from fractions import Fraction as F
def outcome(m,u,x):
    return int(x>u) if m=='A' else int(x<u)
obs={m:[(u,outcome(m,u,u)) for u in (0,1)] for m in ('A','B')}
assert obs['A']==obs['B']==[(0,0),(1,0)]
effects={m:[F(sum(outcome(m,u,x) for u in (0,1)),2) for x in (0,1)] for m in ('A','B')}
assert effects=={'A':[F(0),F(1,2)],'B':[F(1,2),F(0)]}
print('observed',obs)
print('interventions',effects)
print('ATE', {m:v[1]-v[0] for m,v in effects.items()})
assert min(v[1]-v[0] for v in effects.values())<0<max(v[1]-v[0] for v in effects.values())
print('STOP_CAUSAL_RECOMMENDATION')
```
Actual stdout:
```
observed {'A': [(0, 0), (1, 0)], 'B': [(0, 0), (1, 0)]}
interventions {'A': [Fraction(0, 1), Fraction(1, 2)], 'B': [Fraction(1, 2), Fraction(0, 1)]}
ATE {'A': Fraction(1, 2), 'B': Fraction(-1, 2)}
STOP_CAUSAL_RECOMMENDATION
```
4 observed and 8 intervention states; 3 assertions passed. Expected identical observations and opposite signs, zero differences. PF-F/PF-P/PF-R interface: problem_id, version, source, goal, conditions, method, result=UNKNOWN, unknown=causal_effect_sign, permission=no automatic update, feedback=null. Stop directional causal recommendation if admissible models disagree on sign; retain feasible options. Model set not exhaustive; agreement alone does not prove identification. No native, strong table, real user or independent holdout test. NOT_ADMITTED. No added fee.
