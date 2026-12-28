# PF-T4-query-expiry-v1
2026-12-28 UTC. Original synthetic extension of public development cases blob d3c0e2c566be7be7fa7b2200244a0bf22702e919; no external material reproduced. Main 5c72340f11930af54949be4b593030b5d42c6e51; candidate 9b2695b698ad9a7ce69807cc0fb28f29a41bf28c. Prior T HEAD ce0f4c37f739aa98dbe3f7cffe0d0a21ac881dc6. Full historical dedup unknown.
Conditional loss 5, defer 30, query cost q plus expiry loss 8 if delay exceeds slack. Unsafe commitment excluded (illustrative loss 1000). Exact answer assumed; conditional result immediate. Query preferred iff q+expiry loss <5. Deadline inclusive. Expected vectors fixed in code. Actual JS calculation: {"out":[{"a":[5,2,30],"pass":true},{"a":[5,2,30],"pass":true},{"a":[5,10,30],"pass":true},{"a":[5,5,30],"pass":true}],"joint":[[false,false,false,true],[false,false,false,true]]}. Four loss vectors and two joint feasibility vectors match. No probabilities. PF-R1 refund excluded; PF-P1 mandatory 3 hours retained; PF-F1 actual observation stays separate from missed opportunity and unobserved counterfactual. N interface answer_delay_bounds, deadline, answer_available; M interface query_loss_bound, conditional_result, stop_reason. Ask: 这个价格什么时候失效？ If unknown retain conditional result, no commitment. If answer unavailable stop asking and retain UNKNOWN. Synthetic losses not measured human preferences. Python reproduction below, actual execution was equivalent JS, not Python.
```python
# Python 3
from itertools import product
# loss units: conditional 5, defer 30, unsafe 1000
# query cost 2; expiry loss 8; exact answer; deadline inclusive
def losses(delay, slack, q=2):
    return (5, q + (8 if delay > slack else 0), 30)
cases=[(1,2,(5,2,30)),(2,2,(5,2,30)),(3,2,(5,10,30)),(1,2,(5,5,30))]
for i,(d,s,e) in enumerate(cases):
    assert losses(d,s,5 if i==3 else 2)==e
# PF-R1 and PF-P1: joint reductions
for base,cap,step in [(1100,1000,60),(12,10,1)]:
    assert [base-a-b<=cap for a,b in product([0,step],repeat=2)]==[False,False,False,True]
```
Next: uncertain response delay and nonresponse; backup correlated feasible domain. NOT_ADMITTED; no native, holdout, device or real effects evidence; no new C/D evidence. New cost 0; quota UNKNOWN; no Codex, training, production changes, merge or deployment.
