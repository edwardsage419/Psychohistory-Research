# CR12 · 中文小数候选冻结

2026-11-29。固定运行候选为 `4c85da6dd149c02052973a7bd0163808551ab259`，远端 main 为 `b669944e242bc1aab283058fa94781feb949ac17`，v0.15 参照为 Draft PR #70 的 `cea84bca34ef4c2271a4159b27b8689f678960dc`。用保留完整 Git 历史的分离 HEAD 复算。独立留出文件排除在检出之外。 [运行回执](CR04_CHINESE_DECIMAL_NORMALIZATION.md) · [上一冻结](CR12_LATER_WALK_ATTRIBUTION_FREEZE.md)

| 固定对象 | Git blob | SHA-256 |
| --- | --- | --- |
| `decision_language.py` | `dc0eaf1b4bb67a51ccd59e26db62805d342b5ff8` | `4a190222d0949fe0c6d5ce404e1c8d29386eea4ee18668dc101e6607b351c428` |
| `decision_state.py` | `a549d0453f6de429a5555e5c5e8b59f5f75762c4` | `619971cea147e04675f7dd003b892f76b769c0c0ca5c5fde491f092afe96012b` |
| `models/v15_sequence_zh.json` | `4cabe1ed60832351e8f69ed5972654eaff7fde73` | `d9be4da83b893b1c6a2006bc6bb769c3549c013e2fe3f65fa0f3cdd657141fd5` |

固定评分记录中的 57 项源码摘要均与检出一致。摘要映射按键排序并紧凑编码为 JSON 后的 SHA-256 为 `a82673822fc68ae5f00d06ea554a826f9b657bec6a60a4aa26fa8525fdcac745`。

## 复算结果

- 43 个数量词和 20 条语境的诊断逐字节复现。确定读法匹配 16/16，27 项歧义或格式对照均保持待核对。诊断 SHA-256 为 `994fc5c1e534ee20793e42634e332f681b99b538c28a944d054b04ad9208b7e0`。
- 认证 API 和禁网 CLI 各完成 62 条跨轮用例及 6 条额外对照。两个中文小数漏绑已修复，26 条草案退出确认，2 条待核对，34 条未绑定。两种写法的 `1025000` 元预算经明确确认进入约束。回执逐字节复现，SHA-256 为 `38c76aee19a374f1749f6dedfe039d59372433e87f69c2255145b9a8baacf4be`。
- 42 条跨句条件、51 条路线歧义、58 条路线范围、54 条只读插座、13 条显式插座和 45 条退款回执与上一冻结逐字节一致。固定公开语料的汇总、确认结果、来源锚点、冷启动动作代理和 10 条分阶段修订回执与上一冻结一致。账本候选为 4 条，修订链接仍为 0/10，值与单位为 10/23。 [固定评分参照](v15_fixed_public.json)
- 1288 项 Python 测试和 11 个子测试通过，有一条既有 Starlette 弃用警告。Web 构建与 4 项协议测试通过。独立竞争评价、正式准入与 Apple 真机验证仍待完成。新增费用为零。

## 下一项研究

公开修订 S12 的前态含旧相机维修的「大约五百」估计和二手相机的未知费用。「维修店说要七百，但还没有书面报价」复放中保留维修店归属和缺少书面报价，金额缺少单位时仍未绑定。加上「元」会产生七百元转述数量，账本仍无维修费用条目。下一步比较维修方案身份、币种和口头报价证据，区分书面报价、用户采纳与仍未核实的成本条件，并复查已有预算、确认证据和竞争报价。 [公开修订回放](CR04_FIXED_REVISIONS_REPLAY.md)

## 复算命令

在冻结检出的 `platform/future_model` 执行。

```bash
export PYTHONPATH=src:scripts
model=models/v15_sequence_zh.json
digest=d9be4da83b893b1c6a2006bc6bb769c3549c013e2fe3f65fa0f3cdd657141fd5
python scripts/diagnose_cr04_chinese_decimals.py
python scripts/verify_cr12_later_walk_attribution_transport.py "$model" "$digest"
python scripts/verify_cr12_walk_condition_transport.py "$model" "$digest"
python scripts/verify_cr12_route_scope_transport.py "$model" "$digest" --expect-held
python scripts/verify_cr12_route_ambiguity_transport.py "$model" "$digest"
python scripts/verify_cr12_outlet_count_transport.py "$model" "$digest"
python scripts/verify_cr12_explicit_outlet_count.py "$model" "$digest"
python scripts/verify_cr12_refund_transport.py "$model" "$digest"
python scripts/verify_v13_candidate.py --candidate-model "$model" --candidate-sha256 "$digest" --prefix /api/v9/decisions --label cr12-zh-decimals-freeze --output /tmp/cr12-zh-decimals-public.json
python scripts/diagnose_cr04_revisions.py /tmp/cr12-zh-decimals-public.json --confirmed-scope-probe
python -m pytest -q --ignore=tests/test_independent_pr56_holdout.py --ignore=tests/test_pr57_independent_holdout.py
```
