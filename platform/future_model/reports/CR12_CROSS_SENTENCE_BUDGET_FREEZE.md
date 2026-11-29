# CR12 · 跨句预算更正候选冻结

候选固定为 `a86991899b0b8cd3c0d754b8ac369c6dda27d709`。远端 main 为 `b669944e242bc1aab283058fa94781feb949ac17`，v0.15 参照仍为 Draft #70 的 `cea84bca34ef4c2271a4159b27b8689f678960dc`。复算使用干净本地检出，排除两份独立留出入口。相对上一冻结，运行源码变化集中在 `decision_continuity.py`，模型、Web 源码和 Apple 资源一致。 [上一冻结](CR12_BUDGET_EDIT_FREEZE.md) · [跨句运行回执](CR04_CROSS_SENTENCE_BUDGET_RUNTIME.md)

| 固定对象 | 摘要 |
| --- | --- |
| `src/psychohistory/decision_continuity.py` Git blob | `c06fc50806a6b537e8afa0d8992fcf1a3a1fab91` |
| `src/psychohistory/decision_continuity.py` SHA-256 | `80fbd9b1ed935bc9ac10afd586088efb5a0565116e19edadfc996a7f6d8c9dac` |
| `models/v15_sequence_zh.json` SHA-256 | `d9be4da83b893b1c6a2006bc6bb769c3549c013e2fe3f65fa0f3cdd657141fd5` |
| 53 个评分源码文件摘要，经排序键、紧凑 JSON 编码后取 SHA-256 | `7925894fb31bf58e02a2db8c45f3678557293271acc8e19b029a5b5a113775aa` |

显式注册固定模型后复跑 32 个情节、64 轮、167 项标注。公开语料身份、汇总、确认结果和原文锚点与 v0.15 一致。53 个源码摘要与检出逐项核对。27 条跨句案例、24 条同句案例和旧的 57 条确认路径分别与接入回执逐字节一致。Web 构建和四项协议测试通过。 [固定公开评分](v15_fixed_public.json)

干净检出的完整 Python 开发回归通过 1088 项和 11 个子测试，有一条既有 Starlette 测试依赖弃用警告。

认证 API 和禁网 CLI 的 15 条更正回放一致，8 条需搁置的输入保留原预算。匹配的更正及撤回在确认后改变账本，独立后续转述保留本人更正的确认路径。模型回读、排程及上一批 4 条预算作用域回放也一致。更正回执两次逐字节相同，SHA-256 为 `cba1ebace8e804641a25913723884eeafcb99f0f2e227f9669361be3e4f3c0b5`。 [更正入口回放](../scripts/verify_cr12_budget_edit_transport.py)

两个入口均复现跨轮边界。先提出 450 元更正，下一轮补充“这是小林说的”后，450 元仍待确认，显式提交仍可替换原 600 元。固定公开集修订链覆盖仍为 0/10。独立竞争评价、Apple 真机验证和正式准入仍待开展。新增费用为零。

将更新的入口脚本复制到检出之外，从固定检出的 `platform/future_model` 执行。

```bash
cd platform/future_model
export PYTHONPATH=src:scripts
model=models/v15_sequence_zh.json
digest=d9be4da83b893b1c6a2006bc6bb769c3549c013e2fe3f65fa0f3cdd657141fd5
python -m pytest -q --ignore=tests/test_independent_pr56_holdout.py --ignore=tests/test_pr57_independent_holdout.py
python scripts/verify_v13_candidate.py --candidate-model "$model" --candidate-sha256 "$digest" --prefix /api/v9/decisions --label cr12-cross-sentence-freeze --summary-only --output /tmp/cr12-cross-public.json
python scripts/verify_v15_runtime.py "$model" "$digest" --output /tmp/cr12-cross-runtime.json
python /tmp/verify_cr12_budget_edit_transport.py "$model" "$digest" --cross-sentence
```
