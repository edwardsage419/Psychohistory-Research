# CR12 · S10 硬条件转为定性目标冻结

2026-11-30 UTC。候选 `45437eea996cb1879b2c78b9f08d11571488d562` 从干净分离检出复算，排除独立留出。远端 main 为 `b669944e242bc1aab283058fa94781feb949ac17`。 [核对接入](CR04_SOFTENED_OBLIGATION_RUNTIME.md)

| 对象 | Git blob | SHA-256 |
| --- | --- | --- |
| 半天目标来源绑定 | `93088948803dfd2020581f1452c107cfe778f319` | `ac87e4ca11b6b7f10caa26d715977a7c030daf766d99a92cc15a0dee7f692374` |
| 会话投影与核对 | `60fbe5faee6e6882021b1b14502943321383af59` | `17dfa15e7d1d4b3e90cd7533453b563c56067a54cc15f4268e663fca1bbdc37b` |
| API 和 CLI 请求 | `1a853470f18b663c5af6e944e36788b2795d3e48` | `6ad6c969c519522123ee135be568c084aa9be52c1e8b7cbc78536c6e90a2b91b` |
| 网页对话 | `c65f24ddb50a81ab6425def64da68c9488ce0a87` | `72fe1aa4b99550e5148b680e8905172d3603f3d5f6c5a5cd251d3923ec8788d9` |
| 固定语义模型 | `4cabe1ed60832351e8f69ed5972654eaff7fde73` | `d9be4da83b893b1c6a2006bc6bb769c3549c013e2fe3f65fa0f3cdd657141fd5` |

- 认证 API 与禁网 CLI 的回执按 `6fc7e459ffb46474f254b573da5aeed13ef0a482bdbfb5bc18c60f35e2887ae8` 逐字节复现。Chromium 回执按 `40049abf5993424abd844dd7e451015a2966b55a03cf6a1854e19b95fc438868` 复现。已有 S01 原生及网页回执也复现。
- S10 来源对照按 `1c5ae6c4bfb02c9f90fca023797f640540a945166ae7256411199a3d35d233b5` 复现。固定公开评分、锚点、64 个回合和确认结果复现。十条原修订诊断的 SHA-256 为 `df806f8218ef974ad852aab7503a2f007314bf8d66ad125062d9c4a09bfe9087`，宿主阶段回执为 `e107d6debb3530868c5100e4ddd1e9aa54b0f578a9f8bd6a8971f3df0f371fda`。61 项加载源码摘要与检出一致，排序并紧凑编码的映射 SHA-256 为 `677a439c716420afeeb2cb3a6b706ffab30b307d1c05f170b276f02805b321bb`。
- 1461 项 Python 测试、11 个子测试和 5 项 Web 协议测试通过，Web 构建成功。Python 有一条既有 Starlette 弃用警告。新增费用为零。独立评价及 Apple 真机验证待完成。

下一轮以公开 S03 核对条件性取消能否绑定唯一先前行动，以及条件未知时的处理方式。
