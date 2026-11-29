# CR12 · 预算更正权限候选冻结

候选固定为 `802c32d52ef330a6c7d34381ea2311fa3b885e15`。远端 main 为 `b669944e242bc1aab283058fa94781feb949ac17`，v0.15 参照仍为 Draft #70 的 `cea84bca34ef4c2271a4159b27b8689f678960dc`。复算使用独立的干净本地检出，两份独立留出入口从检出中排除。相对上一冻结，只有账本连续性和会话宿主两处运行源码变化。模型、Web 源码和 Apple 资源一致。 [上一冻结](CR12_BUDGET_SCOPE_FREEZE.md) · [预算更正接入](CR04_ADJACENT_BUDGET_RUNTIME.md)

| 固定对象 | 摘要 |
| --- | --- |
| `decision_continuity.py` Git blob | `ff6d15c67d19211b212609bc874f2ad842b2d2b9` |
| `decision_continuity.py` SHA-256 | `eac56b8444ec840fed24638e501044399c122b55de655bc59f135cee21cbdb6c` |
| `decision_conversation.py` Git blob | `a57a8c4d57c27525466c9f95130723e91835e12c` |
| `decision_conversation.py` SHA-256 | `427986078f048dc1ca8b9d123feed695c27a0188d2ff3067a8e10ab5441da8c6` |
| `models/v15_sequence_zh.json` SHA-256 | `d9be4da83b893b1c6a2006bc6bb769c3549c013e2fe3f65fa0f3cdd657141fd5` |
| 固定评分器加载的 53 个源码摘要，经排序键、紧凑 JSON 编码后取 SHA-256 | `bdfc52a111fc8acb8e190b26a6cbdfe438ac3f18594591fd1ec32c664173063d` |

显式注册固定模型后复跑 32 个情节、64 轮和 167 项标注。语料身份、评分汇总、确认结果和原文锚点与 v0.15 回执一致，53 项源码摘要逐项与检出核对。固定公开集的修订链覆盖仍为 0/10。24 条同句跨分句样例和原有 57 条确认路径复算均与各自运行回执逐字节一致。Web 复用本地依赖完成构建，4 项协议测试通过。 [固定公开评分](v15_fixed_public.json) · [同句回执](CR04_ADJACENT_BUDGET_RUNTIME.md) · [旧值回执](CR04_BUDGET_OLD_VALUE_RUNTIME.md)

干净检出中的完整 Python 开发回归通过 1075 项及 11 个子测试，出现一条既有 Starlette 测试依赖弃用警告。

认证 API 与禁网 CLI 的 9 条预算更正回放结果一致。4 条需搁置的输入保留原预算，匹配更正、撤回、独立说话人和单项上限的对照按预期运行。单项上限从 600 元更正为 450 元后，550 元方案从 `ACCEPT` 变为 `REJECT`。两个入口的模型回读、排程复算和上一冻结的 4 条预算用例也一致。更正回执的 SHA-256 为 `63031a37cc4e05737d35cd6373965ecc0b519d14f7c894269fb41e8a1794095d`，重复回放逐字节相同。 [更正入口脚本](../scripts/verify_cr12_budget_edit_transport.py) · [主机复算脚本](../scripts/verify_v15_runtime.py)

跨句使用“这是小林说的”仍未限制上一句的更正。两个入口均能在选中系统列出的原项后用 450 元替换 600 元。句号隔开的旧值仍需核对。独立竞争评价、Apple 真机验证和正式准入仍待开展。新增费用为零。

更正入口脚本随本报告提交。复算时将脚本复制到检出之外，并从固定检出的 `platform/future_model` 运行。

```bash
cd platform/future_model
export PYTHONPATH=src:scripts
model=models/v15_sequence_zh.json
digest=d9be4da83b893b1c6a2006bc6bb769c3549c013e2fe3f65fa0f3cdd657141fd5
python -m pytest -q --ignore=tests/test_independent_pr56_holdout.py --ignore=tests/test_pr57_independent_holdout.py
python scripts/verify_v13_candidate.py --candidate-model "$model" --candidate-sha256 "$digest" --prefix /api/v9/decisions --label cr12-budget-edit-freeze --summary-only --output /tmp/cr12-edit-public.json
python scripts/verify_v15_runtime.py "$model" "$digest" --output /tmp/cr12-edit-runtime.json
python /tmp/verify_cr12_budget_edit_transport.py "$model" "$digest"
```
