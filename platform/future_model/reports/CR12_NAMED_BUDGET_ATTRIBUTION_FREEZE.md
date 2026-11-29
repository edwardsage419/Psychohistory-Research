# CR12 · 具名预算归属候选冻结

2026-11-29。冻结运行候选 `a628236428e552c614bc1ed50b672f84181b2166`。远端 main 为 `b669944e242bc1aab283058fa94781feb949ac17`，v0.15 参照为 PR #70 的 `cea84bca34ef4c2271a4159b27b8689f678960dc`。复算使用分离 HEAD 的干净检出，两份独立留出文件排除在检出之外。相对上一冻结，运行源码变化集中在会话宿主和连续性解析。模型、Web 源码和 Apple 资源与上一冻结一致。 [上一冻结](CR12_LATER_TURN_BUDGET_FREEZE.md) · [运行回执](CR04_NAMED_BUDGET_ATTRIBUTION_RUNTIME.md)

| 固定对象 | 摘要 |
| --- | --- |
| `decision_conversation.py` Git blob | `4cc54e9243208ffe1102aa2607a4b14edb3e5cad` |
| `decision_conversation.py` SHA-256 | `f3f72f02ae6253bc3f4130037627825ae47210f1ef8da44394b1248204cf0c7c` |
| `decision_continuity.py` Git blob | `2edf4f5fc9fe34a33c575e05424aaa689168e300` |
| `decision_continuity.py` SHA-256 | `c60c0339b0952fe9da1a3e7604f8a176168dd052c26d06537223f81450a76863` |
| `models/v15_sequence_zh.json` SHA-256 | `d9be4da83b893b1c6a2006bc6bb769c3549c013e2fe3f65fa0f3cdd657141fd5` |
| 53 个评分源码文件的 SHA-256 映射，经排序键和紧凑 JSON 编码后取 SHA-256 | `0a4515fbd1f2a730fd4771ab502a5a7627082eb8eec9a9696da912895dd9534d` |

## 复算

- 固定公开评分覆盖 32 个情节、64 轮、167 项标注。语料身份、评分汇总、确认结果及来源锚点与 v0.15 固定回执一致，公开修订链接仍为 0/10。53 个源码摘要已逐项与检出文件核对。 [固定评分](v15_fixed_public.json)
- 32 条作者用例和 25 条认证 API／禁网 CLI 回执分别与运行回执逐字节一致。输出 SHA-256 分别为 `97471d8f7e90ab2380617dc3ed82b8b3b7cfd82bacc4228be263c4a7df38dc9a` 和 `200bb7bec7c133a13641f8f29546bb1c25d58e5b3697d1db704c2b17920fbe33`。 [作者回放](../scripts/diagnose_cr04_named_budget_attribution.py) · [双入口回放](../scripts/verify_cr12_budget_edit_transport.py)
- 前序 20 条跨轮、27 条跨句、24 条跨分句、57 次旧值确认及模型回读、排程、预算范围回执与上一冻结逐字节一致。上一冻结的 17 条入口回执全部复现。
- 从冻结源码使用现有依赖重建 Web，4 项协议测试通过。Python 开发回归通过 1119 项及 11 个子测试，有一条既有 Starlette 弃用警告。

## 同轮归属与新义务

在同一冻结检出中，先用合成两方案建立已确认的 600 元上限和未决的「500 元以内或提供接送」第三方析取，再提交「预算上限改为450元。」。每种后续输入使用新会话，并检查原草案当前修订的显式确认。8 条后续均未产生跨轮归属回执。

| 后续输入 | 冻结行为 |
| --- | --- |
| 「这是小林说的。步行时间要少于30分钟。」 | 450 元仍可确认，步行义务保留。 |
| 「这条预算更正是小林转述的。步行时间要少于30分钟。」及用分号连接 | 产生歧义更正，450 元显示为失效，600 元仍待核对，步行义务保留。 |
| 「450元那条预算更正是小林转述的。步行时间要少于30分钟。」及反序 | 产生未解析更正，450 元仍可确认，步行义务保留。 |
| 「450元那条预算更正是小林转述的。预算上限改为480元。」 | 450 元失效，480 元待确认，归属句留下额外的修订义务。 |
| 「这条预算更正是小林转述的。预算上限改为480元。」 | 两句均被标为冲突编辑，450 元失效，480 元未生成草案。 |
| 「小林说要签合同。预算上限改为480元。」 | 450 元失效，480 元待确认。 |

当前具名识别要求整轮满足报告句式，金额覆盖受限的阿拉伯数字人民币表达，回指最多跨过一轮无预算话题的陈述。后续 CR04 将比较按原文范围识别报告的办法，并验证新修订、独立义务、引号转述和条件作用域。

独立竞争评价待保管轨执行，Apple 真机和正式准入仍待验证。新增费用为零。

## 复放命令

在候选检出的 `platform/future_model` 执行：

```bash
export PYTHONPATH=src:scripts
model=models/v15_sequence_zh.json
digest=d9be4da83b893b1c6a2006bc6bb769c3549c013e2fe3f65fa0f3cdd657141fd5
python -m pytest -q --ignore=tests/test_independent_pr56_holdout.py --ignore=tests/test_pr57_independent_holdout.py
python scripts/verify_v13_candidate.py --candidate-model "$model" --candidate-sha256 "$digest" --prefix /api/v9/decisions --label cr12-named-budget-freeze --summary-only --output /tmp/cr12-named-budget-public.json
python scripts/diagnose_cr04_named_budget_attribution.py > /tmp/cr12-named-budget-cases.json
python scripts/verify_cr12_budget_edit_transport.py "$model" "$digest" --named-turn > /tmp/cr12-named-budget-transport.json
python scripts/verify_v15_runtime.py "$model" "$digest" --output /tmp/cr12-named-budget-runtime.json
```
