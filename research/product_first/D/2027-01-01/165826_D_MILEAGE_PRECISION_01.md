# D_MILEAGE_PRECISION_01
NOT_ADMITTED. Prior HEAD 081b26b9220342710cfc4342af5415ae6fd6eb44; prior asset and governance read; target 404.
Executed Python:
```python
from fractions import Fraction as F
for miles,rate,e in [(1,F(153,2),F(153,2)),(2,F(153,2),153),(200,76,15200)]:
 a=miles*rate; print(miles,rate,e,a,a-e)
```
Output (miles, cents/mile, expected cents, actual cents, difference):
```
1 153/2 153/2 153/2 0
2 153/2 153 153 0
200 76 15200 15200 0
```
3/3. IRS IR-2026-155, 2026-12-28, effective 2027-01-01, https://www.irs.gov/newsroom/irs-sets-an-increase-in-the-business-standard-mileage-rate-to-76-point-5-cents-per-mile-for-2027 ; prior rate 76 cents from 2026-07-01. New extracted constraint: leased vehicle standard method applies throughout lease including renewals; moving rate 22.5 cents/mile subject to eligibility. Public facts only; redistribution license and original hash not verified. Synthetic cases, not actual cash. PF-R/M consume. No product or independent test. No new cost.
