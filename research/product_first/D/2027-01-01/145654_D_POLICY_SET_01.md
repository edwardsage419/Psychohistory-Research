# D_POLICY_SET_01
NOT_ADMITTED. Prior HEAD ece3e27b7581c48e51d10f351427b56d918bbd54; prior asset and three governance files read; target 404. Synthetic experiment, not USCIS policy.
```python
events=[(1,{'old'}),(2,{'old','new'}),(3,{'new'}),(4,{'old','new'})]
for t,v,e in [(1,'new',False),(2,'old',True),(3,'old',False),(4,'old',True)]:
 a=v in max((x for x in events if x[0]<=t),key=lambda x:x[0])[1]; print(t,v,e,a,a==e)
```
Actual output:
```
1 new False False True
2 old True True True
3 old False False True
4 old True True True
```
4/4. Single latest edition fails at t=2 and t=4 if new selected. Interface effective time + edition -> membership. Assumes complete nonconflicting events. Source checked 2027-01-01: https://www.uscis.gov/forms-updates announcement 2026-12-21 G-1566: editions 2022-07-19, 2024-04-01 and 2026-12-03 accepted before 2027-01-21; only 2026-12-03 thereafter. G-884 same cutoff, prior edition 2023-11-09. Facts only; redistribution license and source hash unverified. Script hash pending. PF-P/D/N consume. No independent or product test; no new cost.
