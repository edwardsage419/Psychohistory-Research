# D_REFUND_CONFLICT_01
Public synthetic diagnostic; NOT_ADMITTED. Prior HEAD 2555f5fedfd68addf76d4f94e30372e8255ed49c. Prior fee source pointers and unknown redistribution license retained from D_PF_FEE_REVISION_V01; no source prose or personal data. Budget 25000, selected fee 25187 USD cents; refund 6000 synthetic. Immutable snapshots only, not ordered revisions. N: distinguish receipt from approval; M: deduplicate cash; T: reconcile conflicting identity. One existing family, no independent holdout.
Executed Python:
```python
import json
# Synthetic immutable receipt snapshots; conflicting IDs require reconciliation.
def balance(rows):
    seen={}
    for r in rows:
        k=r['id']
        if k in seen and seen[k]!=r: return None
        seen[k]=r
    return -187+sum(r['amount'] for r in seen.values() if r['state']=='received')
a=dict(id='R1',amount=6000,state='received',payee='A')
cases=[('single',[a],5813),('duplicate',[a,a],5813),('amount conflict',[a,dict(a,amount=3000)],None),('payee conflict',[a,dict(a,payee='B')],None),('state conflict',[a,dict(a,state='approved')],None),('pending',[dict(a,state='approved')],-187)]
for name,rows,expected in cases:
    actual=balance(json.loads(json.dumps(rows)))
    print(json.dumps(dict(name=name,input=rows,expected=expected,actual=actual,match=actual==expected)))
    assert actual==expected
```
Actual outputs in case order: 5813,5813,null,null,null,-187; all six match. JSON roundtrip 6/6. Script SHA256 200895e68edc3107dcdb9867de4ce460de3cd37955da0d22312fa4d84c4af566; output SHA256 e1ef4b13a4cb72f49f88298729d5c1dfb76885d672342ab09fb86d15ca44806c. No product or spreadsheet comparison, no real user data, no new real family. Does not validate receipt authenticity, refund eligibility or legitimate state transitions. Zero added fees.