# CR12 · 开放属性恢复回读候选冻结

固定候选提交为 `76c888806693e5860697738a45aae7db11031a29`。远端 main 为 `b669944e242bc1aab283058fa94781feb949ac17`，原 v0.15 参照为 Draft #70 的 `cea84bca34ef4c2271a4159b27b8689f678960dc`。相对上一冻结 `a2f13c26c49ac05bda77dbea1e4b57a4c1960803`，只有下列运行源码变化。模型、Web 源码和 Apple 资源经 Git 对照一致。固定序列模型 SHA-256 为 `d9be4da83b893b1c6a2006bc6bb769c3549c013e2fe3f65fa0f3cdd657141fd5`。 [上一冻结](CR12_COLON_CLOCK_FREEZE.md) · [固定模型与入口](CR12_CONTINUOUS_CANDIDATE.md)

| 运行源码 | 冻结 Git blob |
| --- | --- |
| `src/psychohistory/decision_conversation.py` | `44f73b3319e590d4c678a595094ba055f19b34b1` |
| `src/psychohistory/decision_language.py` | `b4ecd2326b7a7810ad8679a3e4fe6daa394cf927` |
| `src/psychohistory/decision_open_quantity.py` | `67e5c73a1fb11de22c25a7ee29d6d426b239c4aa` |
| `src/psychohistory/decision_records.py` | `8e42db747f37ae0930667f9375ef322c95fcc558` |

引号内事件名允许合法的冒号时刻。备份 1.4.0 在同一授权下保留最新有效开放属性的只读来源，已撤回记录仍无法回读，分析仍待重算。既有格式按原规则验证，其中依赖已清除分析的来源仍无法恢复回读。 [事件名](CR07_COLON_EVENT_NAMES.md) · [恢复与回读](CR07_DURABLE_OPEN_READBACK.md)

固定开发评分中的运行源码 SHA-256 与干净检出一致。32 个情节、64 轮、167 项标注的语料身份、评分汇总、确认和原文锚点与 v0.15 回执一致。Python 开发回归通过 1019 项与 11 个子测试，排除两份独立保管入口。认证 API 和禁网 CLI 一致。Web、两项 Chromium 流程、内置离线 JS 和原有混合与阶段备份检查通过。 [公开参照](v15_fixed_public.json) · [执行回执](CR07_DURABLE_OPEN_READBACK.md)

提交后重跑 14 项开放属性与跨会话回读测试，已保存事件的恢复回执与修改阶段逐字节一致。公开修订链仍为 0/10，真实 Apple 客户端和独立验收仍待验证。无新增费用、训练或独立留出访问。
