# CR04 · 多路线歧义与转述的运行暂缓

2026-11-29。基于诊断提交 `db3c3c839e7a59952bf88c46392c583e1cf91b13`，v0.9 对省略目的地的步行上限更正核对原话跨度、来源修订及可能的旧路线。存在多个兼容路线时，暂缓未链接的通用草案，保留原路线的包含或严格比较。至少一个兼容前态须来自上一条用户发言。已建立且能够明确绑定旧证据的通用更正仍按原链路处理。 [诊断](CR04_ROUTE_HOLD_AMBIGUITY.md)

归属核对在绑定旧条件前执行。紧邻的第三方陈述、跨分号或换行的转述提示、仅隔「其他条件保留」的转述，以及等值分钟数的明确归属均可暂缓对应草案。已确认的旧通用上限继续有效。归属问句标为待核对，保留归属原话和新值。明确的自我陈述、不同数值和独立活动的限值继续按原规则处理。 [实现](../src/psychohistory/decision_route_scope.py)

| 双入口复放 | 样例数 |
| --- | ---: |
| 多路线歧义 | 12 |
| 归属明确的转述 | 14 |
| 归属问句 | 1 |
| 原有唯一来源回执 | 2 |
| 应保留的草案 | 16 |
| 原本无草案的对照 | 6 |

认证 API 和禁网 CLI 的 51 条样例及具名、通用两个确认对照逐项一致。29 条被暂缓样例同时检查简短回复、直接选择和旧修订选择。旧版本实际曾发布的通用草案标识在对应转述样例中被拒绝。两条已确认路线并存时，明确车站后可更新车站上限，诊所上限继续有效。四条标记义务均保留。重复复放的 SHA-256 为 `f35f165ad5c53db5c4d627b637456adcacaed67bac9935ad6c6a84391738f118`。 [双入口脚本](../scripts/verify_cr12_route_ambiguity_transport.py)

原 58 条路线回放的来源回执及确认对照一致，九条原先可确认的通用草案被暂缓。固定公开评分和十条分阶段回执与上一冻结一致，账本候选为 4 条、账本修订链接为 0/10。完整开发回归通过 1222 项测试和 11 个子测试，有一条既有 Starlette 弃用警告。两份独立留出集保持隔离。较长的归属链、后续独立用户发言中的归属及多种跨句条件仍待验证。新增费用为零。 [上一冻结](CR12_ROUTE_SCOPE_HOLD_FREEZE.md)

## 复放

在 `platform/future_model` 执行。

```bash
export PYTHONPATH=src:scripts
model=models/v15_sequence_zh.json
digest=d9be4da83b893b1c6a2006bc6bb769c3549c013e2fe3f65fa0f3cdd657141fd5
python scripts/verify_cr12_route_ambiguity_transport.py "$model" "$digest"
python scripts/verify_cr12_route_scope_transport.py "$model" "$digest" --expect-held
python -m pytest -q --ignore=tests/test_independent_pr56_holdout.py --ignore=tests/test_pr57_independent_holdout.py
```
