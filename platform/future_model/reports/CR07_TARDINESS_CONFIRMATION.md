# CR07 · 迟到天数确认与更正

2026-11-29。开发基线为 `e74f869835ccfbb7ca01275e83cc91af59f1674e`，远端 main 为 `b669944e242bc1aab283058fa94781feb949ac17`。沿用 v0.15 自主序列模型 `models/v15_sequence_zh.json`，SHA-256 为 `d9be4da83b893b1c6a2006bc6bb769c3549c013e2fe3f65fa0f3cdd657141fd5`。样例为公开开发或合成材料，均在本地运行，新增费用为零。 [上一冻结](CR12_TARDINESS_HISTORY_FREEZE.md)

## 记录与来源

| 路径 | 账本结果 |
| --- | --- |
| 明确命名对象并记录或更正 | 2024-02 骑车上班三天 `SUPERSEDED`，两天 `USER_CONFIRMED` |
| 自然语言观察和更正，经两次明确确认 | 同一账本范围内得到相同结果。来源保留各自原句及原始提交修订 |
| 继续明确更正至四天，再撤回 | 三天和两天均为 `SUPERSEDED`，四天为 `WITHDRAWN`。撤回后重放旧选择被拒绝 |

认证 API 与禁网 CLI 都支持 `confirm_tardiness_observation`。请求携带当前会话标识、实例及修订、回执候选 ID、原文提交修订和明确确认。更正须另带仍有效的账本条目 ID。主机核对原始用户文本、连续原文区间及 SHA-256，保存公历月、通勤方式、当前来源和最初来源。更正使用准确指向的当前条目并保持同一最初来源。相对月份在原文提交日按 UTC 解析。后续无作用域更正要求相邻用户原文中有可核对的唯一先行观察。

同值异交通方式、过期会话、原文重复但修订号不同、同范围已有待核对记录及未明确确认均经过回归。疑问、假设、他人记录、部分月份、迟到次数及其他月份的回执均未替换已确认的原观察。相同公历月、通勤方式和属性使用直接命名入口时，整天数须在当月日数内。 [回归测试](../tests/test_decision_tardiness_confirmation.py)

本地已保存分析保留完整的确认和替代链。单独授权回读后返回最新保存的两天及其原文，回执权限为 `NONE`。对话撤回后，经明确保存的新快照不再返回该值，且撤销存储授权后无法回读。既有备份开放属性回执的完整来源链经冷恢复后的保留情况留待下一轮复算。此阶段的确认入口为认证 API 与本地 CLI，迟到来源选择界面和 Apple 真机验证待开展。 [现有备份来源协议](CR07_OPEN_SOURCE_AUDIT.md)

## 回归与复算

- 双入口明确确认回执相同，配套输出 SHA-256 为 `12bfa91eec8bd6942367f4431c3ecbdbe986b9626352f219faf813feb92a6e32`。19 项定向用例覆盖明确确认、范围冲突、替代链、撤回和本地回读。
- 68 条既有诊断与两个入口各 71 条既有回执都与上一冻结逐字节一致。固定公开语料、摘要、确认结果、原文锚点及 10 条修订对照一致，公开修订链接仍为 0/10。报价、小数、步行、条件、路线、插座和退款对照也逐字节一致。 [冻结参照](CR12_TARDINESS_HISTORY_FREEZE.md)
- 排除独立留出后，1359 项 Python 测试、11 个子测试与 4 项 Web 协议测试通过，Web 构建成功。Python 有一条既有 Starlette 弃用警告。

在 `platform/future_model` 中运行。

```bash
export PYTHONPATH=src:scripts
model=models/v15_sequence_zh.json
digest=d9be4da83b893b1c6a2006bc6bb769c3549c013e2fe3f65fa0f3cdd657141fd5
python scripts/verify_cr07_tardiness_confirmation.py "$model" "$digest"
python scripts/diagnose_cr04_tardiness_history.py
python scripts/verify_cr12_tardiness_history_transport.py "$model" "$digest"
python -m pytest -q tests/test_decision_tardiness_confirmation.py
```
