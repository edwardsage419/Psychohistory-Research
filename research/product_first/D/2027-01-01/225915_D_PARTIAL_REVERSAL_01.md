# D_PARTIAL_REVERSAL_01
NOT_ADMITTED. Synthetic, prior HEAD 2d442cde299ec93821d6ae68ded2cd21f2e98c60, prior blob 163e8a4a2f4e33350b8d9c3900cb53538a6611e7. Governance read; target 404.
```python
from itertools import product
for r in (0,5000,10000):
 a=23000-r; print(r,a,a>=20000,13000>=20000)
```
Actual output:
```
0 23000 True False
5000 18000 False False
10000 13000 False False
```
Expected balances 23000,18000,13000; current feasibility True,False,False; reversal stress False in all three. 3/3, zero differences. Assumes remaining provisional credit can be reversed, no other holds. PF-R/PF-P. No native or independent evaluation. No external source used in seed. Zero new cost.
