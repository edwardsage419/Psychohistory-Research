# D_CASH_ACCRUAL_01
NOT_ADMITTED. Synthetic cash test, not tax advice. Prior HEAD d116ea73df809e97f4697f81f7284786d8a8ccb4; prior blob 7522ea3c3f64e4c63abc157f58db184317de4038. Governance read; target 404.
```python
for paid in (0,10000):
 a=25000-12000+paid; print(paid, a, a>=20000, a==(13000+paid))
```
Actual output:
```
0 13000 False True
10000 23000 True True
```
Expected available 13000 and 23000 cents respectively; 2/2, difference zero. Annual prepaid 12000 is cash outflow immediately; expected reimbursement is not cash. PF-R/PF-F consume cash versus accrual separation. No native product or independent test. No external source used in this seed; no new cost.
