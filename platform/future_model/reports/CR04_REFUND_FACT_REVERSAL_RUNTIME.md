# CR04 · 只读退款回执接入

2026-11-29。依据 `5fdf130335be1681821410aa8d541289fbd4784f` 的诊断，将退款候选和来源关联接入 v0.9 会话语义回执。固定 v0.15 模型 SHA-256 为 `d9be4da83b893b1c6a2006bc6bb769c3549c013e2fe3f65fa0f3cdd657141fd5`。 [退款反转诊断](CR04_REFUND_FACT_REVERSAL.md) · [上一冻结](CR12_MIXED_BUDGET_ATTRIBUTION_FREEZE.md)

## 回执行为

- `refund_candidates` 区分可退款状态和到账表述，保留主体、适用动作、肯定或否定、金额、币种、条件和来源跨度。转述、疑问和未核对表述保持其原语气。换行延续的条件、后置条件及引号示例都有回归对照。
- `refund_revision` 只引用同一会话中相邻的用户原文轮次。独立的结构化核对操作可以增加会话修订，回执仍引用对应原文版本。L03 返回 `PRIOR_SCOPE_REVIEW`，新句保留「停课」「可退」「500」及未明示的币种，旧句保留未知适用动作，并指向第一轮的「这课」。
- 主体、动作和明确更正提示共同限制关联。两个独立旧来源、矛盾前态、错主体和动作不一致均弃权。提示明确但旧主体或动作仍需核对时，回执只保留范围待核对。所有这些回执的权限为 `NONE`。

## 复算

- 认证 API 与禁网 CLI 各复放 45 条语义用例及一个现金对照。9 条范围明确，4 条范围待核对，32 条对照无误关联。13 条描述性标识均被确认入口拒绝。输出两次逐字节一致，SHA-256 为 `a572e1c5ca377a344679fcd3de973ee1257829ed88164a74673f2858359c1183`。 [入口回放](../scripts/verify_cr12_refund_transport.py)
- 合成账本的初始可用余额为 1000 元。自然语言「可退」或「已到账」均保留该余额。缺少授权及原付款标识错误的请求被拒绝；结构化实际退款 500 元经确认并关联原付款后，余额变为 1500 元。
- 旧退款诊断、同轮预算诊断及固定模型回读、排程和预算范围回执逐字节一致。固定公开评分的语料、汇总、确认结果与来源锚点相同，公开修订账本链接仍为 0/10。Web 构建和 4 项协议测试通过。Python 开发回归通过 1155 项和 11 个子测试，有一条既有 Starlette 弃用警告。 [固定评分](v15_fixed_public.json)

当前覆盖受限的中文主体、动作和标量金额表达。隔轮回指、开放主体和退款事实的正式账本确认仍待验证。本轮未接触独立留出集，新增费用为零。

在 `platform/future_model` 执行：

```bash
export PYTHONPATH=src:scripts
model=models/v15_sequence_zh.json
digest=d9be4da83b893b1c6a2006bc6bb769c3549c013e2fe3f65fa0f3cdd657141fd5
python scripts/verify_cr12_refund_transport.py "$model" "$digest"
python scripts/verify_v13_candidate.py --candidate-model "$model" --candidate-sha256 "$digest" --prefix /api/v9/decisions --label cr04-refund-runtime --summary-only --output /tmp/cr04-refund-runtime-public.json
python -m pytest -q --ignore=tests/test_independent_pr56_holdout.py --ignore=tests/test_pr57_independent_holdout.py
```
