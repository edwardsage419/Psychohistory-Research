# CR12 · S03 条件性取消来源冻结

2026-11-30 UTC。候选 `dc7f2587ad79f129ed20b6d92eea06be21e86cb5` 从干净分离检出复算，排除独立留出。远端 main 为 `b669944e242bc1aab283058fa94781feb949ac17`。 [原生和网页读回](CR04_CONDITIONAL_CANCELLATION_RUNTIME.md)

| 对象 | Git blob | SHA-256 |
| --- | --- | --- |
| 条件性取消来源规则 | `5f2f66d9b1aa6d0fc1cd63c1dc49d05d592d6e0c` | `ede21f673914bad2050199e5a43f526b521580af676f1647f110ff5b27abeb3b` |
| 会话引擎 | `259f1fbda3aac443c38b5722fe123ec2ee3445ca` | `ba6c6f43dd49013a2a783a53fada4c1a4205f6a43004e11e53dba8e17b5f10f7` |
| 网页对话 | `f3fb8231d94acdfd8d5ab9997abc344ed4514663` | `a6be72cc3998235f58d955275834c4518800492185bd3b6c6f45701947c6100e` |
| 固定语义模型 | `4cabe1ed60832351e8f69ed5972654eaff7fde73` | `d9be4da83b893b1c6a2006bc6bb769c3549c013e2fe3f65fa0f3cdd657141fd5` |

- 认证 API 和禁网 CLI 按 `da4f5fd3f98c45594a96b280d37cf797591d855dd7a89301c59cbd7ff4c9b7bc` 逐字节复现，Chromium 按 `8dec0278bdea751644cd42b5df69d97b8c9ce291c57aeb7c96c676e25f3ddd41` 逐字节复现。S10 的原生双入口和浏览器回执也逐字节复现。
- 源读回对照按 `78161dfdba62e7df91620c304f5f43fae674d500a4c173681a202c4004c81274` 复现。固定公开评分、64 个回合、原文锚点、确认结果和十条主张诊断一致。阶段回执按 `13b28e4e4e94988058bf4ca369c75e9b8dabd490ebf884d2a37bc7c3639cbad8` 复现。62 项加载源码摘要与检出一致，排序并紧凑编码的映射 SHA-256 为 `2bd0bb80d26c46ba0fcb77dc3d5aff7659a12c42a92c64519f2f08f6fb4f4796`。
- 1491 项 Python 测试、11 个子测试及 5 项 Web 协议测试通过，Web 构建成功。Python 有一条既有 Starlette 弃用警告。新增费用为零。独立评价和 Apple 真机验证待完成。

下一轮对照核对场次日期、加班依据和冲突能否支持条件求值，并继续保留用户最终行动权。
