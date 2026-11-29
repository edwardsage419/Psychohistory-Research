# CR04 · 路线范围待核对时暂缓通用上限

2026-11-29。检查点 `718d975b50e71409b5e6b7b9f63085b44dd48424` 的 S02 可用结构化确认把 12 分钟记为独立通用上限，同时保留车站原有的 15 分钟上限。候选改为在有来源核对回执时，仅暂缓与更正原文、数值和单位一致且尚未关联旧证据的通用上限草案。回执记录 `generic_draft_withheld` 并提示核对原条件。目的地、时段和方案范围按用户原话保留。 [基线回执](CR04_UNNAMED_ROUTE_REVISION_RUNTIME.md)

认证 API 和禁网 CLI 对 58 条样例及四个确认对照的结果一致。17 条来源回执和 41 条无关联对照均复现，其中 13 条暂缓一项通用草案。其余样例的账本结果与改动前一致。六条标记义务均保留。同轮独立的 400 元预算仍可用自己的标识确认。 [双入口复放](../scripts/verify_cr12_route_scope_transport.py)

- S02 的「对」、之前版本的通用草案标识及过期修订均无法提交 12 分钟通用上限。后续明确「车站的步行上限改为十二分钟」并选择旧路线后，原值 15 被替代，新值 12 成为已确认路线证据。
- 已确认的通用 20 分钟上限仍可更正为 12 分钟。通用上限与车站 15 分钟上限同时存在时，明确配对的通用更正只替换 20 分钟记录。单独输入「步行最多十二分钟」仍能建立可确认的通用草案。
- 多条候选路线、撤回前态或后置转述可能使只读来源回执无法建立。在这些样例中仍可能生成未链接的通用草案。下一项需要比较更广的暂停条件，并避免吞掉已建立的通用条件。

固定评分器沿用原口径。10 条分阶段回执中，只有 S02.2 暂缓了无前值链接的通用候选。全样本账本候选、产生候选的轮次和标注账本锚点覆盖各由 5 降为 4，出现一个问号的轮次由 40 增至 41。编辑、公开账本修订链接 0/10、硬义务锚点 19/27、值与单位 10/23 和确认结果保持原值。 [固定评分参照](v15_fixed_public.json)

195 项定向测试通过。认证 API 与禁网 CLI 回放 SHA-256 为 `c76abc3203806b37081cd3816b2e3726b55facdc9cb3b7470b22f8da56cbef48`。新增费用为零。

## 复放

在 `platform/future_model` 执行。

```bash
export PYTHONPATH=src:scripts
model=models/v15_sequence_zh.json
digest=d9be4da83b893b1c6a2006bc6bb769c3549c013e2fe3f65fa0f3cdd657141fd5
python scripts/verify_cr12_route_scope_transport.py "$model" "$digest" --expect-held
python scripts/verify_v13_candidate.py --candidate-model "$model" --candidate-sha256 "$digest" --prefix /api/v9/decisions --label cr04-route-scope-held --output /tmp/cr04-route-scope-held-public.json
python scripts/diagnose_cr04_revisions.py /tmp/cr04-route-scope-held-public.json --confirmed-scope-probe
```
