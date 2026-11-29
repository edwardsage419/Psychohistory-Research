# CR04 · 具名预算归属运行回执

2026-11-29。在 `23eb9bf26c9a671e1ccad04e8e10b3f7b20b2cdf` 的诊断基础上接入 v0.9 宿主。固定模型的 SHA-256 为 `d9be4da83b893b1c6a2006bc6bb769c3549c013e2fe3f65fa0f3cdd657141fd5`。 [诊断](CR04_NAMED_BUDGET_ATTRIBUTION.md) · [上一冻结](CR12_LATER_TURN_BUDGET_FREEZE.md)

## 运行规则

- 整轮具名报告先按报告处理，再从本会话最近两个原始轮次选择唯一兼容来源。匹配使用更正或撤回、可选的人民币金额、账本原依据、原文跨度和来源修订。竞争、失效及已处理来源仍参与消歧。第一人称说明和无法唯一定位的具名报告保留原草案资格。
- 裸指代继续要求上一轮为独立编辑。具名更正可在混合轮中选择编辑跨度，也可跨过一轮无预算话题的陈述。撤回必须对应当前焦点。已有的明确结构化撤回仍按原授权流程处理。
- 仅停止使用所选编辑的确认路径和对应义务跨度。混合轮的历史旧值、步行底线和独立预算核对义务继续可见，其他来源留下的质疑继续生效。对已确认或已撤回的账本记录保留原历史。归属回执权限为 `NONE`。

## 复算结果

- 32 条作者用例逐条符合预期。11 条更正草案被略过，1 条待撤回建议解除预算质疑。12 条中有 11 条原预算恢复已确认，另 1 条保留较早 450 元编辑的质疑。此前能提交的 10 条更正现已拒绝。20 条对照均没有产生错误绑定。两次运行输出逐字节一致，SHA-256 为 `97471d8f7e90ab2380617dc3ed82b8b3b7cfd82bacc4228be263c4a7df38dc9a`。
- 25 条认证 API 与禁网 CLI 回执逐条一致，上一冻结的 17 条回执全部复现。新增对照包括混合与隔轮、第一人称、同金额与异金额竞争、混合撤回及独立步行义务。两次运行输出逐字节一致，SHA-256 为 `200bb7bec7c133a13641f8f29546bb1c25d58e5b3697d1db704c2b17920fbe33`。 [双入口回放](../scripts/verify_cr12_budget_edit_transport.py)
- 固定公开语料、汇总、确认结果与候选原文锚点均与 v0.15 固定回执一致，公开修订链接仍为 0/10。Web 构建与 4 项协议测试通过。Python 开发回归通过 1119 项和 11 个子测试，有一条既有的 Starlette 弃用警告。旧版 20 条跨轮、27 条跨句、24 条相邻分句及 57 条旧值回放逐字节一致，旧版模型、排程和预算范围运行回执亦复现。 [固定公开评分](v15_fixed_public.json)

具名报告当前覆盖整轮的更正或撤回表达，金额覆盖受限阿拉伯数字人民币写法。报告和新要求同轮出现、开放式归属以及跨度更长的回指仍待验证。未接触独立留出集，新增费用为零。

在 `platform/future_model` 执行：

```bash
export PYTHONPATH=src:scripts
model=models/v15_sequence_zh.json
digest=d9be4da83b893b1c6a2006bc6bb769c3549c013e2fe3f65fa0f3cdd657141fd5
python scripts/diagnose_cr04_named_budget_attribution.py
python scripts/verify_cr12_budget_edit_transport.py "$model" "$digest" --named-turn
python scripts/verify_v13_candidate.py --candidate-model "$model" --candidate-sha256 "$digest" --prefix /api/v9/decisions --label cr04-named-budget-runtime --summary-only --output /tmp/cr04-named-budget-runtime-public.json
python -m pytest -q --ignore=tests/test_independent_pr56_holdout.py --ignore=tests/test_pr57_independent_holdout.py
```
