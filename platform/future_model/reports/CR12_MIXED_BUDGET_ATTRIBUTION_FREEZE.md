# CR12 · 同轮预算归属候选冻结

2026-11-29。运行候选固定为 `e7e70d1da57205f55dcf3973839ae5aba8fae990`。远端 main 为 `b669944e242bc1aab283058fa94781feb949ac17`，v0.15 参照为 PR #70 的 `cea84bca34ef4c2271a4159b27b8689f678960dc`。复算使用分离 HEAD 的干净检出，两份独立留出文件排除在检出之外。相对上一冻结，运行源码变化为会话宿主、连续性解析和语言解析。模型、Web 源码和 Apple 资源保持原版本。 [上一冻结](CR12_NAMED_BUDGET_ATTRIBUTION_FREEZE.md) · [运行回执](CR04_MIXED_BUDGET_ATTRIBUTION_RUNTIME.md)

| 固定对象 | Git blob | SHA-256 |
| --- | --- | --- |
| `decision_conversation.py` | `74b80cac71caf9ef449f31d7b425897aba4ee081` | `46ef501bacfe8e04c529905331d97dc06f71dab863e4c57c300172d145cf47d0` |
| `decision_continuity.py` | `929fa83a58049b39bd6e8fead770564bc4457f0d` | `e995b850a82005c79974a4b13e956ea45301d206afb79bd55e3f0ee2565cf0e0` |
| `decision_language.py` | `8f0640b93307e603f9aed6a3067eb026dbe618f0` | `cf3890f6e4a19403a070859897036d061b83ce9fe3e9b39df3a0c21080410c7a` |
| `models/v15_sequence_zh.json` | — | `d9be4da83b893b1c6a2006bc6bb769c3549c013e2fe3f65fa0f3cdd657141fd5` |

53 个评分源码摘要均与检出文件一致。摘要映射按键排序并用紧凑 JSON 编码后的 SHA-256 为 `0693e012276bc86380ebc4683d7dfa124ed1319c3cf697ee87bec659e0aa2ddc`。

## 复算

- 32 条作者回放及 32 条认证 API／禁网 CLI 回执分别与运行回执逐字节一致。输出 SHA-256 分别为 `b2e215029f9bb0621ada58cdb5b7a0c6ff295dec35dd7e0251b7aaee09ac3eed` 和 `f9a863e6b4be60568fbcb495e9f8276be2b00e52c46096ad9b74c81b8ca0fc05`。 [作者回放](../scripts/diagnose_cr04_mixed_budget_attribution.py) · [双入口回放](../scripts/verify_cr12_budget_edit_transport.py)
- 五组早期预算诊断及模型回读、排程、预算范围回放与上一冻结逐字节一致。上一冻结的 25 条入口回执逐条复现。
- 固定公开评分覆盖 32 个情节、64 轮、167 项标注。语料身份、评分汇总、确认结果和来源锚点与 v0.15 一致。完整回执复查 10 条修订，标记 7/10、账本链接 0/10、分析发布 0 次。8 条的前一轮没有结构化主张。 [固定评分](v15_fixed_public.json) · [分阶段回放](../scripts/diagnose_cr04_revisions.py)
- 用已有依赖从冻结源码重建 Web，4 项协议测试通过。Python 开发回归通过 1137 项及 11 个子测试，有一条既有 Starlette 弃用警告。

## 下一项研究

同轮预算归属仍有两处边界。逗号后用「另外」开启新要求时，旧 450 元草案仍可显式提交。先提出新 480 元、随后点名旧 450 元时，新草案可提交，旧草案已失效，来源归属尚未建立。第一种直接影响旧草案资格，第二种主要缺少来源记录，均保留在待验证队列。

下一项优先验证固定公开 L03 的退款事实反转，因为它在前态和修订识别两处都存在缺口。回放原例及「课程停课不能退款」到「课程停课现在可退款500元，之前说不能退款不对」的简化对照，前后均无账本主张或编辑；简化新句已有退款语义属性，旧句只有退款概念。「同学说……但还没有书面确认」则提供第三方转述对照。研究将区分退款可能性、适用条件、退款金额和实际到账，比较能否保留原文身份及前值而不增加确认权限。公开评分口径保持固定。

独立竞争评价由保管轨开展，Apple 真机和正式准入仍待验证。新增费用为零。

## 复放命令

在候选检出的 `platform/future_model` 执行：

```bash
export PYTHONPATH=src:scripts
model=models/v15_sequence_zh.json
digest=d9be4da83b893b1c6a2006bc6bb769c3549c013e2fe3f65fa0f3cdd657141fd5
python -m pytest -q --ignore=tests/test_independent_pr56_holdout.py --ignore=tests/test_pr57_independent_holdout.py
python scripts/verify_v13_candidate.py --candidate-model "$model" --candidate-sha256 "$digest" --prefix /api/v9/decisions --label cr12-mixed-budget-freeze --output /tmp/cr12-mixed-budget-public.json
python scripts/diagnose_cr04_revisions.py /tmp/cr12-mixed-budget-public.json --confirmed-scope-probe
python scripts/diagnose_cr04_mixed_budget_attribution.py > /tmp/cr12-mixed-budget-cases.json
python scripts/verify_cr12_budget_edit_transport.py "$model" "$digest" --mixed-turn > /tmp/cr12-mixed-budget-transport.json
python scripts/verify_v15_runtime.py "$model" "$digest" --output /tmp/cr12-mixed-budget-runtime.json
```
