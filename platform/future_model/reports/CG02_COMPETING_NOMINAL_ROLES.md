# CG02 · 度量名称、时间与假设的共同核对

2026-12-03 UTC，开发基线 `a82855cfbbb7ac79079ca9ca260fbdc235172908`，候选 v0.15.22。对齐字符序列和结构模型的同一标量、比较词及原文边界。独立条件已经完整标注时，若结构模型的度量名完整覆盖字符模型的相邻“时间＋属性”，并且其中没有可核对的时间标记，候选恢复整个度量名。假设结构以明确的引导谓词和后续所有格定位对象，两端必须与现有量值和属性相符。 [角色组合](../src/psychohistory/decision_nominal_boundaries.py) [候选清单](../models/v15_competing_nominal_roles_fusion_zh.json)

固定复杂语义由 40/43 升至 42/43，恢复“回运手续费”和“银盏巡演”。合成 1152/1152、组合 16/16、多作用域 10/10、模型硬关系遗漏和误提均为零。13 条作者正例由 1/13 至 13/13，32 条对照保持基线。对照覆盖真实日段、相对日期、节日、季度、存在谓词、嵌套条件、他人话语、疑问和量纲不足。另一个例子的要求主体与度量名仍存在重叠。 [作者表达族](../data/cg02_competing_nominal_roles.tsv)

使用已有字符模型分别固定两种角色方案，同样锁定量值锚点，再解码其余字符。7 条度量名冲突的完整属性方案得分均更低，差值介于 −13.156 和 −0.319。13 条时间对照也偏好原来的分拆，差值区间为 −17.944 至 −1.310。两类区间重叠，因此保留了分数对照，也用时间标记、真实条件和量纲约束决定是否合并。 [原评分及路径对照](../scripts/verify_cg02_competing_nominals.py)

认证 API 与断网 CLI 双入口回执一致，SHA-256 为 `957cce2c5eec8c3c699b6a8a881b111515bee21541744a39fd97563d012f668f`。去除耗时的总回执 SHA-256 为 `9fd268ee31f8addb3f33e3c9d6d8183013bd890f05ae505b9d3fda2a61a9a972`。候选记录权限为 `NONE`。Linux 在回归并行期间用时 20.817 秒，CPU 14.242 秒，单进程最大 RSS 95,144 KiB。清单和既有权重共 1,570,805 字节。固定宿主 64 轮及汇总逐项一致，修订链接 4/10、数量单位 12/23、硬义务 26/27、未经核对筛查 0/64。独立验收、真实使用和 Apple 真机为 `NOT_RUN`。新增费用为零。

45 项候选定向用例通过。最终全量回归有 2801 项通过、11 项子测试通过，既有调度进程测试 `test_real_sealed_scheduler_death_prevents_orphan_publication` 在等待就绪文件时超过 5 秒。该项单独复跑通过，用时 0.69 秒。较早候选的全量回归 2792 项及 11 项子测试一次通过。

```bash
cd platform/future_model
PYTHONPATH=src:scripts python scripts/verify_cg02_competing_nominals.py \
  models/v15_competing_nominal_roles_fusion_zh.json \
  f5ec3af2261ee14fbc9e0b9061387f60ec2d0a4e2698e91edea74fd4ef6b0fd7 --fixed --native
```
