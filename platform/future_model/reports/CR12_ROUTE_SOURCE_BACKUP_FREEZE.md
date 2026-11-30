# CR12 · 路线来源备份冻结

2026-11-30 UTC。冻结候选 `2379a5d0420bf1ebab4a2717299ab7c194764db2`。干净分离检出排除了独立留出。远端 main 为 `b669944e242bc1aab283058fa94781feb949ac17`。 [来源备份](CR07_ROUTE_SOURCE_BACKUP.md) [网页实测冻结](CR12_ROUTE_MEASUREMENT_WEB_FREEZE.md)

| 对象 | Git blob | SHA-256 |
| --- | --- | --- |
| 本地记录与备份 | `72dfd7b49fa3465f647a6306c404b5474790782c` | `e82bd115eb7197e10e2d7ccec3dea9afd8cfa01076f2ab118e23de9994b7788a` |
| 冷恢复入口 | `dd5356faee41fc422341a950ca5fbf82b774dc9b` | `9ee1d9dcc8f319c35bb1101720795ad93380ea352157d748a2a307ac3ba8ec86` |
| 固定语义模型 | `4cabe1ed60832351e8f69ed5972654eaff7fde73` | `d9be4da83b893b1c6a2006bc6bb769c3549c013e2fe3f65fa0f3cdd657141fd5` |

- 冷恢复复算按 `50c0a9a3aacd71f30b2bd1783d8520b266e27df849309c594aba3ba067692262` 逐字节复现。原生路线和迟到双入口回执、固定公开评分、逐轮结果、原文锚点和 10 条修订诊断复现。
- 59 项加载源码摘要与检出一致。排序并紧凑编码的映射 SHA-256 为 `da95ae5de453c6c2e0ec939b4df430446eb54bcb45867a29c395580c7f1e9e7d`。Chromium 路线实测、迟到核对回执及 Web 构建复现。
- 1402 项 Python 测试、11 个子测试及 4 项 Web 协议测试通过。Python 有一条既有 Starlette 弃用警告。新增费用为零。独立评价及 Apple 真机验证待完成。

下一轮复盘十条固定公开修订在当前宿主上的原文与授权路径，优先处理仍可通过当前会话使用旧依据的授权撤回缺口。
