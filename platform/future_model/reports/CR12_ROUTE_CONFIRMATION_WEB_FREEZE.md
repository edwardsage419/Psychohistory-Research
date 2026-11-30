# CR12 · 本地网页上限确认冻结

2026-11-30 UTC。复算候选 `2fe652e57fe505fe988b18564a1b37e86bdadb7d`，分支 `codex/continuous-research`。干净分离检出排除了独立留出。远端 main 为 `b669944e242bc1aab283058fa94781feb949ac17`。 [网页回执](CR04_ROUTE_CONFIRMATION_WEB.md)

| 对象 | Git blob | SHA-256 |
| --- | --- | --- |
| 会话引擎 | `7e7329d323f0f43f866cdee27baa9c305a37b1d2` | `4dfd6b2fe54463e187e7887fff25e3e0d33ec086b2f90751ccc72ae18f691f99` |
| 网页对话 | `567fa0278d9c9571995aef3ab0a98680794611ef` | `0372707dd74652b22361cf29371c146383c7d43bbc06eeb43fd64648c55776b0` |
| 网页对话类型 | `210bfb165eec754fa9bb6aa1ea04b4596d6352c9` | `8fe20b3a21d21a5e88a08bc75707b98bdd591500a570c9e3696bbc3068675824` |
| Chromium 复算脚本 | `e5009142fe8310521aeafc0d026c0ae88d0cea91` | `ef4c76384736428915be674ed2c58b1644379aa48c4640b9582cb323f88c50fd` |
| 固定语义模型 | `4cabe1ed60832351e8f69ed5972654eaff7fde73` | `d9be4da83b893b1c6a2006bc6bb769c3549c013e2fe3f65fa0f3cdd657141fd5` |

- 59 项加载源码摘要与检出一致。排序并紧凑编码的映射 SHA-256 为 `88d1c3951bfe709273eff05a224a2979b44e2d1f309e64b5d2570a2272fe2cc6`。固定公开评分、逐轮结果、原文锚点和 10 条修订诊断复现。
- Chromium 路线和迟到确认回执分别按 `61fc205c596212230a8ac774de87e1e598d74dca41027cd61184debbcf0fee59` 与 `ef8418f8398ac2e30c75057a88f6e9a693135aaad374728eb010765be4e0e39d` 逐字节复现。既有 v0.8、v0.9 浏览器流程复现。
- 认证 API 与禁网 CLI 的路线范围和迟到确认逐字节复现。1400 项 Python 测试、11 个子测试和 4 项 Web 协议测试通过，Web 构建成功。Python 有一条既有 Starlette 弃用警告。独立评价及 Apple 真机验证待完成。新增费用为零。

后续接入网页路线实测，以现有原生证据运算验证完整 S02 决策流程。
