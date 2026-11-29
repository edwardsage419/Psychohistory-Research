# CR12 · 迟到天数确认冻结

2026-11-29。运行候选 `9246624631044ca8d989630585d291a483e2dfc3` 已推送至 `codex/continuous-research`。远端 main 为 `b669944e242bc1aab283058fa94781feb949ac17`。复算从带完整历史的干净分离检出运行，独立留出排除在检出之外。 [CR07 实验](CR07_TARDINESS_CONFIRMATION.md) · [前一冻结](CR12_TARDINESS_HISTORY_FREEZE.md)

| 固定对象 | Git blob | SHA-256 |
| --- | --- | --- |
| `decision_conversation.py` | `2d5ed5f48836ec9319afbc678311ec9f9cb4f46e` | `2d890163f00d34b3194e83760bcbbbd22c58408cdeabdee5bd9e0362062cf32b` |
| `decision_conversation_api.py` | `ec6ed268a2a1d206aabde8c028446ade74f68c53` | `16621a9c45b66c651f88f1a5d350ef6cae85c068888818fa3f137e4dc388ea68` |
| `decision_evidence.py` | `73318b6b8434e945f4f16656225ddbbe10e63b1b` | `6ab047405695f9d8dc8463af9e6fed32473e4dd749c251d1d0f0c426f435e263` |
| `decision_open_quantity.py` | `7921722cd306dc0c15d7cf89a3afec4713f942f5` | `020ec528a9b4808be3dc872873b47b7760fdf9cffabafbc1e23bac2f4bc27785` |
| `decision_tardiness.py` | `1cd7542fb78282b508f4a89f8e4aa3b892d2eb5d` | `3dd34f9dec86589188e83a6d25b170e68edeeedc7202612e0f627b71d9200a96` |
| `models/v15_sequence_zh.json` | `4cabe1ed60832351e8f69ed5972654eaff7fde73` | `d9be4da83b893b1c6a2006bc6bb769c3549c013e2fe3f65fa0f3cdd657141fd5` |

59 项运行源码摘要均与检出一致。摘要映射按键排序并紧凑编码为 JSON 后的 SHA-256 为 `5e0360f423a4df30481eeea517de7e5579868390eefe2c613e362147d4d2c2dc`。

## 复算结果

- 两个入口重新生成相同的明确确认、连续更正和撤回回执，结果与工作检出逐字节一致。SHA-256 为 `12bfa91eec8bd6942367f4431c3ecbdbe986b9626352f219faf813feb92a6e32`。
- 68 条只读诊断和两个入口各 71 条只读回执与上一冻结逐字节一致，SHA-256 分别为 `7a870be08c86cd5cf169ba99aae48721a56afee94627cbb30e8be693db70dee3` 和 `3b5b3b56b86ce95ae531804032e13f2f2aa0833ef9b1457cdbd31efc49481c6e`。固定公开语料、摘要、确认结果、原文锚点、版本对照与 10 条修订诊断一致。
- 1359 项 Python 测试、11 个子测试与 4 项 Web 协议测试通过，Web 构建成功。Python 有一条既有 Starlette 弃用警告。正式独立竞争评价、准入和 Apple 真机验证待完成，新增费用为零。

## 冷恢复基线

使用本地记录授权分别回放有效的两天及明确撤回后的数据。首次签名导出保留计算快照中的完整来源，但冷恢复按现有规则把分析置为 `RECOMPUTE_REQUIRED`。活跃记录的只读回执保留两天、整月对象名、原句及提交修订，撤回后的只读回执为 `NO_CONFIRMED_MATCH`，旧备份预检拒绝回滚。两组数据再次导出时都缺少候选、原文摘要和最初来源链。下一轮在签名审计字段保留这条链，回归旧备份、重复恢复和撤回边界。

## 复算

使用上方运行候选的 `platform/future_model` 目录。

```bash
export PYTHONPATH=src:scripts
model=models/v15_sequence_zh.json
digest=d9be4da83b893b1c6a2006bc6bb769c3549c013e2fe3f65fa0f3cdd657141fd5
python scripts/verify_cr07_tardiness_confirmation.py "$model" "$digest"
python scripts/diagnose_cr04_tardiness_history.py
python scripts/verify_cr12_tardiness_history_transport.py "$model" "$digest"
python scripts/verify_v13_candidate.py --candidate-model "$model" --candidate-sha256 "$digest" --prefix /api/v9/decisions --label cr12-tardiness-confirmation --output /tmp/cr12-tardiness-public.json
python scripts/diagnose_cr04_revisions.py /tmp/cr12-tardiness-public.json --confirmed-scope-probe
python -m pytest -q --ignore=tests/test_independent_pr56_holdout.py --ignore=tests/test_pr57_independent_holdout.py
```
