# CR07 · 路线来源的签名备份与冷恢复

2026-11-30 UTC。基线 `618825e9ba09c26bfa7d6a674e62943d12a66d5f`。在临时库复现旧 `1.1.0` 备份冷恢复后，活动路线阈值和实测失去专用历史回读，持久撤回仍生效。旧对照 SHA-256 为 `6ebe6213d8c9cddfefc63f7be15197043b51a6c8f5667857567540f1c23d413d`。 [旧恢复边界](CR07_ROUTE_WITHDRAWAL_RESTORE.md)

新保存的路线来源随快照写入本地历史校验摘要，备份采用 `1.6.0`。历史回读保留当前条目的标识、路线作用域、分钟值及原文。旧格式继续可恢复，保留原有完整分析时仍可按原方式回读；旧格式冷恢复后的派生来源仍待重算。新版中同一决策在下一保存修订清空路线时记录已知空集，恢复后仍返回无匹配。普通历史视图沿用既有权限，专用历史回读须持有效本地授权。

| 对照 | 结果 |
| --- | --- |
| 两次冷恢复及再次导出 | 活动阈值和实测按作用域及精确标识读回，派生分析保持 `RECOMPUTE_REQUIRED`，历史权威为 `NONE` |
| 被替代或持久撤回 | 旧来源不成为活动结果；同一授权账本中仍可核验撤回，多范围歧义保留 |
| 最新快照已清空路线 | 回读无匹配；较早导出预检被拒绝 |
| 混合历史 | 新旧路线快照和既有迟到来源可共同恢复 |
| 合成库中改动实测并重新签名 | 本地历史摘要拒绝该变更 |

固定 v0.15 的原生冷恢复两次逐字节一致，SHA-256 为 `50c0a9a3aacd71f30b2bd1783d8520b266e27df849309c594aba3ba067692262`。认证 API 与禁网 CLI 在冷恢复后查回同一活动阈值和实测，并拒绝读取已撤回值，结构化对照 SHA-256 为 `fba922f785e71142b47ae8e3cdefa96ca9f7688ecfce50f46349632ba5d53706`。原有双入口路线和迟到回执、固定公开评分、原文锚点及 10 条修订诊断复现。 [冷恢复复算](../scripts/diagnose_cr07_native_route.py) [记录回归](../tests/test_decision_records.py)

1402 项 Python 测试、11 个子测试和 4 项 Web 协议测试通过，Web 构建成功。Python 有一条既有 Starlette 弃用警告。数据为虚构记录，新增费用为零。独立评价和 Apple 真机验证待完成。

```bash
cd platform/future_model
PYTHONPATH=src:scripts python scripts/diagnose_cr07_native_route.py --candidate-model models/v15_sequence_zh.json \
  --candidate-sha256 d9be4da83b893b1c6a2006bc6bb769c3549c013e2fe3f65fa0f3cdd657141fd5
```
