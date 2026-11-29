# CR12 · 路线范围核对与通用草案暂缓冻结

2026-11-29。运行候选固定为 `eb88d72fb54c494417607da2075675de147e3af2`，远端 main 为 `b669944e242bc1aab283058fa94781feb949ac17`，v0.15 参照为 Draft PR #70 的 `cea84bca34ef4c2271a4159b27b8689f678960dc`。使用分离 HEAD 的检出复放上一运行基线和新候选，两份独立留出文件排除在检出之外。相对上一冻结，运行源码变化集中在会话宿主和路线范围核对模块。 [上一冻结](CR12_OUTLET_COUNT_FREEZE.md) · [只读回执](CR04_UNNAMED_ROUTE_REVISION_RUNTIME.md) · [通用草案暂缓](CR04_ROUTE_SCOPE_GENERIC_HOLD.md)

| 固定对象 | Git blob | SHA-256 |
| --- | --- | --- |
| `decision_conversation.py` | `8d323a3c9684956f86e1f327ff8e57b96344f6a8` | `b94a394967bf731b98b0f6d5ecf45c7dd1b9a9ac8bf0bf40aa4dcf41f50399f9` |
| `decision_route_scope.py` | `8218dbcbeedfd976b7767afd0c78ee60e0432d74` | `eb3196d708ae431cccf776eed1abcbd711a2d622fe6851f8652662b402c9e3cc` |
| `models/v15_sequence_zh.json` | `4cabe1ed60832351e8f69ed5972654eaff7fde73` | `d9be4da83b893b1c6a2006bc6bb769c3549c013e2fe3f65fa0f3cdd657141fd5` |

固定评分记录中的 56 项源码摘要均与检出文件匹配。摘要映射按键排序并紧凑编码为 JSON 后的 SHA-256 为 `1678cda6aa0a0572c9711c21d65624f37b9e7883345b34299613794e61f3a7d2`。

## 复算结果

- 上一运行基线的路线回执逐字节复现。候选在认证 API 和禁网 CLI 上各复放 58 条样例以及四个确认对照，匹配本轮工作树的输出，SHA-256 为 `c76abc3203806b37081cd3816b2e3726b55facdc9cb3b7470b22f8da56cbef48`。17 条来源回执、41 条无关联对照、13 条通用草案暂缓与原实验一致。S02 在核对前保留旧路线，随后具名确认可以正确替换。原有独立预算及通用更正仍可确认。
- 54 条只读插座、13 条显式插座、45 条退款及一个现金对照与上一冻结逐字节一致。模型、公开语料、来源候选锚点、冷启动动作代理和确认结果保持原值。
- 10 条分阶段公开回执中，S02.2 的未链接草案被暂缓并提示核对原条件。候选数、产生候选的轮次和标注账本锚点覆盖各从 5 降至 4，单问号轮次从 40 增至 41。编辑标记为 7/10，公开账本修订链接 0/10，硬义务锚点 19/27，值与单位 10/23，未出现主动发布筛查。 [固定评分参照](v15_fixed_public.json)
- Python 开发回归通过 1209 项测试和 11 个子测试，有一条既有 Starlette 弃用警告。用现有依赖重建 Web，4 项协议测试通过。独立竞争评价、Apple 真机和正式准入仍待验证，新增费用为零。

## 下一项研究

在候选上额外复放两种仍能提交未链接通用草案的情形。两条已确认路线同时存在时，未指定目的地的 12 分钟更正仍可成为独立通用上限，车站 15 分钟和诊所 20 分钟继续有效。后置「这是朋友转述的」使该轮无来源回执，当前入口依然允许独立确认 12 分钟通用值。两种对照均未发布分析。下一项分别核对多路线歧义和后置归属，同时保留已有的通用证据、更正链及独立限制。

## 复放

在冻结源码的 `platform/future_model` 执行。

```bash
export PYTHONPATH=src:scripts
model=models/v15_sequence_zh.json
digest=d9be4da83b893b1c6a2006bc6bb769c3549c013e2fe3f65fa0f3cdd657141fd5
python scripts/verify_cr12_route_scope_transport.py "$model" "$digest" --expect-held
python scripts/verify_cr12_outlet_count_transport.py "$model" "$digest"
python scripts/verify_cr12_explicit_outlet_count.py "$model" "$digest"
python scripts/verify_cr12_refund_transport.py "$model" "$digest"
python scripts/verify_v13_candidate.py --candidate-model "$model" --candidate-sha256 "$digest" --prefix /api/v9/decisions --label cr12-route-hold-freeze --output /tmp/cr12-route-hold-public.json
python scripts/diagnose_cr04_revisions.py /tmp/cr12-route-hold-public.json --confirmed-scope-probe
python -m pytest -q --ignore=tests/test_independent_pr56_holdout.py --ignore=tests/test_pr57_independent_holdout.py
```
