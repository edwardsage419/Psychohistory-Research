# CR04 · S10 半天硬条件转为目标

2026-11-30 UTC。作者对照固定 S10 原文。在首轮，“每周至少保留半天”是无可用数值口径的硬义务，原文跨度为 `[12, 20)`。后续“半天这项只是我希望做到的目标”在当前宿主成为待核对目标，原义务继续要求核对。 [十条当前回放](CR04_CURRENT_REVISION_PATHS.md)

只读对照用“半天”的精确新跨度 `[0, 2)` 绑定唯一仍活动的旧原文及来源修订。出具的目标是定性目标，`authority` 为 `NONE`。作者对照中的独立 500 元预算仍保留自己的原文和待确认状态。同一时间范围出现多个符合原文、原项缺失、问句、转述、引用、条件和示例共 10 条均不给出提议。

后续的明确确认应只影响指定的旧义务，保留之后重新陈述的要求及其它约束。定性时间目标保留“半天”的原文，沿用当前的数值核对方式处理需要数值的任务。

两次 JSON 逐字节一致，SHA-256 为 `535224c63ce75e0c3a649979e297029f3cccb5fefb976a274fb3a3abc6d9681a`。此次为公开作者诊断，新增费用为零。 [复算脚本](../scripts/diagnose_cr04_softened_obligation.py)

复算本页历史回执使用 `70047723be5909107c4ce3d2ba719d2710f6c94c`。 [后续接入](CR04_SOFTENED_OBLIGATION_RUNTIME.md)

```bash
cd platform/future_model
PYTHONPATH=src:scripts python scripts/diagnose_cr04_softened_obligation.py
```
