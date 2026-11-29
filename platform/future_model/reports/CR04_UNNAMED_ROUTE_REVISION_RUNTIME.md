# CR04 · 省略目的地的路线只读回执

2026-11-29。以 `4adf609110e000a4470f909b7d22c52ef6cdc973` 的诊断为基线，将 `route_scope_review` 接入 v0.9。同一会话中，省略目的地的上限更正只有在前一条用户发言提供唯一兼容路线时才生成只读回执。候选保留用户原话、数量、比较方向、来源修订、原目的地和原范围。新句缺失的范围继续留空。 [诊断](CR04_UNNAMED_ROUTE_REVISION.md)

认证 API 和禁网 CLI 对 58 条样例逐项一致，17 条定位到预期前态，41 条保持无关联。六条标记义务均可回读。全部 17 条只读候选的专用路线确认请求均被拒绝。含条件、引号、转述、已撤回原路线、同时出现多个适用上限及省略时段的冲突样例均涵盖在回放中。双入口回执 SHA-256 为 `5a4970f8409f60e00e912c42e0d18dbe439746cd7d589adb626ec82d6b0e96b3`，重复回放逐字节一致。 [双入口回放](../scripts/verify_cr12_route_scope_transport.py)

S02 的原路线保留 `车站 / 任何一套都 / ≤15 分钟`。当前只读回执保留 `≤12 分钟`，目的地、时段和方案范围均留空。先明确确认旧路线时，回执仍引用原发言修订。简短回复「对」没有确认或替换路线。具名路线仍支持确认同范围的 `15 → 12`，同一回合的诊所路线保留 20 分钟上限。已建立的通用步行上限仍可按原链路从 20 改为 12 分钟。原路线、独立预算和独立条件均保留其语义。

S02 仍会生成未链接的通用草案。结构化确认该草案会单独记录 12 分钟通用上限，车站 15 分钟上限继续有效；当前回放未发布分析。下一项验证可否在路线范围待核对时暂缓这一草案，同时保留明确建立的通用上限及其现有更正路径。

固定公开语料、汇总、确认结果、原文锚点、冷启动动作代理和 10 条分阶段回执均与上一冻结一致，公开账本修订链接仍为 0/10。完整开发回归通过 1206 项测试和 11 个子测试，有一条既有 Starlette 弃用警告。复放使用固定模型，两份独立留出集保持隔离，新增费用为零。 [固定评分](v15_fixed_public.json)

## 复放

在 `platform/future_model` 执行。

```bash
export PYTHONPATH=src:scripts
model=models/v15_sequence_zh.json
digest=d9be4da83b893b1c6a2006bc6bb769c3549c013e2fe3f65fa0f3cdd657141fd5
python scripts/verify_cr12_route_scope_transport.py "$model" "$digest"
python scripts/verify_v13_candidate.py --candidate-model "$model" --candidate-sha256 "$digest" --prefix /api/v9/decisions --label cr04-route-scope --output /tmp/cr04-route-scope-public.json
python -m pytest -q --ignore=tests/test_independent_pr56_holdout.py --ignore=tests/test_pr57_independent_holdout.py
```
