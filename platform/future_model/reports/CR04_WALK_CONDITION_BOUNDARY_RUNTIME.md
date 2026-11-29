# CR04 · 跨句条件下的步行更正暂缓

2026-11-29。以诊断提交 `c2c326fabf9fa83c9c7a137fe8bd1e53095f3120` 为基线，v0.9 在链接和确认通用、具名步行更正之前核验条件来源。回执 `walk_revision_conditions` 记录原话、分支方向、分钟数和来源修订，依赖条件的更正继续作为待核对义务。已确认的原上限保持有效。 [诊断](CR04_WALK_CONDITION_BOUNDARY.md) · [实现](../src/psychohistory/decision_walk_conditions.py)

| 双入口结果 | 样例数 |
| --- | ---: |
| 暂缓有条件更正 | 27 |
| 完成独立更正 | 15 |

认证 API 和禁网 CLI 各复放 42 条样例及具名、通用两个确认对照。27 条条件回执均保留原文跨度，旧版本有效的具名候选标识、旧通用草案和过期修订均无法完成确认。简短的「对」不会更新暂缓的步行上限。`除非`、`否则`和`除非……才`的分支方向随回执保留。两次回放逐字节一致，SHA-256 为 `0e78cce469be433d075ed276dff883ea0d52ac2270c9b41bf4158f0267aa3ffd`。 [双入口脚本](../scripts/verify_cr12_walk_condition_transport.py)

两条独立预算仍可确认。通用案例的「对」核对了当时正在询问的 400 元预算，具名案例可用预算自己的标识确认。独立等待义务继续可回读。同一句更正在条件内外各出现一次时，只暂缓有条件的跨度，另外那次可确认，条件义务继续待核对。已有条件结果、明确重启、引号和普通数量观察后的独立更正沿用原流程。

此前 51 条多路线与归属回放及插座、退款回放逐字节一致。此前 58 条路线回放只改变一条换行条件，原来可确认的通用草案现在暂缓。固定公开评分和十条分阶段回执保持一致，账本候选为 4 条，修订链接为 0/10。开发回归通过 1229 项测试和 11 个子测试，有一条既有 Starlette 弃用警告。两份独立留出集保持隔离。后续独立用户发言中的归属与较长条件链仍待验证。新增费用为零。 [上一冻结](CR12_ROUTE_AMBIGUITY_FREEZE.md)

## 复放

在 `platform/future_model` 执行。

```bash
export PYTHONPATH=src:scripts
model=models/v15_sequence_zh.json
digest=d9be4da83b893b1c6a2006bc6bb769c3549c013e2fe3f65fa0f3cdd657141fd5
python scripts/verify_cr12_walk_condition_transport.py "$model" "$digest"
python scripts/verify_cr12_route_scope_transport.py "$model" "$digest" --expect-held
python scripts/verify_cr12_route_ambiguity_transport.py "$model" "$digest"
python -m pytest -q --ignore=tests/test_independent_pr56_holdout.py --ignore=tests/test_pr57_independent_holdout.py
```
