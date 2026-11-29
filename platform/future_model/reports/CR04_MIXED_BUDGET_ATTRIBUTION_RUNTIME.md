# CR04 · 同轮预算归属运行回执

2026-11-29。在 `3a0b36bc6690b290a565cce82c8a5d22811b4097` 的诊断基础上接入 v0.9 宿主。固定模型 SHA-256 为 `d9be4da83b893b1c6a2006bc6bb769c3549c013e2fe3f65fa0f3cdd657141fd5`。 [同轮诊断](CR04_MIXED_BUDGET_ATTRIBUTION.md) · [上一冻结](CR12_NAMED_BUDGET_ATTRIBUTION_FREEZE.md)

## 接入范围

- 对唯一且完整的顶层报告句，先解析其归属并核对旧编辑身份，再在原坐标用等长空格屏蔽报告句，解析其余材料。会话记录、原文摘要和只读候选解析继续使用原文。归属回执包含报告、主体和目标的原文跨度及旧编辑来源修订。
- 报告的伪编辑退出竞争，独立预算更正仍按新修订生成待确认草案。若归属解除原预算的一项待核对标记，后续解析可利用恢复的原依据，包括「600元的预算上限改为480元」一类有明确旧值的编辑。更早或独立来源的质疑继续生效。
- 句界识别保留引号和括号内的内容，排除疑问语气、未完条件、后接条件限定及未完转述开头。裸指代限于本轮开头。第一人称的具名说明不会替换原草案的确认资格。撤回归属仍受当前焦点约束。

## 复算

- 32 条作者用例中，宿主准确绑定 18 条预期归属中的 16 条，14 条对照无误绑。六条预期可提交的新更正全部可显式确认，原基线为四条。22 条指定独立义务均保留。带退款前提的 480 元仍留有 `VERIFY_CONDITION`，当前结构化更正入口没有可独立确认的草案。两次回放输出逐字节一致，SHA-256 为 `b2e215029f9bb0621ada58cdb5b7a0c6ff295dec35dd7e0251b7aaee09ac3eed`。
- 认证 API 与禁网 CLI 的 32 条回执一致，前一冻结的 25 条逐条复现。新用例覆盖旧草案拒绝、新草案确认、明确旧值、独立步行义务、退款前提、撤回，以及第一人称和疑问对照。两次输出逐字节一致，SHA-256 为 `f9a863e6b4be60568fbcb495e9f8276be2b00e52c46096ad9b74c81b8ca0fc05`。 [双入口回放](../scripts/verify_cr12_budget_edit_transport.py)
- 早期五组预算回放及模型回读、排程和预算范围回执逐字节一致。固定公开语料、汇总、确认结果与来源锚点与 v0.15 一致，公开修订链接仍为 0/10。Web 构建及四项协议测试通过。Python 开发回归通过 1137 项和 11 个子测试，有一条既有 Starlette 弃用警告。 [固定公开评分](v15_fixed_public.json)

逗号后用「另外」开启新要求以及先提出 480 元、再点名旧 450 元的两种写法仍待验证。前者的 450 元草案仍可提交；后者的新 480 元草案可提交，归属来源仍未单独记录。未接触独立留出集，新增费用为零。

在 `platform/future_model` 执行：

```bash
export PYTHONPATH=src:scripts
model=models/v15_sequence_zh.json
digest=d9be4da83b893b1c6a2006bc6bb769c3549c013e2fe3f65fa0f3cdd657141fd5
python scripts/diagnose_cr04_mixed_budget_attribution.py
python scripts/verify_cr12_budget_edit_transport.py "$model" "$digest" --mixed-turn
python scripts/verify_v13_candidate.py --candidate-model "$model" --candidate-sha256 "$digest" --prefix /api/v9/decisions --label cr04-mixed-budget-runtime --summary-only --output /tmp/cr04-mixed-budget-runtime-public.json
python -m pytest -q --ignore=tests/test_independent_pr56_holdout.py --ignore=tests/test_pr57_independent_holdout.py
```
