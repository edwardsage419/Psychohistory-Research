# CR12 · 具名路线原文冻结

2026-11-30 UTC。固定候选 `ad43ea65471a3189f4ba0387970e0f6cb4b3d30d` 位于 `codex/continuous-research`。远端 main 为 `b669944e242bc1aab283058fa94781feb949ac17`。复算采用带完整历史的干净分离检出，排除独立留出。 [原文范围](CR04_NAMED_ROUTE_SOURCE.md) · [S02 冻结](CR12_ROUTE_SCOPE_CONFIRMATION_FREEZE.md)

| 固定对象 | Git blob | SHA-256 |
| --- | --- | --- |
| `decision_conversation.py` | `2a1e9605753c70b0e6bc4e2cc8f4bd52feac6591` | `08109893a345e2858ea1c13228a3eaf430df7a322105db0383d36d8fd5f06853` |
| `decision_route_scope.py` | `2245f95c3d57f13e8761ad32f0c5d8b1dc2d49eb` | `f9a04484537655fe486063208ea624f72e232f73a0d4b45a778dd85e820afc0b` |
| `models/v15_sequence_zh.json` | `4cabe1ed60832351e8f69ed5972654eaff7fde73` | `d9be4da83b893b1c6a2006bc6bb769c3549c013e2fe3f65fa0f3cdd657141fd5` |

59 项加载源码摘要与检出一致。排序并紧凑编码的映射 SHA-256 为 `c27091f67ced15e80ccd3e72ffced17ea7e5d959ccc7ce31be7525d60afe2138`。

- 两个入口各拒绝 11 条原路线限定和 3 条具名更正限定。独立预算保留，当前改值撤回后旧上限仍处于替代状态。回执逐字节复现，SHA-256 为 `28bba69de8361bac5ad3182339c6defa6577b8292fe89f42c44e41ec432331cf`。S02 明确确认和只读回执及固定公开评分对照复现。
- 1397 项 Python 测试、11 个子测试和 4 项 Web 协议测试通过，Web 构建成功。Python 有一条既有 Starlette 弃用警告。独立评价和 Apple 真机验证待完成。新增费用为零。

继续 CR03 定语候选比较。沿用同一公开训练、校准和开发分区，先复算原首选与三候选重排，再检验训练内保守换头证据。 [既有重排实验](CR03_MODIFIER_RERANK.md)
