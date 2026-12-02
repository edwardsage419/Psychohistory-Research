# CG02 · 融合候选的共享运行入口

2026-12-02 UTC。基于 `f47ca0a42ea722a9b33fa892b8e7b1d8a69bc073` 的候选对照。新增本地显式选择的 `sequence_fusion_zh@0.15.1`。组合清单和两份原权重都核对 SHA-256。清单 286 字节，原权重仍为 1,569,340 字节。共享解析注册器在认证 API 和断网 CLI 启用相同候选。新入口的原文切片和语义作用域由已有注册协议统一核验。 [融合对照](CG02_RELATION_FUSION.md) · [清单](../models/v15_sequence_fusion_zh.json)

- 真实入口在四条作者对照上逐字一致。补回直接测量，删除没有数字的“有”，保留“六毫米”及序列原有条件读法，疑问仍为疑问。四条均无用户确认或筛查权限。
- 1,242 轮跨四套开发材料的原文锚点和候选字段全部与已评分的数字字形臂一致。固定合成精确 1080/1152，复杂 20/43，组合 9/16，多作用域 5/10。八个新作者构式族完整 10/28。
- 同一固定评分器走认证宿主，修订 0/10、数量单位 10/23、硬义务 19/27，意外完整筛查 0/64。新适配器仍只登记描述性候选。误归属、错误硬提议和跨轮修订的剩余缺口见前一实验。
- 支持环境回归为 1,615 项 Python 和 11 项子测试，一条既有 Starlette 弃用提示。资料和测试保持独立留出的隔离。Apple 真机、独立验收、真实使用效果为 NOT_RUN。新增费用为零。

清单 SHA-256 为 `781c60ca9b70bdc255bde37eee934af471fe5d6877cab79875d0c86612804d3b`。含来源逐条校验的双入口回执 SHA-256 为 `bc9b28ea3acf72745b840c2a3273383757b561f1752a66f62b09b82c9eac4e61`。省略本地候选参数即可继续使用默认注册组。 [双入口复算](../scripts/verify_cg02_sequence_fusion.py)

```bash
cd platform/future_model
export PYTHONPATH=src:scripts
model=models/v15_sequence_fusion_zh.json
digest=781c60ca9b70bdc255bde37eee934af471fe5d6877cab79875d0c86612804d3b
python scripts/verify_cg02_sequence_fusion.py "$model" "$digest" --score-parity
python scripts/verify_v13_candidate.py --candidate-model "$model" --candidate-sha256 "$digest" \
  --prefix /api/v9/decisions --label cg02_fusion_host --output /tmp/cg02-fusion-host.json
```
