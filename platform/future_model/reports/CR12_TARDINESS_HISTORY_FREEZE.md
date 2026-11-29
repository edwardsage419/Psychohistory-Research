# CR12 · 历史迟到回执冻结

2026-11-29。固定运行候选为 `5a5c89f906c9b4b070c174e949e8a255d3b65fa9`，远端 main 为 `b669944e242bc1aab283058fa94781feb949ac17`，v0.15 参照为 Draft PR #70 的 `cea84bca34ef4c2271a4159b27b8689f678960dc`。从保留完整 Git 历史的干净分离 HEAD 复算，独立留出排除在检出之外。 [运行回执](CR04_TARDINESS_HISTORY.md) · [上一冻结](CR12_VENDOR_QUOTE_FREEZE.md)

| 固定对象 | Git blob | SHA-256 |
| --- | --- | --- |
| `decision_conversation.py` | `76533c73edb30d73e0701e306760f30d46d4ef86` | `5296b5f2579410b41079ca6298b5a8cbb4bd6109c9a6452d51d7cb41f31bee97` |
| `decision_tardiness.py` | `a8eca6f8d9b41ceb9643febe8e66b70c098a0f33` | `2fe6f2cef3ca1d27568c3cba3b6d70797cdb590d47d8f7025ea75448bbc22d40` |
| `models/v15_sequence_zh.json` | `4cabe1ed60832351e8f69ed5972654eaff7fde73` | `d9be4da83b893b1c6a2006bc6bb769c3549c013e2fe3f65fa0f3cdd657141fd5` |

固定评分的 59 项源码摘要均与检出一致。摘要映射按键排序并紧凑编码为 JSON 后的 SHA-256 为 `d7f9a6b8b3c7ec6f1b87a24608a6cc6bb29c8d64aef3e65c751253beb9d85586`。

## 复算结果

- 68 条诊断逐字节复现，14 条成功定位原观察，其余 54 条无误绑。只使用当前显式身份的规则命中 7 条。取相邻最近观察的规则选错 1 条并误绑 35 条。诊断 SHA-256 为 `7a870be08c86cd5cf169ba99aae48721a56afee94627cbb30e8be693db70dee3`。
- 认证 API 和禁网 CLI 各完成 68 条用例及 3 条额外对照。62 条只读更正回执的当前和过期选择均被拒绝。公开 S08 保留 2026-10 的骑车上班三天迟到原文，并把两天回执关联到这一观察。公交的反事实仍未知。确定日期采用各自原文提交时的 UTC 日。双入口回执 SHA-256 为 `3b5b3b56b86ce95ae531804032e13f2f2aa0833ef9b1457cdbd31efc49481c6e`。
- 既有报价、中文小数、跨轮步行、跨句条件、路线、插座及退款回执与上一冻结逐字节一致。固定公开语料、摘要、确认结果、原文锚点及 10 条阶段回执一致。账本候选为 4 条，固定修订链接为 0/10，值与单位为 10/23。 [固定评分参照](v15_fixed_public.json)
- 1340 项 Python 测试和 11 个子测试通过，有一条既有 Starlette 弃用警告。Web 构建与 4 项协议测试通过。独立竞争评价、正式准入与 Apple 真机验证仍待完成。新增费用为零。

## 下一项研究

既有开放属性入口已用明确对象「2026-10骑车上班」及属性「迟到天数」复算 3 天至 2 天的账本更正，原条目标记 `SUPERSEDED`，新条目标记 `USER_CONFIRMED`。CR07 下一步比较直接显式记录与自然叙述回执的确认，核对来源 ID、公历月、交通方式和量度，覆盖过期请求、同数值异范围、撤回及保存回读。 [既有事件更正对照](CR07_EVENT_IDENTITY.md)

## 复算

在冻结检出的 `platform/future_model` 运行。双入口回执写入实际运行的 UTC 日期。

```bash
export PYTHONPATH=src:scripts
model=models/v15_sequence_zh.json
digest=d9be4da83b893b1c6a2006bc6bb769c3549c013e2fe3f65fa0f3cdd657141fd5
python scripts/diagnose_cr04_tardiness_history.py
python scripts/verify_cr12_tardiness_history_transport.py "$model" "$digest"
python scripts/verify_cr12_vendor_quote_transport.py "$model" "$digest"
python scripts/diagnose_cr04_chinese_decimals.py
python scripts/verify_cr12_later_walk_attribution_transport.py "$model" "$digest"
python scripts/verify_cr12_walk_condition_transport.py "$model" "$digest"
python scripts/verify_cr12_route_ambiguity_transport.py "$model" "$digest"
python scripts/verify_cr12_route_scope_transport.py "$model" "$digest" --expect-held
python scripts/verify_cr12_outlet_count_transport.py "$model" "$digest"
python scripts/verify_cr12_explicit_outlet_count.py "$model" "$digest"
python scripts/verify_cr12_refund_transport.py "$model" "$digest"
python scripts/verify_v13_candidate.py --candidate-model "$model" --candidate-sha256 "$digest" --prefix /api/v9/decisions --label cr12-s08-freeze --output /tmp/cr12-s08-public.json
python scripts/diagnose_cr04_revisions.py /tmp/cr12-s08-public.json --confirmed-scope-probe
python -m pytest -q --ignore=tests/test_independent_pr56_holdout.py --ignore=tests/test_pr57_independent_holdout.py
```
