# N-PF-CORRELATED 2027-01-01 UTC
原创合成公开开发材料，授权项目归档。NOT_ADMITTED。基线 d2d5db1e。PF-R/PF-P结构化候选，非原生。脚本 SHA256 a74a71ccb77f3c5c9cb5bce8520246f191487e3d90b9efd0713677b905de1314。
```python
from itertools import product
# Each tuple is a complete possible world: available cash, time, commitment.
cases=[('linked',[(300,4,0),(500,2,0)],400,3,'no'),('corrected',[(300,4,0),(500,4,0)],400,3,'ask'),('withdrawn',[(300,4,0)],400,3,'no'),('reserved',[(500,4,150),(300,4,0)],400,3,'no'),('certain',[(500,4,50),(600,3,100)],400,3,'yes')]
def judge(worlds,b,t):
    outcomes={cash-reserved>=b and hours>=t for cash,hours,reserved in worlds}
    return 'ask' if len(outcomes)>1 else 'yes' if outcomes=={True} else 'no'
for name,w,b,t,expected in cases:
    actual=judge(w,b,t)
    independent=judge(list(product(*zip(*w))),b,t)
    print(name,w,expected,actual,independent,actual==expected)
```
实际输出（预期、候选、独立组合对照、匹配）：
```
linked [(300, 4, 0), (500, 2, 0)] no no ask True
corrected [(300, 4, 0), (500, 4, 0)] ask ask ask True
withdrawn [(300, 4, 0)] no no no True
reserved [(500, 4, 150), (300, 4, 0)] no no ask True
certain [(500, 4, 50), (600, 3, 100)] yes yes yes True
```
候选5/5，对照3/5，额外追问2。修订为手工构造快照，未验证事件处理、白话解析或证据跨度。假设非空完整情景、现金已到账、承诺未扣除且仅扣一次。未知精确余额不作确定值。无真实使用、强表、独立留出或真机评价。费用0。
