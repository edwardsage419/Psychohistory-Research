# CG02 · 角色边界候选的本地运行

2026-12-02 UTC。基线 `916f971173656fab840718d9ddccbdef9180f5c6`。将分情节训练的四轮角色边界排序接入现有显式本地候选协议。清单 `v15_role_fusion_zh.json` 单独登记为 `sequence_fusion_zh@0.15.3`，读取相邻的两份冻结原权重及 31 个自研稀疏参数，同时核对每个 SHA-256。现有候选可与同一代码复算。 [训练对照](CG02_ROLE_BOUNDARIES.md) · [清单](../models/v15_role_fusion_zh.json)

1,242 轮锚点与研究评分预测逐条一致。固定开发集为合成 1080/1152、复杂 21/43、组合 10/16、多作用域 6/10。八个外部于原开发集的作者构式族为 10/28。认证 API 与禁网 CLI 的六个原文回执一致，并实测恢复“微光展”的属性“实地布置”和精确比较词“恰好”。候选权限为 `NONE`。固定宿主原评分仍为修订 0/10、数量单位 10/23、硬义务 19/27、意外完整筛查 0/64。复杂帧一处新失败和新族两项硬误提的原边界详见训练对照。

31 个参数的完整权重文件为 1,049 字节。新清单 415 字节，两份冻结权重合计 1,569,340 字节。以原训练和开发材料从零复算，导出文件逐字节一致。清单 SHA-256 为 `ec17a273390e5713865313aff8b92f5d05b34f135ebf23fb041c08f8dfc04217`，角色参数为 `0ef79c07f48fec04b6d93991000983de0c08b948f6ff56d80db3998d5110dc58`，运行回执为 `46d2b012055997c5f166c4d7f43af89a12385a95f2dc6bd12337c19e52cc15fb`。

1,629 项 Python 回归、11 项子测试通过，保留既有 Starlette 弃用提示。Apple 真机、独立保管轨及真实使用效果为 NOT_RUN。零新增费用。 [运行复算](../scripts/verify_cg02_sequence_fusion.py)

```bash
cd platform/future_model
export PYTHONPATH=src:scripts
python scripts/compare_cg02_role_boundaries.py --leave-family-out \
  --output /tmp/cg02-role-report.json --weights-output /tmp/cg02-role-model.json
cmp models/v15_role_boundaries_zh.json /tmp/cg02-role-model.json
python scripts/verify_cg02_sequence_fusion.py models/v15_role_fusion_zh.json \
  ec17a273390e5713865313aff8b92f5d05b34f135ebf23fb041c08f8dfc04217 \
  --ranked-roles --score-parity
```
