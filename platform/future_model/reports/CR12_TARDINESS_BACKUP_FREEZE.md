# CR12 · 迟到来源冷恢复冻结

2026-11-29。固定运行候选 `e292c6588af0fda31621a825bcc07375bac87005` 位于 `codex/continuous-research`，远端 main 为 `b669944e242bc1aab283058fa94781feb949ac17`。复算使用带完整历史的干净分离检出，独立留出排除在检出之外。 [冷恢复实验](CR07_TARDINESS_BACKUP.md) · [确认冻结](CR12_TARDINESS_CONFIRMATION_FREEZE.md)

| 固定对象 | Git blob | SHA-256 |
| --- | --- | --- |
| `decision_records.py` | `1f59abafc87d3e70b876fdc63ed52b6d0f39f6b2` | `b04523ca849c309b3b5fe4ff6b9a1807369b20366d6b53d2360da131d0ae74f9` |
| `models/v15_sequence_zh.json` | `4cabe1ed60832351e8f69ed5972654eaff7fde73` | `d9be4da83b893b1c6a2006bc6bb769c3549c013e2fe3f65fa0f3cdd657141fd5` |

59 项运行源码摘要与检出一致。排序并紧凑编码为 JSON 后的摘要映射 SHA-256 为 `ad718fcbd867c3a8fc69038b4de0b48312dff8c93859d86c11697db85e38c1e3`。

## 复算结果

- 重复冷恢复、旧签名备份、多修订旧记录、混合备份及重复恢复通过。两个入口的签名记录回读一致，冷恢复保留来源链并要求重新计算。撤回后的只读路径保持 `NO_CONFIRMED_MATCH`。历史内容摘要拒绝已经重新签名的合成篡改。
- 明确确认及只读回执均与上一冻结逐字节一致。固定公开语料、评分、确认、原文锚点和 10 条修订诊断复现。
- 1365 项 Python 测试、11 个子测试与 4 项 Web 协议测试通过，Web 构建成功。Python 有一条既有 Starlette 弃用警告。新增费用为零。独立评价和 Apple 真机验证待完成。

下一项在本地网页展示经服务器核对的迟到确认选择，按月份、通勤方式及原文明确确认，显示准确的被替换条目。将真实 Chromium 的请求和账本对照认证 API 与禁网 CLI。
