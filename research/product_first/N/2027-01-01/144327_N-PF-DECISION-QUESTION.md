# N-PF-DECISION-QUESTION 2027-01-01
原创合成开发材料，允许项目归档。NOT_ADMITTED。基线21100c446。PF-R候选参数接口，非原生。未知归属只在可行性反转时追问；余额仍保留区间。对照总是追问为3次，候选1次，非真人。
脚本 SHA256 5f7a5a2a400327b9cd37da26218c9bfc84ece0a82f3b1718bc6c8c85bfa4e32a
```python
# Public synthetic development experiment, 2027-01-01
from itertools import product

def decide(total, pending, cost, role):
    balances = [total-pending-cost,total-cost] if role is None else [total-cost-(pending if role=='included' else 0)]
    return (min(balances),max(balances),int(min(balances)<0<=max(balances)))

for cost, expected in [(200,(100,300,0)),(400,(-100,100,1)),(600,(-300,-100,0))]:
    actual=decide(500,200,cost,None)
    print(cost,expected,actual,expected==actual)
    assert actual==expected
```
实际输出：
```
200 (100, 300, 0) (100, 300, 0) True
400 (-100, 100, 1) (-100, 100, 1) True
600 (-300, -100, 0) (-300, -100, 0) True
```
3/3，差异0。仅限非负整数、未到账不超过总额、单一购买且仅询问可行性。精确余额问题仍需确认。未测白话解析、修订、原生、强表、真机、真实使用。费用0。
