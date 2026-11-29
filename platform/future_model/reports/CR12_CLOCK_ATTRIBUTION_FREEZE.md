# CR12 · 排程归属修复后的候选冻结

冻结提交为 `1df7d930b805e1b93728dd2d381a7c14be052659`，原 v0.15 参照为 Draft #70 的 `cea84bca34ef4c2271a4159b27b8689f678960dc`。相对上一冻结 `05b7133f97f2e890f8e41d95ba6a91daa5299675`，以下为全部运行源码变化。模型、Web 源码及 Apple 资源的 Git 树保持一致。 [上一冻结](CR12_CURRENT_FREEZE.md) · [模型与复算入口](CR12_CONTINUOUS_CANDIDATE.md)

| 源码 | 冻结 Git blob |
| --- | --- |
| `src/psychohistory/decision_cognition.py` | `5bf14f22a4759d1c1f3a310c86d8d524bcdfbdaf` |
| `src/psychohistory/decision_semantics.py` | `52e8c511fc12b2d8cc182334c5a1b5f1de74478d` |

排程语义现能保留明确援引本人要求的约束，并在“主持人说……的话”中将同句后续约束归于转述。原文时刻锚点与确认流程均受回归覆盖。开放姓名、其他条件表达及无标点时刻关联仍是研发缺口。 [本人归属修复](CR09_CLOCK_SELF_BASIS.md) · [条件转述修复](CR09_CONDITIONAL_SPEAKER.md)

固定公开开发语料覆盖 32 个情节、64 轮、167 项标注。语料身份、汇总、确认结果与原文候选锚点统计均与保存的 v0.15 回执一致。公开修订链覆盖仍为 0/10。 [公开参照](v15_fixed_public.json)

Python 开发回归通过 999 项和 11 个子测试，排除两份独立保管入口，有一条既有 Starlette 弃用提示。认证 API 与禁用网络套接字的 CLI 在范围回读和排程复算上一致，三日排程回执逐字节一致。Web 构建及 4 项协议测试通过。Chromium 156.0.8078.79 通过候选阶段略过及恢复后的阶段回读。内置离线 JS 资源一致性与 3 项测试通过。

独立验收应固定两版源码并使用相同输入与交互预算。建议将当前约束漏判和转述误归为当前约束分别计数。Apple 真机、独立留出复算及正式准入仍待授权轨验证。本轮无新增费用、训练或独立留出访问。
