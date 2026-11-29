# CR01 · 跨轮指代与决策义务监督审计

基于 `82be27e6e8437350d52916978be0ac61145c1cfd`，复用公开开发评分器的 Git blob 校验和原创 TSV 解析器，直接统计标注。链接目标限定于同一情节的较早轮次。语言证据集按情节、零起始轮次和字段定位，提案契约集按情节、一起始轮次和声明序号定位。 [审计脚本](../scripts/audit_cr01_reference_supervision.py)

| 固定公开开发来源 | 情节 / 轮次 / 标注 | 硬义务标签 | 显式链接 / 唯一前文目标 | 链接操作 |
| --- | ---: | ---: | ---: | --- |
| 语言证据 | 18 / 36 / 98 | 17 | 3 / 3 | 更换、排除、提升为硬条件各 1 |
| 提案契约 | 14 / 28 / 69 | 10 | 9 / 9 | 更换 5，撤回 4 |

硬义务按现行公共评分器的标签集合计数。语言证据集包含 13 个 HARD、2 个 CONDITIONAL_HARD 和 2 个 HARD_CONSEQUENCE。提案契约集的 10 个 constraint 包含两条带链接的修订和一条带链接的撤回。9 条契约链接均保持同角色、同主体，2 条带条件。契约中的确认由宿主产生，条件修订保留旧记录的有效状态，权限意图经过独立的权限流程。 [语言证据](../../../research/decision_hub/2026-11-24-language-evidence-corpus/language_corpus.json) · [提案契约](../../../research/decision_hub/2026-11-24-semantic-proposal-contract/README.md)

上述 12 条链接来自源标注。既有评分器的 10 条修订分母仅覆盖更换和撤回。该分母之外还有排除和提升为硬条件各 1 条。此前 0/10 是运行时输出的链接命中数。 [公共评分器](../scripts/evaluate_v07_public.py) · [运行时诊断](CR04_FUSION_CHECKPOINT.md)

原创训练 16 轮、4 族，原创开发 10 轮、3 族，族名交集为空。两份 TSV 各有 2 个指代跨度和 1 个修订关系，跨轮目标列均为 0。可增加同时包含同字段多主体、唯一可解、指代歧义、转述及条件修订的开发对照，分别标注目标跨度、身份绑定、当前断言资格和允许发生的状态变化。 [原创监督](CR01_SUPERVISION_CHECKPOINT.md)

仅使用当前开发环境的公开项目样例和原创虚构数据。本轮未训练，未增加费用，未访问私人记录或独立留出。

```bash
cd platform/future_model
PYTHONPATH=src python scripts/audit_cr01_reference_supervision.py
```
