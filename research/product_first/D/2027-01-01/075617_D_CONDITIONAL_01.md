# D_CONDITIONAL_01
NOT_ADMITTED. Prior HEAD ba84adb714f67fdfcdcf65475777e82d39903665; prior asset and AGENTS, START_HERE, v3.3 read. Synthetic rule derived from previous reported passport search fee, source not reverified at initial archive; license unknown. Budget 25000, base 25187, conditional 15000 cents. Executed script:
```python
import json
# Synthetic rule: eligible search, before 1994 payable now; later failure payable on notice.
def solve(year,result):
    if year is None: return (None,15187)
    if year<1994 or result=='failure': return (15187,15187)
    if result=='success': return (187,187)
    return (187,15187)
cases=[(1993,'unknown',(15187,15187)),(1994,'unknown',(187,15187)),(1994,'success',(187,187)),(1994,'failure',(15187,15187)),(None,'unknown',(None,15187))]
for y,r,e in cases:
    a=solve(y,r); print(json.dumps(dict(year=y,result=r,expected=e,actual=a,match=a==e))); assert a==e
```
Actual outputs:
{"year": 1993, "result": "unknown", "expected": [15187, 15187], "actual": [15187, 15187], "match": true}
{"year": 1994, "result": "unknown", "expected": [187, 15187], "actual": [187, 15187], "match": true}
{"year": 1994, "result": "success", "expected": [187, 187], "actual": [187, 187], "match": true}
{"year": 1994, "result": "failure", "expected": [15187, 15187], "actual": [15187, 15187], "match": true}
{"year": null, "result": "unknown", "expected": [null, 15187], "actual": [null, 15187], "match": true}
Script SHA256 35f42ec4c27037f76de797512311c3e8cf216eeb12350a15d116c21c036eb850; output SHA256 6bdace76e828dfaf627f5d97f9448cd906c02cb79b6d5cebd8857b207d9066d0.
5/5 public diagnostics. PF-R current shortfall and PF-P worst-case reserve. Failure treated as notice received, an assumption requiring separation; unknown year could still yield a lower bound. No product interface, independent evaluation, real user, or strong spreadsheet tested. Zero added cost.
