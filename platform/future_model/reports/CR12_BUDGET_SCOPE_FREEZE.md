# CR12 · 预算析取与前序义务候选冻结

候选固定为 `37a425e6a27d8ce33e675c9e15cab6152af1504e`。远端 main 核对为 `b669944e242bc1aab283058fa94781feb949ac17`，v0.15 发版参照为 Draft #70 的 `cea84bca34ef4c2271a4159b27b8689f678960dc`。在独立的干净本地检出中执行复算，两份独立留出入口从检出中排除。相对上一冻结，运行改动集中在语言宿主，模型、Web 源码和 Apple 资源一致。 [上一冻结](CR12_DURABLE_READBACK_FREEZE.md) · [CR05 接入回执](CR05_BUDGET_LEADING_RUNTIME.md)

| 固定对象 | 摘要 |
| --- | --- |
| `src/psychohistory/decision_language.py` Git blob | `95d0747d9a44c30765b2505fcd19b5cd56aa6065` |
| `src/psychohistory/decision_language.py` SHA-256 | `be30a5e1e2caefeaddaaa17a5d390faf43a29cd1719163955ebf15719b77ae0b` |
| `models/v15_sequence_zh.json` SHA-256 | `d9be4da83b893b1c6a2006bc6bb769c3549c013e2fe3f65fa0f3cdd657141fd5` |
| 固定评分器加载的 53 个源码摘要，经排序键、紧凑 JSON 编码后取 SHA-256 | `a5fe2d08ca6fd54928bd881d0e9612d4096144382bd1e99c5f3ca5210b726c3d` |
| 语言证据语料 Git blob | `be1cddcc80e78e3df9a35775279c4b4f7f3ae1bb` |
| 语义提议语料 Git blob | `05c239f3f3b1f46235fa2464d2945c21c6c08132` |

固定模型显式注册后复跑 32 个情节、64 轮和 167 项标注。语料身份、评分汇总、确认结果和原文锚点与 v0.15 回执一致。53 项源码摘要逐项与干净检出核对一致。 [固定公开评分](v15_fixed_public.json)

Python 开发回归通过 1052 项和 11 个子测试，出现一条既有 Starlette 测试依赖弃用警告。Web 复用现有本地依赖完成构建，4 项协议测试通过。90 条前序预算用例的复算与接入回执逐字节一致。认证 API 和禁网 CLI 在四条预算用例中结果一致，回执 SHA-256 为 `eb9a89f75caea65cfc7e6306fbafce6d0ea537ad786057d610a7a5eca59ddce5`，重复回放逐字节相同。模型回读和排程复算也在两个入口一致。 [预算入口复算脚本](../scripts/verify_cr12_budget_transport.py) · [主机复算脚本](../scripts/verify_v15_runtime.py)

固定公开集的修订链覆盖仍为 0/10，硬义务覆盖为 19/27。预算作用域结论以作者对照中的表达为限。独立竞争评价、Apple 真机验证和正式准入仍待开展。新增费用为零。

预算入口脚本随本报告提供。复算时将脚本复制到检出目录外，并从固定检出的 `platform/future_model` 运行。

```bash
cd platform/future_model
export PYTHONPATH=src:scripts
model=models/v15_sequence_zh.json
digest=d9be4da83b893b1c6a2006bc6bb769c3549c013e2fe3f65fa0f3cdd657141fd5
python -m pytest -q --ignore=tests/test_independent_pr56_holdout.py --ignore=tests/test_pr57_independent_holdout.py
python scripts/verify_v13_candidate.py --candidate-model "$model" --candidate-sha256 "$digest" --prefix /api/v9/decisions --label cr12-budget-scope-freeze --summary-only --output /tmp/cr12-budget-public.json
python scripts/verify_v15_runtime.py "$model" "$digest" --output /tmp/cr12-budget-runtime.json
python scripts/diagnose_cr05_budget_leading_scope.py --release
python /tmp/verify_cr12_budget_transport.py "$model" "$digest"
```
