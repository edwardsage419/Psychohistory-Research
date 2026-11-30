# CR05 · 合租上限币种补充的原文对照

2026-11-30 UTC。基线 `a6d38722a6905fa641837f8ea4de9a5ee8ec6ab1`，固定 v0.15 模型。公开 L01 的“房租加停车每月最多四千”已有月度、数值和比较词，原生要求核对币种。同一情节里还有未核对的单项房租和停车费用。 [固定公开缺口](CR04_PUBLIC_QUANTITY_GAPS.md)

完整复述“房租加停车每月最多四千元”并明确确认后，原生形成 4000 元每月的合计上限，旧币种疑问解除。单发“房租加停车合计上限的币种是人民币”时，现有引擎没有账本草案，旧 `VERIFY_CURRENCY` 保留，另出现 `VERIFY_JOINT`。 [复算脚本](../scripts/diagnose_cr05_currency_followup.py)

只读候选用后一轮“人民币”的 `[13, 16)` 绑定第一轮合计上限 `[7, 18)`，保留 `<=`、4000 与明确的每月范围。公开回放和两个含独立停车信息或另有预算的对照有唯一来源。16 个其余对照均不绑定，覆盖无名币种、只说单项房租、外币、无明确月份、多上限、转述、条件、例示及临时期限。候选的权限为 `NONE`，所有回放均无分析发布。

两次复算逐字节一致，SHA-256 为 `4f0029f0cc26f3d4e30f6fd3210767b5e9ff045d2f74e502e1221e945a813c8c`。下一步接入精确来源回执，明确确认前保留当前真值未知。新增费用为零。

历史对照在 `d9a1187d5858f54a18b385477af71e7c63e2b5ed` 复算。 [后续只读接入](CR05_CURRENCY_FOLLOWUP_RUNTIME.md)

```bash
cd platform/future_model
PYTHONPATH=src:scripts python scripts/diagnose_cr05_currency_followup.py
```
