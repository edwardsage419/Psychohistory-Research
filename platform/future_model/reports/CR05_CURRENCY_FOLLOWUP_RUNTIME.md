# CR05 · 合租上限的币种来源回执

2026-11-30 UTC。基线 `d9a1187d5858f54a18b385477af71e7c63e2b5ed`。认证 API、离线 CLI 和本地网页识别独立回复“房租加停车合计上限的币种是人民币”，将“人民币”连回“房租加停车每月最多四千”。回执分别保留原金额、周期、原文、币种和两次修订，权限为 `NONE`。原上限继续等待核对。 [公开 L01 原文对照](CR05_CURRENCY_FOLLOWUP_PROBE.md)

| 对照 | 实测结果 |
| --- | --- |
| 指明合计上限的币种 | 保留第一轮已给出的 `<=`、4000 和每月范围。没有产生可确认账本草案，短回复“对”无计算效果 |
| 单项房租、独立停车及另有预算 | 继续使用各自的原始依据，不继承本次币种补充 |
| 原文疑问、转述、假设、两个同时有效的上限或后来更新 | 暂停来源关联，包括金额改为 5000 或使用“租金加车位费”重新核对后的情形 |
| 明确复述原上限和币种 | 原有确认路径仍可核实每月 4000 元的合计上限，新的来源回执没有增加一条额外硬义务 |

真实 Chromium 回放发现，旧摘要把原始修复元数据显示为 React 文本，导致 L01 在首轮无法继续。更新后摘要只读回相关原文，完整结构化修复依据保留在语义回执。26 个来源对照包括 2 个匹配及 24 个其余用例。145 项定向 Python 回归及 5 项 Web 协议检查通过。 [定向回归](../tests/test_decision_currency_clarification.py)

作者来源回执 SHA-256 为 `3f7ebceb19744e34f813de2a2c6dee462022f649b319c3cf1b7b693fa8e87f86`。认证 API 和离线 CLI 的回执为 `200887a146a5d90d978e1202ab1a798ac9ca7651beaa0f322f44a06a275ac50f`。Chromium 回执为 `cca304143f7488a42ef5f1299e1f0f4b65ed94e0d1b48a6f5f0a19665fc70080`。固定公开评分及阶段诊断复现。新增费用为零。独立评价及 Apple 真机验证待完成。 [双入口](../scripts/verify_cr05_currency_followup.py) [浏览器](../scripts/browser_cr05_currency_followup.py)

```bash
cd platform/future_model
npm --prefix web run build
export PYTHONPATH=src:scripts
model=models/v15_sequence_zh.json
digest=d9be4da83b893b1c6a2006bc6bb769c3549c013e2fe3f65fa0f3cdd657141fd5
python scripts/verify_cr05_currency_followup.py "$model" "$digest"
python scripts/browser_cr05_currency_followup.py "$model" "$digest"
```
