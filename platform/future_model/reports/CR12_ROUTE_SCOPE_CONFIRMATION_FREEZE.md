# CR12 · 公开 S02 路线上限冻结

2026-11-30 UTC。从干净分离检出复算 `db64109f2467a2c71c5d7d65cd7012490bc3673a`，保留完整 Git 历史并排除独立留出。该候选位于 `codex/continuous-research`，远端 main 为 `b669944e242bc1aab283058fa94781feb949ac17`。 [CR04 实验](CR04_ROUTE_SCOPE_CONFIRMATION.md) · [上一冻结](CR12_TARDINESS_WEB_FREEZE.md)

| 固定对象 | Git blob | SHA-256 |
| --- | --- | --- |
| `decision_conversation.py` | `0dc8e268699085e0d95ad47ae9b4d702bf8b10fd` | `b503420dceb7ce94ab72ef6f219b431e66f121865cc3e577d2a4fbbef10aa990` |
| `decision_conversation_api.py` | `c657f5955ae603a398e9883c1add744f1c66f296` | `e29121d0ea950bc34573fb584e3b47cf81ab2584b149ce134e9612b4cd0a09c9` |
| `decision_route_scope.py` | `affdb6e4e760bbff2a6392b383b3c76ba821b348` | `d106221f55427ca9ec7462cb17ad114ba4c9194d545b202cde3363c37371df91` |
| `models/v15_sequence_zh.json` | `4cabe1ed60832351e8f69ed5972654eaff7fde73` | `d9be4da83b893b1c6a2006bc6bb769c3549c013e2fe3f65fa0f3cdd657141fd5` |

59 项运行源码摘要与隔离检出一致。排序并紧凑编码的摘要映射 SHA-256 为 `de2f5e0d38eb5e4d81245b00bef9a485f3c9d5ce2bd21e04cc89ef777b4921f7`。

- 两次检出的认证 API 和禁网 CLI 回执逐字节一致。当前有明确授权的同范围更正保留 15、12 和明确具名续更的 10 分钟来源链。两条同范围实测为 11 和 13 分钟时，重新核对本轮范围后得到通过及拒绝。明确确认对照 SHA-256 为 `de8c697e2a02bccb5a59946aabc2757b34f265eb34eabda31197e3cdd5b882df`，只读对照为 `77584a51278590592481c99567b8294596715764dd553e2c277bf45bfbd4a3e3`。
- 固定公开评分、原文锚点、10 条修订诊断及迟到确认对照复现。1380 项 Python 测试、11 个子测试及 4 项 Web 协议测试通过，Web 构建成功。Python 有一条既有 Starlette 弃用警告。新增费用为零。独立评价和 Apple 真机验证待完成。

既有具名入口的附带范围仍需独立核对。对照显示，原始车站上限后补“只适用于周末”或“只适用于方案甲”时，旧入口可确认全范围，导致 13 分钟路线在普通时段被拒绝。下一轮保留独立预算和明确路线，核对触发条件、原始上下文和撤回后的未知状态。
