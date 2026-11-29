# CR04 · 跨轮预算归属运行回执

2026-11-29。在 `bae873a8f0215016bf9e1a958282f20e539e300a` 的 20 条诊断用例上接入 v0.9 可信宿主。沿用冻结 v0.15 模型，SHA-256 为 `d9be4da83b893b1c6a2006bc6bb769c3549c013e2fe3f65fa0f3cdd657141fd5`。 [诊断基线](CR04_LATER_TURN_BUDGET_EDITS.md)

## 会话和账本

- 对整轮第三方报告，只读路径记录归属。上一轮整轮为一条可操作预算编辑时，回执关联具体来源修订、原文跨度、报告主体及原依据。待确认更正还核对当前草案标识，待撤回还核对上一轮显示的撤回焦点。
- 关联的更正草案转为 `DISMISSED`，原条件的本次质疑解除。已过期草案保持 `OBSOLETE`，较早的独立质疑继续生效。原始语义轮次和已确认账本历史保留。
- 归属后的「对」不会继承原撤回焦点。用户仍能用当前修订、确切原依据和明确授权独立发起撤回。重复输入原更正文本会生成来源修订独立的新草案。
- 独立报告、第一人称、否定归属及引号例句保留普通解析。包含独立陈述、历史前缀或竞争编辑的上一轮不做跨轮自动关联，隔轮回指及开放词表仍待验证。

## 复算结果

20 条自编诊断中，7 条归属用例的原 600 元预算恢复为 `USER_CONFIRMED`。其中 4 条更正草案拒绝当前修订的显式确认，3 条撤回建议的后续简短应答保留原预算。已确认更正、已完成撤回及独立后续的对照行为符合预期。输出 SHA-256 为 `1eafa92b1269e3bb10ace6a72769c5416c6b349eb8b19a22a61f44fb74e574bf`。

认证 API 与禁网 CLI 的 17 条回执逐条一致，两次运行输出逐字节一致。更正场景拒绝旧会话修订和当前修订对已搁置草案的提交。撤回场景拒绝缺少授权的结构化请求。回执 SHA-256 为 `5a7924a6ae0954711d032f6d742afd3e438b28cdeac33c4359335b5708fdd45e`。 [入口回放](../scripts/verify_cr12_budget_edit_transport.py)

公开评分的 `corpora`、`summary`、`confirmation_outcomes`、`source_candidate_anchors` 与固定 v0.15 回执相同。公开修订链接仍为 0/10。Web 构建与 4 项协议测试通过。Python 开发回归通过 1104 项及 11 个子测试，有一条既有 Starlette 测试依赖弃用警告。未接触独立留出集，新增费用为零。 [固定评分](v15_fixed_public.json)

在 `platform/future_model` 执行以下命令。

```bash
export PYTHONPATH=src:scripts
model=models/v15_sequence_zh.json
digest=d9be4da83b893b1c6a2006bc6bb769c3549c013e2fe3f65fa0f3cdd657141fd5
python scripts/diagnose_cr04_later_turn_budget_edits.py
python scripts/verify_cr12_budget_edit_transport.py "$model" "$digest" --later-turn
python scripts/verify_v13_candidate.py --candidate-model "$model" --candidate-sha256 "$digest" --prefix /api/v9/decisions --label cr04-later-turn-runtime --summary-only --output /tmp/cr04-later-turn-runtime-public.json
python -m pytest -q --ignore=tests/test_independent_pr56_holdout.py --ignore=tests/test_pr57_independent_holdout.py
```
