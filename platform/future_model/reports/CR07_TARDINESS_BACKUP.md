# CR07 · 迟到天数来源冷恢复

2026-11-29。开发基线为 `867d526e5c0ccc30090eb54c1a46aebdd5b761eb`，迟到确认候选为 `9246624631044ca8d989630585d291a483e2dfc3`。样例为合成材料，使用临时本地记录库，新增费用为零。 [确认冻结与冷恢复基线](CR12_TARDINESS_CONFIRMATION_FREEZE.md)

带原文来源的迟到观察保存到可核验快照。新审计字段记录公历月、通勤方式、天数、原句、来源候选、原文摘要、来源修订、最初来源、替代条目和撤回。字段进入备份签名和本地历史摘要。有此字段时备份采用 `1.5.0`。普通开放属性 `1.4.0` 和更早格式仍可使用。只有获得本地记录授权后才能查看审计历史。

| 对照 | 保存、恢复和再次导出 |
| --- | --- |
| 有效更正 | 三天和两天的替代关系经过两次冷恢复；授权回读返回两天和原句 |
| 撤回后明确保存 | 完整保留 `SUPERSEDED` 和 `WITHDRAWN`；回读为 `NO_CONFIRMED_MATCH`，旧快照无法回滚 |
| 旧格式仍有可核对的分析 | 在签名备份的明确恢复中提取原有来源，按整条记录更新历史摘要；重复恢复保持同一快照 |
| 冷恢复混合备份 | 逐快照核对新旧格式；已经保存的来源与可恢复的旧来源均再次导出 |

冷恢复后的计算快照为 `RECOMPUTE_REQUIRED`，历史回读权限为 `NONE`。在完整记录库里确认导入旧备份时，可以增加已核对的来源审计并保留有效分析。此前冷恢复已清除来源链的旧副本仍可读回有效值，丢失的来源链需要仍保留完整分析的备份。篡改摘要时，普通签名校验拒绝；使用合成测试库的签名密钥重新签名后，本地历史摘要仍拒绝该改动。

认证 API 和禁网 CLI 各完成一次真实冷恢复，读回一致的 `SUPERSEDED`、`USER_CONFIRMED` 来源链和 `RECOMPUTE_REQUIRED`。回执对照的 SHA-256 为 `d67d6fb9264a18f1cd69b0f6f729ca581a52529d9adf6b732c27812d4a71fc3d`。 [定向回归](../tests/test_decision_tardiness_confirmation.py)

固定 v0.15 公开评分、确认结果、原文锚点、10 条修订及历史迟到只读回执与上一冻结一致。1365 项 Python 测试、11 个子测试和 4 项 Web 协议测试通过，Web 构建成功。Python 有一条既有 Starlette 弃用警告。独立评价和 Apple 真机验证待完成。

## 复算

在 `platform/future_model` 中运行。

```bash
export PYTHONPATH=src:scripts
python -m pytest -q tests/test_decision_tardiness_confirmation.py tests/test_decision_records.py tests/test_v15_open_recall.py
python scripts/verify_cr07_tardiness_confirmation.py models/v15_sequence_zh.json d9be4da83b893b1c6a2006bc6bb769c3549c013e2fe3f65fa0f3cdd657141fd5
python -m pytest -q --ignore=tests/test_independent_pr56_holdout.py --ignore=tests/test_pr57_independent_holdout.py
```
