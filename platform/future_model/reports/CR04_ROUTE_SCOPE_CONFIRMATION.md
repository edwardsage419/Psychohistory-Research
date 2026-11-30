# CR04 · 公开 S02 车站上限更正

2026-11-29。开发基线为 `e720e5edd7f218ada750d74f635b03b0c447cb1d`。固定 v0.15 模型 SHA-256 为 `d9be4da83b893b1c6a2006bc6bb769c3549c013e2fe3f65fa0f3cdd657141fd5`。使用公开开发任务和合成实测值，新增费用为零。 [路线只读基线](CR04_FIXED_REVISIONS_REPLAY.md) · [网页确认冻结](CR12_TARDINESS_WEB_FREEZE.md)

| S02 路径 | 账本与分析 |
| --- | --- |
| “步行上限改为十二分钟，其他条件保留”，原路线待核对 | 保持只读，账本无路线更正，完整分析仍待证据 |
| 同一句，已确认十五分钟且明确选择对应来源 | 车站十五分钟 `SUPERSEDED`，同范围十二分钟 `USER_CONFIRMED` |
| “车站的步行上限改为十二分钟”，用既有具名入口明确确认 | 相同范围与账本替代结果 |

`confirm_route_scope_revision` 核对当前会话、两段原文的修订与锚点，以及仍有效的确切原条目，保留车站、分钟、原有时间及全方案适用范围。显式周末更正只可选择周末原条目。可明确确认的当前原文为单独的更正，或同一句加“其他条件保留”。原路线须有完整的独立表述。合在一起的附加条件、转述、方案范围和生效日期继续待核对。过期、重复、未确认和已撤回原条目均通过拒绝回放。

以 11 分钟和 13 分钟的同范围模拟实测作为对照。15 分钟上限下两个方案均通过。更正为 12 分钟并重新确认本轮范围后，11 分钟通过，13 分钟拒绝，独立到岗要求仍有效。缺少实测时保留未知。

已确认的路线更正继续保留最初的具名来源。“走路时间上限”等省略目的地的后续保持待核对，单独写明车站后可以替代当前十二分钟记录，附带范围限定时仍待明确核对。已有通用上限可通过自身账本关系明确更正。 [定向测试](../tests/test_decision_route_scope_review.py)

认证 API 与禁网 CLI 的实际回执一致，SHA-256 为 `de8c697e2a02bccb5a59946aabc2757b34f265eb34eabda31197e3cdd5b882df`。上一冻结的路线只读回执逐字节复现，固定公开评分及 10 条修订诊断保持一致。新入口目前在原生 API 和 CLI，专门的网页选择及 Apple 真机验证待开展。

74 项路线定向测试、1380 项 Python 测试、11 个子测试及 4 项 Web 协议测试通过，Web 构建成功。Python 有一条既有 Starlette 弃用警告。

## 复算

在 `platform/future_model` 中运行。

```bash
export PYTHONPATH=src:scripts
model=models/v15_sequence_zh.json
digest=d9be4da83b893b1c6a2006bc6bb769c3549c013e2fe3f65fa0f3cdd657141fd5
python scripts/verify_cr04_route_scope_confirmation.py "$model" "$digest"
python scripts/verify_cr12_route_scope_transport.py "$model" "$digest" --expect-held
python -m pytest -q tests/test_decision_route_scope_review.py
python -m pytest -q --ignore=tests/test_independent_pr56_holdout.py --ignore=tests/test_pr57_independent_holdout.py
```
