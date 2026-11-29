# CR09、CR10 · 反馈按版本归属与方法来源复核

2026-11-29。基于专项检查点 `dcfa4c8b5669ebf349ff79735fd4900e4c8dcfba`。以虚构记录复算两个已确认的资源预测版本。原始预测可重算，实际行动绑定版本 2。仅添加合成回顾时，所选项为 `NO_REAL_REVIEW`。再添加一条走用户报告渠道的虚构测试输入，所选项为 `USER_REPORTED`，重复提交不增加回顾，未选项仍为 `UNOBSERVED`。版本 1 从未得到版本 2 的行动或回顾。各阶段训练均为 `DISABLED`。这个标记验证渠道与归属，无法验证用户报告内容的真实性。 [机读回执](cr10_feedback_methods.json)

方法复核使用本地知识索引，将固定公开资料复制到临时目录。原始资料下，C028 硬约束区间方法的来源可作为参考，首项待办为核对作用域。在隔离副本改动 C028 原文后，同一问句返回 `REVIEW_REQUIRED`，首项待办变为 `reviewSources`。恢复原字节并重建索引后，结果回到对照状态。三次均为 `authority=NONE`。这里验证的是重建索引后的来源校验与方法发现，长驻索引的热更新、跨模块完整推理和方法执行仍待检验。

回执重复执行逐字节一致，共 23 项资源反馈与知识索引回归通过。未使用个人记录、独立留出或新增费用。 [复算脚本](../scripts/diagnose_cr10_feedback_methods.py)

```bash
cd platform/future_model
PYTHONPATH=src:tests python scripts/diagnose_cr10_feedback_methods.py
```
