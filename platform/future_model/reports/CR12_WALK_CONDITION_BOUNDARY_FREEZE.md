# CR12 · 步行更正跨句条件冻结

2026-11-29。运行候选固定为 `96d739b44dfeffd0813d4c28012bd384a9a5eef6`，远端 main 为 `b669944e242bc1aab283058fa94781feb949ac17`，v0.15 参照为 Draft PR #70 的 `cea84bca34ef4c2271a4159b27b8689f678960dc`。在分离 HEAD 的干净检出中复放，两份独立留出文件排除在检出之外。相对上一冻结，运行源码变化集中在条件回执、会话宿主和更正链接。 [上一冻结](CR12_ROUTE_AMBIGUITY_FREEZE.md) · [运行回执](CR04_WALK_CONDITION_BOUNDARY_RUNTIME.md)

| 固定对象 | Git blob | SHA-256 |
| --- | --- | --- |
| `decision_walk_conditions.py` | `a98a6edc824a6983fff3113af3387f9f51e61b60` | `5e6f67403bca18abd4efd2c35e075e00ebf0a87b77bde3338a33598f5410199e` |
| `decision_conversation.py` | `49a59d5efd5e7d49da0d16bdfd16c29446807d90` | `5d16894f8dc9211bb76e4bdcc5e2d89f7247bc2e51ee491e70d292556d01e3f3` |
| `decision_cognition.py` | `86a329669123e0a626fd72c6f6ee3be5f9606b1a` | `71ac52a84d31704ed19c68b5cc3555ad31afcb89925cb64564b6b2d7833e3fa5` |
| `models/v15_sequence_zh.json` | `4cabe1ed60832351e8f69ed5972654eaff7fde73` | `d9be4da83b893b1c6a2006bc6bb769c3549c013e2fe3f65fa0f3cdd657141fd5` |

固定评分记录中的 57 项源码摘要均与检出文件匹配。摘要映射按键排序并紧凑编码为 JSON 后的 SHA-256 为 `301f7de7ba9d5152781aa9bdfb07ab87532e7a4746352e1175b49cc45db7ff9f`。

## 复算

- 认证 API 和禁网 CLI 各复放 42 条样例及具名、通用两个对照。27 条条件更正保持待核对，当前和过期选择均无法确认，原有上限继续有效。15 条独立更正可以完成。两条独立预算仍能确认，独立等待义务保留。回执逐字节复现，SHA-256 为 `0e78cce469be433d075ed276dff883ea0d52ac2270c9b41bf4158f0267aa3ffd`。
- 原 58 条路线回放仅改变一条换行条件，原先的通用草案被暂缓，输出 SHA-256 为 `77584a51278590592481c99567b8294596715764dd553e2c277bf45bfbd4a3e3`。51 条多路线与归属、54 条只读插座、13 条显式插座、45 条退款及现金对照与上一冻结逐字节一致。
- 固定公开集覆盖 32 个情节、64 轮和 167 项标注。汇总、确认结果、来源锚点、冷启动动作代理和 10 条分阶段回执与上一冻结一致。账本候选为 4 条，修订链接为 0/10，硬义务锚点为 19/27，值与单位为 10/23。 [固定评分参照](v15_fixed_public.json)
- 开发回归通过 1229 项 Python 测试和 11 个子测试，有一条既有 Starlette 弃用警告。用现有依赖完成 Web 构建，4 项协议测试通过。Apple 真机、独立竞争评价及正式准入仍待验证。新增费用为零。

## 下一项研究

补充复放先确认 20 分钟通用上限，再提出 12 分钟更正。随后单开一轮说「这是朋友转述的」或「十二分钟是同事的建议」，12 分钟仍待确认，接着回复「对」会替换原 20 分钟。加入独立预算后，具名的「这条步行上限更正是朋友说的」也出现同一缺口。原本已明确确认 12 分钟的对照继续保留该值。

下一项比较相邻和隔轮归属。需要把归属限制在匹配的未确认草案及来源修订，同时核对更晚的 10 分钟更正、已过时的 12 分钟草案、独立预算及合法第一人称确认。

## 复放

在冻结源码的 `platform/future_model` 执行。

```bash
export PYTHONPATH=src:scripts
model=models/v15_sequence_zh.json
digest=d9be4da83b893b1c6a2006bc6bb769c3549c013e2fe3f65fa0f3cdd657141fd5
python scripts/verify_cr12_walk_condition_transport.py "$model" "$digest"
python scripts/verify_cr12_route_scope_transport.py "$model" "$digest" --expect-held
python scripts/verify_cr12_route_ambiguity_transport.py "$model" "$digest"
python scripts/verify_cr12_outlet_count_transport.py "$model" "$digest"
python scripts/verify_cr12_explicit_outlet_count.py "$model" "$digest"
python scripts/verify_cr12_refund_transport.py "$model" "$digest"
python scripts/verify_v13_candidate.py --candidate-model "$model" --candidate-sha256 "$digest" --prefix /api/v9/decisions --label cr12-walk-condition-freeze --output /tmp/cr12-walk-condition-public.json
python scripts/diagnose_cr04_revisions.py /tmp/cr12-walk-condition-public.json --confirmed-scope-probe
python -m pytest -q --ignore=tests/test_independent_pr56_holdout.py --ignore=tests/test_pr57_independent_holdout.py
```
