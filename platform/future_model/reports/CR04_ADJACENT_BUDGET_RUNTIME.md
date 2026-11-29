# CR04 · 同句跨分句预算更正接入候选运行

发布态宿主使用原文分句和已有的语义限定语核对相邻旧值。只有明确相邻、币种匹配、原文时态和主体相符且没有冲突旧值时，更正才能绑定到一条仍有效的已确认上限。无效目标保留待核对，并阻止通用提议提供可替换对象。后置的“这是小林说的”和“这只是小林的建议”保留说话人及其原文位置。不同句中的独立陈述继续单独处理。 [对照实验](CR04_ADJACENT_BUDGET_EDITS.md) · [旧值接入基准](CR04_BUDGET_OLD_VALUE_RUNTIME.md)

24 条开发样例在候选运行中按预期绑定或弃权，原宿主的 9 条错配均未再替换有效预算。4 条有明确旧值的正对照获得了专用账本绑定。真正独立的试算、相邻陈述和分句后条件继续保留，原有 57 次确认回放逐字节一致。新回放两次一致，SHA-256 为 `bf6250ee1012af94c15a4df6afb402764995d1c288c57f62db390d89af51c392`。 [跨分句回放脚本](../scripts/diagnose_cr04_adjacent_budget_edits.py) · [原确认回放](../scripts/diagnose_cr04_alternative_budget_edits.py)

9 项新增回归从失败转为通过。完整 Python 开发回归通过 1075 项及 11 个子测试，有一条既有 Starlette 测试依赖弃用警告。固定公开评分的语料身份、汇总、确认结果和原文锚点与 v0.15 一致。两份独立留出入口继续隔离，新增费用为零。 [固定公开评分](v15_fixed_public.json)

接入范围限于同一句的相邻分句。额外探针“预算上限改为 450 元。这是小林说的”仍可在显式选择后替换 600 元原项。句号隔开的旧值也仍待核对。下一次冻结将记录该边界，后续跨句回指需要区分指向上一句的归属和真实独立陈述。

```bash
cd platform/future_model
PYTHONPATH=src:scripts python scripts/diagnose_cr04_adjacent_budget_edits.py
```
