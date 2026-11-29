# CR12 · 持续研发候选冻结与验收交接

冻结检出为专项分支提交 `a95a6ea79ccd43bcef0f7348e8f3216db2a27292`。核对时远端 main 仍为 `b669944e242bc1aab283058fa94781feb949ac17`。原 v0.15 参照为 Draft #70 的 `cea84bca34ef4c2271a4159b27b8689f678960dc`。权重与 Web 源文件对原 v0.15 无差异。以下是相对原 v0.15 的全部运行源码改动。 [固定权重及入口](CR12_FROZEN_CANDIDATES.md)

| 文件 | 冻结 Git blob |
| --- | --- |
| `decision_language.py` | `3212fd0e9d63b46e4aa08b6ef3226433ea1e2030` |
| `decision_cognition.py` | `9c21adc10d3eb51339e665c16a39f45a91104bf2` |
| `decision_conversation_api.py` | `20b3c1202902556c2005b7b2c2559643031a0d57` |
| `decision_candidates.py` | `44f16eff680f535111816d5568bda5422e5c5060` |

从冻结检出的 `platform/future_model` 使用 `PYTHONPATH=src`。固定 v0.15 模型重跑公开评分时，语料身份、全量汇总、确认结果和原文锚点统计均与原回执一致。覆盖 32 个情节、64 轮及 167 项标注，数量和单位 10/23，硬义务 19/27，修订链 0/10，40/64 轮追问。对于描述性条件边、否定预算及预算析取的新增用例，独立验收轨应分别测原文覆盖、资格和误放行。 [公开参照](v15_fixed_public.json) · [析取修复](CR05_BUDGET_ALTERNATIVES.md) · [条件端点](CR02_NESTED_GUARDS.md)

Python 开发回归 958 项及 11 个子测试通过，按文件排除了两份独立保管入口。有一条 Starlette TestClient 的 httpx 弃用提示。认证 API 与禁用 socket 的 CLI 一致，三日排程 15 例回执可逐字节复现。Web 构建及 4 项协议测试通过。 [排程对照](CR08_CALENDAR_REPLAY.md) · [方法登记](CR09_CALENDAR_METHOD.md)

独立评价应固定原版和此提交，以同等原文、数据与交互预算对照。留出保管、真实任务证据及准入结论归独立验收轨。Apple SDK、Mac/iPhone 真机及正式准入仍待验证。现有公开集的修订链缺口、开放事件关联与未实现的后台跨日迁移仍在研发队列。未访问独立留出，新增费用为零。

```bash
export PYTHONPATH=src
model=models/v15_sequence_zh.json
digest=d9be4da83b893b1c6a2006bc6bb769c3549c013e2fe3f65fa0f3cdd657141fd5
python -m pytest -q --ignore=tests/test_independent_pr56_holdout.py --ignore=tests/test_pr57_independent_holdout.py
python scripts/verify_v13_candidate.py --candidate-model "$model" --candidate-sha256 "$digest" --prefix /api/v9/decisions --label v015 --summary-only --output /tmp/continuous-public.json
python scripts/verify_v15_runtime.py "$model" "$digest" --output /tmp/continuous-runtime.json
python scripts/diagnose_cr08_calendar_replay.py | cmp reports/cr08_calendar_replay.json
(cd web && npm run build && node --test tests/*.test.*)
```
