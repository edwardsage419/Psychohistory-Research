# D_LEASE_LOCK_01
NOT_ADMITTED. Prior HEAD 674cf6d9cfd2b4f5de017542cf478c1e00a97f4f; prior blob 7684011b9c4b7df3bc95e98e820e02aa1189a691; governance read; target 404.
Synthetic method-switch eligibility only, assuming all other eligibility conditions met and same lease including renewal. Unknown ownership remains unknown. Source inherited from prior report, not newly verified yet.
```python
for owner,prior,expected in [('lease',True,False),('own',True,True),(None,True,None)]:
 a=None if owner is None else owner=='own' or not prior
 print(owner,prior,expected,a,a==expected)
```
Actual output:
```
lease True False False True
own True True True True
None True None None True
```
3/3; no discrepancy. PF-P/PF-F consume persistent method constraint. No real user, native product, independent evaluation or spreadsheet test. No new cost. Source license and SHA256 not verified.
