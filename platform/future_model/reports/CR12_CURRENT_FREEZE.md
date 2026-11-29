# CR12 当前持续研发候选冻结

冻结宿主为 `05b7133f97f2e890f8e41d95ba6a91daa5299675`。原 v0.15 Draft #70 为 `cea84bca34ef4c2271a4159b27b8689f678960dc`，前次专项冻结为 `a95a6ea79ccd43bcef0f7348e8f3216db2a27292`，远端 main 基线为 `b669944e242bc1aab283058fa94781feb949ac17`。当前冻结相对原 v0.15 的模型目录和 Apple 内置资源无差异。以下列出 Python 运行源码与 Web 源码的全部变更文件及冻结 Git blob。[上次冻结](CR12_CONTINUOUS_CANDIDATE.md) [模型身份与验收入口](CR12_FROZEN_CANDIDATES.md)

| 文件 | 冻结 Git blob |
| --- | --- |
| `src/psychohistory/decision_api.py` | `4e68fbbcf6e8a6391ad777c3274a9c9181717fa4` |
| `src/psychohistory/decision_candidates.py` | `44f16eff680f535111816d5568bda5422e5c5060` |
| `src/psychohistory/decision_cognition.py` | `e412007028ff437664a70500670b086c0c93f50a` |
| `src/psychohistory/decision_continuity.py` | `51cd9a48bdc5140cbca081edc5774fa0704b75b3` |
| `src/psychohistory/decision_conversation.py` | `7ae29eab5e2ee49e50659362c0ec341ceea677ba` |
| `src/psychohistory/decision_conversation_api.py` | `439b4bd00168034f6307011bb6f8744faf2414b9` |
| `src/psychohistory/decision_evidence.py` | `0473c67e03b7c263962535d08df759b9376438b2` |
| `src/psychohistory/decision_language.py` | `89a33000cb9457d6b70a2c8594b5eb28070b3e49` |
| `src/psychohistory/decision_open_quantity.py` | `39c53c2bc2ac11b2a55b7960a545ea67e7d8dff5` |
| `src/psychohistory/decision_policy.py` | `cdca751429aeadcc51c4fc600602e9d9992a8ae5` |
| `src/psychohistory/decision_records.py` | `e34d094832ea2dd995944e7d26e83b4a3f19f302` |
| `src/psychohistory/decision_state.py` | `97e51188c59014944d42200e7b224a449ba6b757` |
| `web/src/DecisionConversation.tsx` | `be9de0a0225ed46ec39189ccb88068374d1d1683` |
| `web/src/DecisionHistory.tsx` | `1af9730eda8e1473989754b7aede32a635cd043b` |
| `web/src/decisionConversationTypes.ts` | `4a44cf60ceba606973f095d9b2473869d57e3602` |
| `web/src/decisionTypes.ts` | `c6c9dc19761ee8aea6c1d0b69ea50c51fa6cca1f` |

固定公开评分复算与 v0.15 的语料身份、汇总、确认结果和原文锚点一致。32 个情节、64 轮、167 项标注中，数值与单位 10/23、硬义务 19/27、公开修订链 0/10。认证 API 与禁用套接字的 CLI 在范围回读和排程上结果一致，三日排程回执与固定文件逐字节一致。[公开评分参照](v15_fixed_public.json)

Python 开发回归通过 990 项与 11 个子测试，有一条 Starlette TestClient 弃用提示。Web 构建、4 项协议测试、Chromium 阶段略过与已恢复历史回读及 3 项内置离线包测试通过。独立验收应同时固定旧版及本次宿主，按同等原文、可用证据和交互预算比较。建议复核范围包含开放预算析取、阶段略过、阶段审计恢复、退款后排程和反馈归属。公开集修订链仍是已知缺口。Apple SDK 和真机证据待补，正式准入由独立验收轨决定。[Apple 当前主机复算](CR11_OFFLINE_HOST.md)

复算沿用前次专项冻结命令和现有诊断，另运行 `scripts/browser_cr04_scope_dismissal.py` 与 `scripts/browser_cr07_phase_history.py`。本轮开发回归排除两份独立保管入口，新增费用为零。
