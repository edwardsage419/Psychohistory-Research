# CR12 · 只读退款回执候选冻结

2026-11-29。运行候选固定为 `c9436e68d724614fb8a5b350f535cbabbe137eba`。远端 main 为 `b669944e242bc1aab283058fa94781feb949ac17`，v0.15 参照为 PR #70 的 `cea84bca34ef4c2271a4159b27b8689f678960dc`。复算使用分离 HEAD 的干净检出，两份独立留出文件排除在检出之外。相对上一冻结，运行源码变化为退款语义、会话宿主和顶层引号处理。模型、Web 源码和 Apple 资源保持原版本。 [上一冻结](CR12_MIXED_BUDGET_ATTRIBUTION_FREEZE.md) · [运行回执](CR04_REFUND_FACT_REVERSAL_RUNTIME.md)

| 固定对象 | Git blob | SHA-256 |
| --- | --- | --- |
| `decision_refunds.py` | `24b253ad3b895fcce5dca083f8d52e5e1ebef0b8` | `439ec33b6e68eecd5b2121b1b2612645e04115f360d22853dd7a0e649a7a382a` |
| `decision_language.py` | `9e3d7c0ac3e6fbde5dd8106fea7df3927fe502d9` | `f6f9a3fd8dfcb013b03e5a0676f31c8ae5640ed590473d121196f6b448cf5f0a` |
| `decision_conversation.py` | `05613e475d4c3bc6ebc5b4d7c2c97c9d146fe14a` | `307e657bdc7d7eddee7a5965579f1d10a22f3eb2e147343c40b7339632cb714c` |
| `models/v15_sequence_zh.json` | — | `d9be4da83b893b1c6a2006bc6bb769c3549c013e2fe3f65fa0f3cdd657141fd5` |

54 个评分源码摘要均与检出文件一致。摘要映射按键排序并用紧凑 JSON 编码后的 SHA-256 为 `bf7904a0f52d9dc93c7713e9730a45e41fc64c3e380069a3c9338daedd693a40`。

## 复算

- 41 条退款诊断逐字节复现，SHA-256 为 `bdd79272fefae53daab14fcae5e5494dfe56361c739b604c9ce4fc5bdba0115d`。认证 API 与禁网 CLI 各复放 45 条语义用例及一个现金对照，输出与运行回执逐字节一致，SHA-256 为 `a572e1c5ca377a344679fcd3de973ee1257829ed88164a74673f2858359c1183`。 [诊断脚本](../scripts/diagnose_cr04_refund_reversal.py) · [双入口回放](../scripts/verify_cr12_refund_transport.py)
- 9 条退款反转的定位范围明确，4 条需要核对原有范围，32 条对照无误关联。13 条描述性标识均被确认入口拒绝。L03 保留旧动作未知和新币种未明示的状态。可退金额和自然语言的到账表述均保留原现金余额，只有明确确认并关联原付款的结构化到账将 1000 元变为 1500 元。
- 同轮预算诊断、32 条预算入口回执及固定模型回读、排程、预算范围回执都与上一冻结逐字节一致。
- 固定公开评分覆盖 32 个情节、64 轮、167 项标注。语料身份、汇总、确认结果、来源锚点及 10 条修订的分阶段回执与上一冻结一致。公开修订标记为 7/10，账本链接为 0/10。 [固定评分](v15_fixed_public.json)
- 从冻结源码使用现有依赖重建 Web，4 项协议测试通过。Python 开发回归通过 1155 项及 11 个子测试，有一条既有 Starlette 弃用警告。

## 下一项研究

固定公开 S04 前态为「家里只有一个空插座」，后续为「插座数量刚核实是两个，之前那个数字不准」。两轮均识别到「插座」描述性属性，未生成账本主张；后续有 `UNRESOLVED_TARGET` 编辑。即使先明确记录并确认家里的一个空插座，原后续仍维持未解引用。

明确命令对照「记录『家里』的『空插座数量』为一个」和「把『家里』的『空插座数量』改为两个」通过原有开放属性入口生成待确认修订。显式确认后原值为 `SUPERSEDED`、新值为 `USER_CONFIRMED`。将新字段写成普通「插座数量」，或把地点写为「办公室」，均未生成修订草案，原值保持已确认。下一项将验证自然语言中的地点、空闲与总量、离散单位及前值引用。歧义场景需要范围核对，固定评分口径继续使用原版本。

退款隔轮回指、开放主体和正式账本确认仍待验证。独立竞争评价由保管轨开展，Apple 真机与正式准入仍待验证。新增费用为零。

## 复放

在候选检出的 `platform/future_model` 执行：

```bash
export PYTHONPATH=src:scripts
model=models/v15_sequence_zh.json
digest=d9be4da83b893b1c6a2006bc6bb769c3549c013e2fe3f65fa0f3cdd657141fd5
python -m pytest -q --ignore=tests/test_independent_pr56_holdout.py --ignore=tests/test_pr57_independent_holdout.py
python scripts/verify_v13_candidate.py --candidate-model "$model" --candidate-sha256 "$digest" --prefix /api/v9/decisions --label cr12-refund-freeze --output /tmp/cr12-refund-public.json
python scripts/diagnose_cr04_revisions.py /tmp/cr12-refund-public.json --confirmed-scope-probe
python scripts/diagnose_cr04_refund_reversal.py > /tmp/cr12-refund-diagnostic.json
python scripts/verify_cr12_refund_transport.py "$model" "$digest" > /tmp/cr12-refund-transport.json
```
