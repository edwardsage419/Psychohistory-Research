# CR12 · 网页迟到核对冻结

2026-11-29。运行候选 `dc458859e0c5b321373907a6001e7524bbfc5787` 位于 `codex/continuous-research`，远端 main 为 `b669944e242bc1aab283058fa94781feb949ac17`。复算使用带完整 Git 历史的干净分离检出，独立留出排除在检出之外。 [网页核对](CR07_TARDINESS_WEB.md) · [冷恢复冻结](CR12_TARDINESS_BACKUP_FREEZE.md)

| 固定对象 | Git blob | SHA-256 |
| --- | --- | --- |
| `decision_conversation.py` | `a1946d4dae999aed0b63c43ecd400b46f953d78f` | `9473e6621b5b09cfd5947226e466809c5622c638f377169606b491125b32053a` |
| `decision_tardiness.py` | `9383c5303cd5e42cbd32e6e302102e3f7baa192f` | `282a882182a1dbdd2fd425b4cb4dad01897604500e77124b600bf564b1c87c53` |
| `DecisionConversation.tsx` | `8e809723da5f5c6133b790e20732defd0ffa2a37` | `4b11d224b1c014f9a76aa524c86abf0f6de8b2b06fe69ec2f9626c03a49dc5f6` |
| `decisionConversationTypes.ts` | `45741aff6551a2208dcba2779fad5fe2008bf574` | `24ac22716a0d813efddb9ea16f51112f6ad02b71ac2527461af06a2058f78fb2` |
| `models/v15_sequence_zh.json` | `4cabe1ed60832351e8f69ed5972654eaff7fde73` | `d9be4da83b893b1c6a2006bc6bb769c3549c013e2fe3f65fa0f3cdd657141fd5` |

59 项运行源码摘要与检出一致。排序并紧凑编码的摘要映射 SHA-256 为 `fb43226286eef2e3cf8ee181faacbe68c71babfcb6f4bf722f9b7832f9f99e12`。

- Chromium 复现原记录确认、两天更正、键盘焦点、过期 422 和疑问保留。复算回执 SHA-256 为 `ef8418f8398ac2e30c75057a88f6e9a693135aaad374728eb010765be4e0e39d`，与工作检出逐字节一致。已有 v0.8 和 v0.9 浏览器回归均通过。
- 1367 项 Python 测试、11 个子测试与 4 项 Web 协议测试通过，Web 构建成功。Python 有一条既有 Starlette 弃用警告。两条原生入口和固定 10 条修订诊断逐字节一致，固定公开评分及原文锚点复现。
- 独立评价和 Apple 真机验证待完成。新增费用为零。

下一轮转入 CR04 的公开 S02。复放证实，原始路线已核对时仍可获得未指定目的地的只读更正回执，现有明确目的地入口可以把车站十五分钟更正为十二分钟。下一步比较明确选择原路线的确认效果、原路线缺失与冲突，保留未测量时的底线未知。 [公开修订对照](CR04_FIXED_REVISIONS_REPLAY.md)
