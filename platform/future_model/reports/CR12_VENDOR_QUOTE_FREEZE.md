# CR12 · 维修报价来源冻结

2026-11-29。固定运行候选为 `b7bbd0c1a1f2e78da2ea756bb7a256c27cbaad50`，远端 main 为 `b669944e242bc1aab283058fa94781feb949ac17`，v0.15 参照为 Draft PR #70 的 `cea84bca34ef4c2271a4159b27b8689f678960dc`。从保留完整 Git 历史的干净分离 HEAD 复算，独立留出排除在检出之外。 [运行回执](CR04_VENDOR_QUOTE_PROVENANCE.md) · [上一冻结](CR12_CHINESE_DECIMAL_FREEZE.md)

| 固定对象 | Git blob | SHA-256 |
| --- | --- | --- |
| `decision_conversation.py` | `b6e15015183f7c86578b025499e189019ceaee4d` | `36c9ed315627fae1f4c9a6f1b897c3605ee35590bf12f2a5721b74b80261807a` |
| `decision_vendor_quotes.py` | `969a5b468aa70962d247fc687c1df08cd4f71da2` | `d25b02ca75ed8704090a121f20f9c0a0297f5c9a80b30a453028b6aca3d8c0b8` |
| `models/v15_sequence_zh.json` | `4cabe1ed60832351e8f69ed5972654eaff7fde73` | `d9be4da83b893b1c6a2006bc6bb769c3549c013e2fe3f65fa0f3cdd657141fd5` |

固定评分的 58 项源码摘要均与检出一致。摘要映射按键排序并紧凑编码为 JSON 后的 SHA-256 为 `0d2890ee3df9fb109aa85ad536ea1709c51689021dabb1618e48735030978d34`。

## 复算结果

- 50 条诊断逐字节复现。按相邻原文及精确身份核对的规则命中 20 条，另外 30 条用例无误绑。仅采用现句显式方案命中 4 条，采用最近维修提及会误绑 19 条。诊断 SHA-256 为 `00599752f127f156f1427c83ac68d8e374234aeec2ddc5ab4aae567f2b335bb2`。
- 认证 API 和禁网 CLI 分别完成 50 条用例及 4 条对照。41 条只读报价的当前和过期选择均被拒绝。公开 S12 保留 700、维修店及原维修方案，币种待核对。独立预算继续通过明确选择确认，单独报出并确认新的甲方案费用时出现同方案的两项冲突证据，乙方案费用保持已确认。双入口回执 SHA-256 为 `84d2925d706c298fbbd62bc1cbb1b902ad20de5e30682299ec8635b4d2d430d2`。
- 中文小数、跨轮步行、跨句条件、路线、插座和退款回执与上一冻结逐字节一致。固定公开语料、评分摘要、确认结果、来源锚点和 10 条阶段回执一致。账本候选为 4 条，固定修订链接为 0/10，值与单位为 10/23。 [固定评分参照](v15_fixed_public.json)
- 1310 项 Python 测试和 11 个子测试通过，有一条既有 Starlette 弃用警告。Web 构建与 4 项协议测试通过。独立竞争评价、正式准入及 Apple 真机验证仍待完成。新增费用为零。

## 下一项研究

公开修订 S08 的前态保留「上个月选择了骑车上班」和「实际有三天迟到」。后续「记录更正一下，实际是两天迟到」具备 `day` 数量锚点和文本目标提议，会话账本仍无可核对的历史条目。对照「实际是迟到两天」也产生 `day=2`，需要区分有迟到的天数与单次延迟时长。下一轮比较日历期、已选交通方式、此前已观察次数和公交的未知反事实，检查条件与转述的影响。 [公开修订回放](CR04_FIXED_REVISIONS_REPLAY.md)

## 复算

在冻结检出的 `platform/future_model` 运行。

```bash
export PYTHONPATH=src:scripts
model=models/v15_sequence_zh.json
digest=d9be4da83b893b1c6a2006bc6bb769c3549c013e2fe3f65fa0f3cdd657141fd5
python scripts/diagnose_cr04_vendor_quotes.py
python scripts/verify_cr12_vendor_quote_transport.py "$model" "$digest"
python scripts/diagnose_cr04_chinese_decimals.py
python scripts/verify_cr12_later_walk_attribution_transport.py "$model" "$digest"
python scripts/verify_cr12_walk_condition_transport.py "$model" "$digest"
python scripts/verify_cr12_route_ambiguity_transport.py "$model" "$digest"
python scripts/verify_cr12_route_scope_transport.py "$model" "$digest" --expect-held
python scripts/verify_cr12_outlet_count_transport.py "$model" "$digest"
python scripts/verify_cr12_explicit_outlet_count.py "$model" "$digest"
python scripts/verify_cr12_refund_transport.py "$model" "$digest"
python scripts/verify_v13_candidate.py --candidate-model "$model" --candidate-sha256 "$digest" --prefix /api/v9/decisions --label cr12-s12-freeze --output /tmp/cr12-s12-public.json
python scripts/diagnose_cr04_revisions.py /tmp/cr12-s12-public.json --confirmed-scope-probe
python -m pytest -q --ignore=tests/test_independent_pr56_holdout.py --ignore=tests/test_pr57_independent_holdout.py
```
