# D_BITEMPORAL_01
NOT_ADMITTED. Synthetic conflict diagnostic; prior HEAD 67d53f50f56db191cfa2328d4574382b695db74c; prior asset and three governance files read; target HTTP 404.
```python
from itertools import permutations
r=[(1,1,{'old'}),(2,2,{'old','new'}),(2,3,{'new'})]
def f(rows,t,k):
 a=[(d,s) for d,k0,s in rows if d<=t and k0<=k]; m=max(d for d,s in a); v={frozenset(s) for d,s in a if d==m}; return next(iter(v)) if len(v)==1 else None
for t,k,e in [(2,2,{'old','new'}),(2,3,None),(1,3,{'old'})]:
 a=f(r,t,k); print(t,k,e,a,a==e)
```
Actual output:
```
2 2 {'new', 'old'} frozenset({'new', 'old'}) True
2 3 None None True
1 3 {'old'} frozenset({'old'}) True
```
3/3. Effective time t and knowledge time k separate. Same effective date conflicting evidence stays unknown; no explicit supersession or empty history support. D/PF-F consume. No product or independent test. Source context prior asset only; new source pending. Script hash pending. No new cost.
