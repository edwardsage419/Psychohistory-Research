# CR04 · S03 明确日期的条件求值

2026-11-30 UTC。以 `fc9a00ebc6b0b58349a596dc6b6eb5a039663891` 为基线，认证 API、离线 CLI 和本地 v0.9 网页支持核对具体答疑场次及是否需要加班。查询绑定会话实例、当前修订、原行动及其修订、触发条件和后件原文。结果回执包含核对时点和依赖摘要，`authority` 为 `NONE`。 [日期和证据对照](CR04_DATED_CONDITIONAL_EVIDENCE.md)

| 输入 | 实际求值 |
| --- | --- |
| 用户核对所选日期需要加班 | `APPLIES`，该日期满足取消条件 |
| 用户核对所选日期无需加班 | `DOES_NOT_APPLY`，该日期的触发条件不成立 |
| 条件未知、同日依据冲突或证据来自另一个星期五 | `UNKNOWN`。冲突保留两种依据，另一天的报告无法完成本次核对 |
| 日期星期与原文不同，或场次已过去 | `UNKNOWN`，给出星期不一致或过期原因。过期按 UTC 判断，网页展示核对时点 |
| 页面切换日期和会话继续 | 更换日期清空加班选择和来源。后续对话后旧请求返回 422。缺少明确提交的核对返回 403 |

七项双入口条件及四项错误请求复现。浏览器复验日期未知、需要加班、无需加班、换到另一个星期五后的未知、星期不一致与过期修订。直接调用者改写回执的展示内容时，当前会话仍可按原文复算。该查询保留原行动、决策账本和本地保存授权，由用户决定最终行动。 [定向测试](../tests/test_decision_conditional_cancellation.py)

认证 API 与离线 CLI 回执的 SHA-256 为 `6e7fc8701df7528a5572814f0465ad972e760f0cc390b5d7c2ce6dfab3f1c44f`。Chromium 回执为 `b8f9fd9c69c34bca530c172b10f0ebd230c2921e75dacb2c996f791290c23cec`。已有 S03 来源回执、固定公开评分、轮次、锚点和十条阶段诊断复现。54 项条件定向测试与 5 项 Web 协议测试通过。新增费用为零。独立评价和 Apple 真机验证待完成。 [双入口](../scripts/verify_cr04_dated_cancellation.py) [浏览器](../scripts/browser_cr04_conditional_cancellation.py)

```bash
cd platform/future_model
npm --prefix web run build
export PYTHONPATH=src:scripts
model=models/v15_sequence_zh.json
digest=d9be4da83b893b1c6a2006bc6bb769c3549c013e2fe3f65fa0f3cdd657141fd5
python scripts/verify_cr04_dated_cancellation.py "$model" "$digest"
python scripts/browser_cr04_conditional_cancellation.py "$model" "$digest" --dated
```
