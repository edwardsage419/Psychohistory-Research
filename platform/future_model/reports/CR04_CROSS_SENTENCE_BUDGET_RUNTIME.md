# CR04 · 同一轮跨句预算更正接入候选运行

发布态宿主在同一输入轮内核对相邻句。明确回指的转述把说话人和预算编辑原文连接为无授权的归属边，名词性的预算更正说明归入该归属。跨句提到旧值时，宿主核对原文时态、主体、币种和连续历史金额，再匹配唯一有效的账本记录。独立陈述和引文示例保留现有处理。 [跨句对照](CR04_CROSS_SENTENCE_BUDGET_EDITS.md) · [前一冻结](CR12_BUDGET_EDIT_FREEZE.md)

27 条回放全部匹配预期，消除原宿主的 12 条误选，补回一条匹配的省略式更正。名词性“这条预算更正是小林转述的”只产生一条更正，原 600 元仍为已确认。另有回归覆盖跨句转述撤回，输入“对”后原预算保持已确认。独立撤回仍可确认。所测原文跨度和归属边均能切回对应文字。

跨句回放两次逐字节一致，SHA-256 为 `49058f8b55ab9425567745e36c501cdd255c2d6fb3f01cece2abc057b3cb7347`。24 条同句案例和 57 次旧值确认路径仍逐字一致，固定公开开发评分与 v0.15 一致。认证 API 与禁网 CLI 的 9 条更正回放结果相同，此前跨句转述的错配已消失。 [跨句回放](../scripts/diagnose_cr04_cross_sentence_budget_edits.py) · [入口回放](../scripts/verify_cr12_budget_edit_transport.py)

13 项定向回归从失败转为通过。完整 Python 开发回归通过 1088 项和 11 个子测试，有一条既有 Starlette 测试依赖弃用警告。

额外跨轮探针确认，“预算上限改为 450 元”后的下一轮才输入“这是小林说的”时，前一轮的待确认更正仍可被显式提交。下一次冻结将保留这一边界。新增费用为零，独立留出继续隔离。

```bash
cd platform/future_model
PYTHONPATH=src:scripts python scripts/diagnose_cr04_cross_sentence_budget_edits.py
```
