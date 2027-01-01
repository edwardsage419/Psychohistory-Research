# V_PF_PAIR_GATE_35
2027-01-01 UTC，原创公开合成数据，允许项目归档。前序 HEAD 582c46b994931a30f65ac77716b893ed5146348c，前序 blob fda75bd906cff801c72ba656658a43acc37e460f；CG12 scorer blob f5f3cf390fd790cf3032aa0a881a159784baf8a4。治理 v3.3 blob 2a4f2602853345c61548d508ee47e0ea0608438c。
参考实验：10项变更，表格全部成功，候选成功数分别1、5、10；成功配对候选10秒、表格100秒。预期有用率10%、50%、100%，条件改善90%，70%有用率门槛仅第三组通过。实际 Python 输出如下，差异0。候选失败不能因效率配对排除而从有用率分母消失。消费入口：独立评价报告，联合检查有用率及效率；未证明用户实际收益。原生执行尚未完成，独立隔离 NOT_OBTAINED，NOT_ADMITTED，新增费用0。
```python
from fractions import Fraction as F
for n in (1,5,10):
 print(n, F(n,10), 1-F(10*n,100*n), F(n,10)>=F(7,10))
```
实际输出：
```
1 1/10 9/10 False
5 1/2 9/10 False
10 1 9/10 True
```
