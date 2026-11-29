# CR12 · 多路线歧义与转述暂缓冻结

2026-11-29。运行候选固定为 `567b9a0d8bfbd83763c0164c9255041dcedab628`，远端 main 为 `b669944e242bc1aab283058fa94781feb949ac17`，v0.15 参照为 Draft PR #70 的 `cea84bca34ef4c2271a4159b27b8689f678960dc`。在分离 HEAD 的干净检出中复放，两份独立留出文件排除在检出之外。相对上一冻结，运行源码变化集中在会话宿主与路线范围模块。 [上一冻结](CR12_ROUTE_SCOPE_HOLD_FREEZE.md) · [运行回执](CR04_ROUTE_HOLD_AMBIGUITY_RUNTIME.md)

| 固定对象 | Git blob | SHA-256 |
| --- | --- | --- |
| `decision_conversation.py` | `a52bd240ddb34795baf2b518c259832718e05eb1` | `4dda379292697049f4813971672218d461e64783a8031e0f9f94ce9b186b1283` |
| `decision_route_scope.py` | `dba783c50b790430d0a15d1c01b193c367d06d6a` | `de4a2e809f8c5bfc20e5cfc1d0b7334108ccaf1112251cf6f5b3a06cc53d65f5` |
| `models/v15_sequence_zh.json` | `4cabe1ed60832351e8f69ed5972654eaff7fde73` | `d9be4da83b893b1c6a2006bc6bb769c3549c013e2fe3f65fa0f3cdd657141fd5` |

固定评分记录中的 56 项源码摘要均与检出文件匹配。摘要映射按键排序并紧凑编码为 JSON 后的 SHA-256 为 `030b89b230a8c4c3b4261623dff9b5f1b171b661f98f293c899ef121fffb054a`。

## 复算

- 认证 API 和禁网 CLI 各复放 51 条样例及具名、通用两个对照。29 条暂缓、16 条保留及 6 条无草案均逐项复现。已核对的原条件在转述或询问归属时继续有效。多个目的地时，后续具名确认只替换指定路线。输出与运行报告逐字节一致，SHA-256 为 `f35f165ad5c53db5c4d627b637456adcacaed67bac9935ad6c6a84391738f118`。
- 原 58 条路线样例及确认对照复现，来源回执与上一冻结一致，九条通用草案依新规则暂缓。新输出 SHA-256 为 `c48f239255b147677985e361e9aac2a0eb3a84d7b5b0475db8926f30c8688ec7`。54 条只读插座、13 条显式插座、45 条退款及现金对照与上一冻结逐字节一致。
- 固定公开集覆盖 32 个情节、64 轮和 167 项标注。语料、汇总、确认结果、来源锚点、冷启动动作代理和十条分阶段回执与上一冻结一致。账本候选为 4 条，修订链接为 0/10，硬义务锚点为 19/27，值与单位为 10/23。 [固定评分参照](v15_fixed_public.json)
- 开发回归通过 1222 项 Python 测试和 11 个子测试，有一条既有 Starlette 弃用警告。用现有依赖完成 Web 构建，4 项协议测试通过。Apple 真机、独立竞争评价及正式准入仍待验证。新增费用为零。

## 下一项研究

补充对照先确认通用步行上限 20 分钟，再输入「如果下雨」与「步行上限改为十二分钟」的组合。逗号连接时原值保持有效，换行或分号连接时仍生成可用「对」确认的 12 分钟通用草案。后置「前提是地铁开通」的对照保留原 20 分钟。下一项先验证换行或分号后条件能否延续到同一更正，同时保留显式结束条件和独立要求。

同一补充对照还复现了跨轮归属缺口。通用更正已成草案后，独立下一轮「这是朋友转述的」或「这条步行上限更正是朋友说的」仍会留下该草案，随后「对」可确认 12 分钟。跨轮归属须另核对原话修订、当前草案与已确认条件，尤其是中间有独立预算或其他编辑时。

## 复放

在冻结源码的 `platform/future_model` 执行。

```bash
export PYTHONPATH=src:scripts
model=models/v15_sequence_zh.json
digest=d9be4da83b893b1c6a2006bc6bb769c3549c013e2fe3f65fa0f3cdd657141fd5
python scripts/verify_cr12_route_ambiguity_transport.py "$model" "$digest"
python scripts/verify_cr12_route_scope_transport.py "$model" "$digest" --expect-held
python scripts/verify_cr12_outlet_count_transport.py "$model" "$digest"
python scripts/verify_cr12_explicit_outlet_count.py "$model" "$digest"
python scripts/verify_cr12_refund_transport.py "$model" "$digest"
python scripts/verify_v13_candidate.py --candidate-model "$model" --candidate-sha256 "$digest" --prefix /api/v9/decisions --label cr12-route-ambiguity-freeze --output /tmp/cr12-route-ambiguity-public.json
python scripts/diagnose_cr04_revisions.py /tmp/cr12-route-ambiguity-public.json --confirmed-scope-probe
python -m pytest -q --ignore=tests/test_independent_pr56_holdout.py --ignore=tests/test_pr57_independent_holdout.py
```
