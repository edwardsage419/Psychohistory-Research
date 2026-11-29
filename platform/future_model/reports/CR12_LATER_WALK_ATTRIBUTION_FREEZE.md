# CR12 · 步行更正跨轮归属冻结

2026-11-29。运行候选固定为 `826371766f573b07d8aa2fc2b070b2aaae3d3972`，远端 main 为 `b669944e242bc1aab283058fa94781feb949ac17`，v0.15 参照为 Draft PR #70 的 `cea84bca34ef4c2271a4159b27b8689f678960dc`。在分离 HEAD 的干净检出中复算，两份独立留出文件排除在检出之外。 [运行回执](CR04_LATER_WALK_ATTRIBUTION_RUNTIME.md) · [上一冻结](CR12_WALK_CONDITION_BOUNDARY_FREEZE.md)

| 固定对象 | Git blob | SHA-256 |
| --- | --- | --- |
| `decision_conversation.py` | `6a8ca3256f19adbb8f8ec24236c22fa207cd2a78` | `3d67b29e435867ef0f98fe93c4640d25285d99497c2e0f060931b7ce25e97473` |
| `decision_language.py` | `a73333eacbf9a46184f5dc14423c6a9bc5d122fc` | `0999f2da69502bae817ffde4d9bb30f2d99c1bc0a530b76dfdda2f25c80e099a` |
| `decision_route_scope.py` | `33772c28bfcf4f1572c2874f5a285535f3823c21` | `fb11e65d1f3aeed214ffb3f1c026c88c1bf1a8a35a6c99f33422cace95be4abb` |
| `models/v15_sequence_zh.json` | `4cabe1ed60832351e8f69ed5972654eaff7fde73` | `d9be4da83b893b1c6a2006bc6bb769c3549c013e2fe3f65fa0f3cdd657141fd5` |

固定评分的 57 项源码摘要均与检出文件匹配。摘要映射按键排序并紧凑编码为 JSON 后的 SHA-256 为 `93f52f658c9f87c9557bdb98aaab274eab83aaf49f7ac83ced963961224b130d`。

## 冻结复算

- 认证 API 和禁网 CLI 分别完成 59 条跨轮引用及 4 条额外对照。22 条草案退出确认，2 条进入待核对，35 条保持未绑定。24 条归属的当前和过期选择都被拒绝。18 条原限值恢复，13 条独立预算确认。步行与预算转述同轮出现时，两个顺序均能分别回读原始限值。回执逐字节复现，SHA-256 为 `8db72897775dc2a28604e570bca0c5d0c3138f7c59267be8ebdb3175857d9fd9`。
- 42 条跨句条件、51 条多路线与同轮归属、58 条路线范围、54 条只读插座及 13 条显式插座、45 条退款与另设现金对照逐字节复现上一冻结。
- 固定公开集覆盖 32 个情节、64 轮及 167 项标注。汇总、确认结果、来源锚点、冷启动动作代理及 10 条分阶段修订回执均与上一冻结一致。账本候选为 4 条，修订链接为 0/10，硬义务锚点为 19/27，值与单位为 10/23。 [固定评分参照](v15_fixed_public.json)
- 初次浅检出缺少科研来源测试需要的历史提交，出现 19 项失败。补齐本地 Git 历史和 main 引用后，同一候选通过 1252 项 Python 测试和 11 个子测试，有一条既有 Starlette 弃用警告。Web 构建及 4 项协议测试通过。Apple 真机评价、独立竞争评价及正式准入仍待验证。新增费用为零。

## 下一项研究

已有解析接受「五点五」「一点零五」和全角 `１２．５`。包含十、百等整数单位的「十二点五」「十二点五六」「十点〇五」「一百零二点五」无法投影。「一百二点五」仍属有歧义的缩略形式。下一步比较整数位与小数位分段解析，并复查时间点、金额数量级、全角数字、空格与污损标点对硬义务及更正归属的影响。

## 复算命令

在冻结源码的 `platform/future_model` 执行。

```bash
export PYTHONPATH=src:scripts
model=models/v15_sequence_zh.json
digest=d9be4da83b893b1c6a2006bc6bb769c3549c013e2fe3f65fa0f3cdd657141fd5
python scripts/verify_cr12_later_walk_attribution_transport.py "$model" "$digest"
python scripts/verify_cr12_walk_condition_transport.py "$model" "$digest"
python scripts/verify_cr12_route_scope_transport.py "$model" "$digest" --expect-held
python scripts/verify_cr12_route_ambiguity_transport.py "$model" "$digest"
python scripts/verify_cr12_outlet_count_transport.py "$model" "$digest"
python scripts/verify_cr12_explicit_outlet_count.py "$model" "$digest"
python scripts/verify_cr12_refund_transport.py "$model" "$digest"
python scripts/verify_v13_candidate.py --candidate-model "$model" --candidate-sha256 "$digest" --prefix /api/v9/decisions --label cr12-later-walk-freeze --output /tmp/cr12-later-walk-public.json
python scripts/diagnose_cr04_revisions.py /tmp/cr12-later-walk-public.json --confirmed-scope-probe
python -m pytest -q --ignore=tests/test_independent_pr56_holdout.py --ignore=tests/test_pr57_independent_holdout.py
```
