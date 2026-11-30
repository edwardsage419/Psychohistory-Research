# CR04 · 具名路线的原文范围

2026-11-30 UTC。开发基线 `b9392abfa06f7a2782def214b4bd8b4a3935c7d5`。采用固定 v0.15 自主模型和合成的 11、13 分钟步行实测。新增费用为零。 [S02 冻结](CR12_ROUTE_SCOPE_CONFIRMATION_FREEZE.md)

既有具名路线入口曾把后置周末或单方案限定丢在原文区间之外。对照中，13 分钟方案因此在整个未限定范围被拒绝。现有入口核对当前及续更所引用原路线的原文摘要、会话实例、范围和上下文。条件或限制经过弱分隔符时仍参与核对。侦测到转述建议、仅供参考、示例或暂缓实际筛查时，路线继续待核对。

| 原文对照 | 结果 |
| --- | --- |
| 车站 12 分钟的独立硬约束 | 11 分钟方案通过，13 分钟方案拒绝 |
| 单方案或周末附带限定，以及有前置条件的原路线 | 账本不确认该上限，两条完整实测也不足以发布完整分析 |
| 两条具名更正后接“这个只适用于周末” | 最后一条待核对，前一条独立更正可明确确认 |
| 两条更正后接“以上两条只适用于周末” | 两条都待核对 |
| 路线后附独立预算及预算限定 | 保留路线确认，预算仍按独立来源核对 |
| 修订后撤回该证据 | 新值为 `WITHDRAWN`，旧值仍为 `SUPERSEDED`，原话中的底线保持待核对 |

保持 S02 明确选择及只读回执。受测限定表达为研发对照，覆盖仍受现有解析词形限制。独立确认、原文约束和匹配的实测证据仍是完整筛查条件。 [定向回归](../tests/test_decision_route_scope_review.py)

认证 API 与禁网 CLI 各拒绝 11 个原路线和 3 个具名更正的范围缺口，仍可单独确认干净的具名路线并保留独立预算。双入口回执 SHA-256 为 `28bba69de8361bac5ad3182339c6defa6577b8292fe89f42c44e41ec432331cf`。固定公开评分、10 条修订、S02 明确确认和只读对照均复现。1397 项 Python 测试、11 个子测试和 4 项 Web 协议测试通过，Web 构建成功。Python 有一条既有 Starlette 弃用警告。

## 复算

在 `platform/future_model` 中执行。

```bash
export PYTHONPATH=src:scripts
model=models/v15_sequence_zh.json
digest=d9be4da83b893b1c6a2006bc6bb769c3549c013e2fe3f65fa0f3cdd657141fd5
python scripts/verify_cr04_route_scope_confirmation.py "$model" "$digest" --named-source-boundary
python scripts/verify_cr12_route_scope_transport.py "$model" "$digest" --expect-held
python -m pytest -q tests/test_decision_route_scope_review.py tests/test_decision_language_v12.py
```
