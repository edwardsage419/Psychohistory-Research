# V_PF_RESOURCE_ORACLE_38
2027-01-02 UTC. 原创公开合成反例，允许归档。NOT_ADMITTED.
前序HEAD 1dfa8d18da963dd50eec37e22d1c9205449d8440；CG13 #81 b1cad245356b0ef8f345d64af32a8336071e3b0a；手动PF65 118440d70fa80a8fc208eae07e3d23f5c6fc28cd。已读AGENTS、v3.3、START_HERE、评价合同、N唯一E。原生检出 git ls-remote 退出128 Could not resolve host: github.com。CG13继承计分器源码已读取，blob f5f3cf390fd790cf3032aa0a881a159784baf8a4，未执行，切独立资源参照。
假定两个不可复用的资源请求，正数代表占用；同身份不得同时占用。预期仅已到账余额可用，且身份互斥。错误基线将未到账计入并忽略身份。以下为实际Python脚本，SHA256 1800bbf59d0f59bf156bfc3e0a8c57306e4fafb69690d4e4248a050f18c25035。
```python
from itertools import product
# Independent oracle: a reservation is valid only against settled funds,
# and each resource identity may be consumed at most once.
count=bad=0
for settled,pending,a,b,same in product((0,100),(0,100),(0,60),(0,60),(False,True)):
    expected = a+b <= settled and not (same and a and b)
    baseline = a+b <= settled+pending
    bad += bool(baseline and not expected)
    count += 1
print('cases',count,'unsafe_baseline',bad)
```
实际输出: cases 32 unsafe_baseline 6
手工预期6：已到账0、未到账100时单项60共4种；已到账100、未到账100时两项60共2种。差异0。注意此网格中重复身份与余额不足重叠，未单独识别身份错误。消费入口：PF-R/P资源约束验收，不能证明原生产品改善。私有留出NOT_OBTAINED，费用0。下一项隔离身份错误及原生计分器执行。
