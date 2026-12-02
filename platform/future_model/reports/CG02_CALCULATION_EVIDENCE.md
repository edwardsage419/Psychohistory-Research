# CG02 · 已执行方法与计算参数来源

2026-12-02 UTC。基线 `c33317fb4c1ec9e0ff3bb53cd33025f8fa0bd86c`。原生发行态会话先执行既有方法资格和计算，再从当前注册表读取实际执行的方法和版本，由本地知识索引核对固定来源。回执绑定当前精确输入状态、方法输出和来源核查状态。C028 的每个真值检查还绑定方案、阈值和实际测量的精确散列。原文和单位由同一状态回读，来源核对仍使用现有证据账本。来源目录缺失时返回 `REVIEW_REQUIRED`。参数缺失时保持 `UNKNOWN`，测量散列为空。 [来源规划](../src/psychohistory/decision_knowledge_planning.py) · [既有方法覆盖](CR09_METHOD_COVERAGE.md)

认证 API 和禁网 CLI 在同一来源绑定及重算中逐字一致。C028 的登记方法、固定来源 blob `7cb8d5e3631dd17c0650cec06139d88b5bfcc700` 和当前核查状态一致。脚本从当前输入以 Decimal 独立复算两个合计 4000、3900 元。严格上限 4000 判拒绝、通过，更正到 3800 后均拒绝。两次执行的约束散列不同，实际测量的原值保持。另一情节中无测量的方案仍为未知。确认前没有计算回执。复算回执 SHA-256 为 `8e7914bd071de260f343bbe4feb4952b5357f2e6c7f1caaa56e55c09a0c6664c`。 [复算入口](../scripts/verify_cg02_calculation_evidence.py)

定向验证保留跨轮真实更正、唯一原上限、缺失目录和缺失测量。1,628 项 Python 测试和 11 项子测试通过。保留一条既有 Starlette 弃用提示。固定宿主仍为修订链 0/10、数量单位 10/23、硬义务 19/27、意外完整筛查 0/64。Linux 上同一两个检查的 C028 证据回执预热后测量 100 次，中位 0.451 ms、P95 0.939 ms，整个 Python 进程峰值 RSS 61,128 KiB。该测量包含读取本地方法来源和生成回执，完整会话耗时另计。零新增费用。Apple 真机、独立验收和真实使用效果为 NOT_RUN。

通用回执覆盖实际执行方法及其结果。逐参数支持当前先覆盖 C028，后续要验证不同模型的参数和依赖显式投影。回执的权限为 `NONE`，参考方法文档不会成为用户外部事实，恢复旧记录时仍按既有政策重新计算。 [原数值核对路径](CG02_CURRENCY_CONFIRMATION.md) · [跨轮作用域](CG02_REVISION_SCOPE.md)

```bash
cd platform/future_model
PYTHONPATH=src:scripts python scripts/verify_cg02_calculation_evidence.py models/v15_scope_fusion_zh.json \
  4aacc73d78ef25c94e90c5695742865c5dab25096ed688ce851ed20c99cfe74d
```
