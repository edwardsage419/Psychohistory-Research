# CR12 · 本地网页路线实测冻结

2026-11-30 UTC。候选 `402fbd9ea6a81555e55fd5442fb9c5fe54b99ab6` 在干净分离检出中复算，排除独立留出。远端 main 为 `b669944e242bc1aab283058fa94781feb949ac17`。 [路线实测](CR07_ROUTE_MEASUREMENT_WEB.md) [上限确认冻结](CR12_ROUTE_CONFIRMATION_WEB_FREEZE.md)

| 对象 | Git blob | SHA-256 |
| --- | --- | --- |
| 会话引擎 | `1cccbbebe9ccff0d2bbd3b6d486c8577a8fe38f1` | `d1ef3ccff980214fa990c7b6d6e13e3c15ef3baaaef413ae091b5dc1b6c76b6c` |
| 网页实测表单 | `ea1a71d9677dc4b7361e70f1ee1024b4fadd9270` | `225503c4434398192d10800098dbb76f73c29e3d03f5122f8ade047bb2067d5e` |
| 网页对话 | `f41719ea484a79600df155220d7b21cc00e0bf25` | `d9251245db1ece7ed1f0d9aa139c53344e753ef7a2f75faf5b3442ef30f214c3` |
| 固定语义模型 | `4cabe1ed60832351e8f69ed5972654eaff7fde73` | `d9be4da83b893b1c6a2006bc6bb769c3549c013e2fe3f65fa0f3cdd657141fd5` |

- Chromium 复现两个方案的实测及显式更正、15→12 分钟后重新筛查、区间跨过上限时暂停完整比较、精确十进制校验与过期请求拒绝。回执 SHA-256 为 `6f03e6e0700347e71e3c7a56bb4365aec37c991e8a1bb0f98cfc37794f21ae7a`，与开发环境逐字节一致。既有 v0.8、v0.9、上限确认和迟到确认回执复现。
- 认证 API 与禁网 CLI 回执按 `28bba69de8361bac5ad3182339c6defa6577b8292fe89f42c44e41ec432331cf` 逐字节复现。59 项加载源码摘要与检出一致，排序并紧凑编码的映射 SHA-256 为 `29d50d7e324edd6773e258f631c4764b75cc736ec24d839e906988ad037e7ed5`。固定公开评分、逐轮结果、原文锚点和 10 条修订诊断复现。
- 1400 项 Python 测试、11 个子测试和 4 项 Web 协议测试通过，Web 构建成功。Python 有一条既有 Starlette 弃用警告。新增费用为零。独立评价和 Apple 真机验证待完成。

后续处理已保存路线来源的冷恢复。补测确认在旧 `1.1.0` 备份中，活动路线和实测的专用回读随派生分析清除，原有撤回标记继续生效。 [既有恢复边界](CR07_ROUTE_WITHDRAWAL_RESTORE.md)
