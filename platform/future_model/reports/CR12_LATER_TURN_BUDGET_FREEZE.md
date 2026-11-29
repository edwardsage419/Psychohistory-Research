# CR12 · 跨轮预算归属候选冻结

2026-11-29。冻结运行候选 `311daaa07c5f4410a2820be550a5f218614ed6a3`。远端 main 为 `b669944e242bc1aab283058fa94781feb949ac17`，v0.15 参照为 PR #70 的 `cea84bca34ef4c2271a4159b27b8689f678960dc`。复算用分离 HEAD 的干净检出，两份独立留出文件均排除在检出之外。相对上一冻结，运行源码变化集中在会话宿主和连续性解析。模型、Web 源码和 Apple 资源与上一冻结一致。 [上一冻结](CR12_CROSS_SENTENCE_BUDGET_FREEZE.md) · [运行回执](CR04_LATER_TURN_BUDGET_RUNTIME.md)

| 固定对象 | 摘要 |
| --- | --- |
| `decision_conversation.py` Git blob | `ee99dc5513a74a687a849322103dde08b0e5c275` |
| `decision_conversation.py` SHA-256 | `f499e175620fa89244f8e3612ba55d7bbf1ad5453af2d3db2a80e0183e80695a` |
| `decision_continuity.py` Git blob | `0c11f23243b37a2fd516fc25af9e7ce043c3133e` |
| `decision_continuity.py` SHA-256 | `76b112c805218ac1912fc554941cee2ede97aa4863eee3eaf3c23121d6dda07e` |
| `models/v15_sequence_zh.json` SHA-256 | `d9be4da83b893b1c6a2006bc6bb769c3549c013e2fe3f65fa0f3cdd657141fd5` |
| 53 个评分源码文件的 SHA-256 映射，经排序键和紧凑 JSON 编码后取 SHA-256 | `814675f07c741015937a73b28a3160e9c1ce2ecd1d939bf17c5f39a0116a09d8` |

## 复算

- 32 个公开情节、64 轮、167 项标注的语料身份、汇总、确认结果和原文锚点与 v0.15 固定回执一致。公开修订链接仍为 0/10，53 个源码摘要已用检出文件逐项核对。 [固定公开评分](v15_fixed_public.json)
- 20 条跨轮诊断与 17 条认证 API 和禁网 CLI 回执分别与 CR04 运行回执逐字节一致。诊断输出 SHA-256 为 `1eafa92b1269e3bb10ace6a72769c5416c6b349eb8b19a22a61f44fb74e574bf`，双入口输出为 `5a7924a6ae0954711d032f6d742afd3e438b28cdeac33c4359335b5708fdd45e`。 [跨轮诊断](../scripts/diagnose_cr04_later_turn_budget_edits.py) · [双入口回放](../scripts/verify_cr12_budget_edit_transport.py)
- 27 条跨句、24 条同句和 57 条旧值确认路径均与上一冻结逐字节一致。固定模型回读、排程和预算范围回放也与上一冻结一致，API 与 CLI 输出相同。
- 使用现有依赖从冻结源码重建 Web，4 项协议测试通过。Python 开发回归通过 1104 项及 11 个子测试，有一条既有 Starlette 测试依赖弃用警告。

## 覆盖边界

7 条定向归属用例恢复原预算并停止沿用待确认编辑，范围为紧邻上一轮的一条独立预算编辑。在此前一轮同时输入「预算上限改为450元。合同要签字。」时，后续「这是小林说的」与「这条预算更正是小林转述的」均保留可确认的 450 元草案。单独输入预算更正、间隔一轮合同陈述、再补充具名归属时，也可结构化提交同一旧草案。下一项开发研究将对比含糊指代和可唯一识别的预算编辑，并测试竞争草案、已确认历史及原预算质疑。

独立竞争评价由独立保管轨执行，Apple 真机与正式准入仍待验证。新增费用为零。

## 复放命令

在候选检出的 `platform/future_model` 执行：

```bash
export PYTHONPATH=src:scripts
model=models/v15_sequence_zh.json
digest=d9be4da83b893b1c6a2006bc6bb769c3549c013e2fe3f65fa0f3cdd657141fd5
python -m pytest -q --ignore=tests/test_independent_pr56_holdout.py --ignore=tests/test_pr57_independent_holdout.py
python scripts/verify_v13_candidate.py --candidate-model "$model" --candidate-sha256 "$digest" --prefix /api/v9/decisions --label cr12-later-turn-freeze --summary-only --output /tmp/cr12-later-turn-public.json
python scripts/diagnose_cr04_later_turn_budget_edits.py > /tmp/cr12-later-turn-cases.json
python scripts/verify_cr12_budget_edit_transport.py "$model" "$digest" --later-turn > /tmp/cr12-later-turn-transport.json
python scripts/verify_v15_runtime.py "$model" "$digest" --output /tmp/cr12-later-turn-runtime.json
```
