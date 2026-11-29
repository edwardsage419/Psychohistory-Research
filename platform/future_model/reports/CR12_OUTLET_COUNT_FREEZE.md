# CR12 · 插座数量候选冻结

2026-11-29。运行候选固定为 `d53d15dbd676c9d546ad16666067ab70709af4e4`，远端 main 为 `b669944e242bc1aab283058fa94781feb949ac17`，v0.15 参照为 Draft PR #70 的 `cea84bca34ef4c2271a4159b27b8689f678960dc`。在分离 HEAD 的干净检出中复算，两份独立留出文件排除在检出之外。相对上一冻结，运行源码变化集中在下表的三个模块，模型使用原有固定权重。 [上一冻结](CR12_REFUND_FACT_REVERSAL_FREEZE.md) · [只读回执](CR04_OUTLET_COUNT_REVISION_RUNTIME.md) · [显式校验](CR04_EXPLICIT_OUTLET_COUNT.md)

| 固定对象 | Git blob | SHA-256 |
| --- | --- | --- |
| `decision_outlet_counts.py` | `d8548358ab85a9a2d724025396b9ee46d260989a` | `8855985365b4b294482efe513d4e60d4428f2fda197c101839a6c0c1bc0342a5` |
| `decision_open_quantity.py` | `510d5fee7b8c3a59d54d57fe91a46dc972c12d61` | `6e3c63e8dedee5002c59dd6b76dc671ee68fd3297e07c37a57dcc78c91bb0090` |
| `decision_conversation.py` | `b4976c9a13ecdbba495caaaa7b7061008bbd4bcc` | `e199bd82a695f59e3d3f7569e61facd2cee3c84cd28739410d3207843823a076` |
| `models/v15_sequence_zh.json` | `4cabe1ed60832351e8f69ed5972654eaff7fde73` | `d9be4da83b893b1c6a2006bc6bb769c3549c013e2fe3f65fa0f3cdd657141fd5` |

固定评分记录中的 55 个源码摘要均与检出文件匹配。摘要映射按键排序并紧凑编码为 JSON 后的 SHA-256 为 `b33d8f22ff4ecb848ec88323c225845900876054aa3d0528fa337cc401629d11`。

## 复算结果

- 认证 API 与禁网 CLI 的 13 条显式入口结果一致。六条无效记录和四条无效更正均停在核对，零个和离地高度的小数更正均可按原规则确认，通用开放属性对照保留小数。JSON 逐字节复现，SHA-256 为 `666894d0bbfc0f6ec83ba0dcfc5cc259b0751d1c768dc0840473cfd755d4b41f`。
- 54 条只读插座回执逐字节复现，SHA-256 为 `83c9f4ccbbc6b110d9179ba5407fa3b192ffe722959b153188ae81e8145ecafa`。15 条确认均被拒绝，S04 保留新地点与新度量待核对。原有 45 条退款回执和现金对照逐字节复现，SHA-256 为 `a572e1c5ca377a344679fcd3de973ee1257829ed88164a74673f2858359c1183`。
- 固定公开语料的 32 个情节、64 轮、167 项标注，以及汇总、确认结果、来源锚点和冷启动动作代理均一致。10 条公开修订的分阶段回执与上一冻结逐字节一致。编辑标记为 7/10，账本链接为 0/10。 [固定评分](v15_fixed_public.json)
- Python 开发回归通过 1191 项测试和 11 个子测试，有一条既有 Starlette 弃用警告。使用现有依赖在冻结源码上完成 Web 构建，4 项协议测试通过。Apple 真机、独立竞争评价和正式准入仍待验证，新增费用为零。

## 下一项研究

S02 先说「任何一套都必须离车站步行十五分钟以内」，再说「步行上限改为十二分钟，其他条件保留」。固定回放只生成 `duration_walk_max` 通用草案，缺少原条件标识。附加对照在第一轮先确认 `车站 / 15 分钟`，第二轮仍没有目的地更正候选，原路线继续显示 `USER_CONFIRMED`。下一项比较唯一相邻路线的只读回指与多个目的地、时间范围、作用范围或通用步行上限同时出现时的核对边界。专用路线确认的旧证据、当前会话和修订身份继续作为对照。

## 复放

在冻结源码的 `platform/future_model` 执行以下命令。

```bash
export PYTHONPATH=src:scripts
model=models/v15_sequence_zh.json
digest=d9be4da83b893b1c6a2006bc6bb769c3549c013e2fe3f65fa0f3cdd657141fd5
python scripts/verify_cr12_explicit_outlet_count.py "$model" "$digest"
python scripts/verify_cr12_outlet_count_transport.py "$model" "$digest"
python scripts/verify_cr12_refund_transport.py "$model" "$digest"
python scripts/verify_v13_candidate.py --candidate-model "$model" --candidate-sha256 "$digest" --prefix /api/v9/decisions --label cr12-outlet-freeze --output /tmp/cr12-outlet-public.json
python scripts/diagnose_cr04_revisions.py /tmp/cr12-outlet-public.json --confirmed-scope-probe
python -m pytest -q --ignore=tests/test_independent_pr56_holdout.py --ignore=tests/test_pr57_independent_holdout.py
```
