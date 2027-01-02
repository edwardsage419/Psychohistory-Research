# V_PF_EXCLUSIVE_39
2027-01-02 UTC; NOT_ADMITTED. 原创公开合成反例。前序 ff200762fe9af520a16f877fed30acf65b57b78b；CG13 b1cad245356b0ef8f345d64af32a8336071e3b0a；PF65 118440d70fa80a8fc208eae07e3d23f5c6fc28cd。已读治理及E。原生 git ls-remote 返回 Could not resolve host: github.com；计分器源码 blob f5f3cf390fd790cf3032aa0a881a159784baf8a4 已读，未运行。备用独立参照隔离V38身份冲突：仅保留余额足够的组合。预期10组、5组同身份违规、参照差异0。脚本 SHA256 3f9515783de761ceee9cbcc78fe155c2daec10a2e5958230d23d21218a7a5058。
```python
from itertools import product
from hashlib import sha256
# Independent oracle: exclusive resource identity, independent of balance.
rows=[]
for balance,a,b,same in product((120,180),(60,90),(60,90),(False,True)):
    if a+b>balance: continue
    expected=not same
    baseline=a+b<=balance
    actual=len(set(('r','r' if same else 's')))==2
    assert actual==expected
    rows.append((expected,baseline,actual))
print('cases',len(rows),'unsafe_baseline',sum(b and not e for e,b,a in rows),'oracle_difference',sum(e!=a for e,b,a in rows))
```
实际输出 cases 10 unsafe_baseline 5 oracle_difference 0。仅适用不可共享资源，不适用于可分割余额或非重叠时段。消费PF-R/P联合占用验收；非产品表现。私有留出NOT_OBTAINED，费用0。下一项撤权与原生计分器。
