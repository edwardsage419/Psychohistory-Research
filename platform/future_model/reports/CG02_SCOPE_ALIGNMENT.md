# CG02 · 组合语义作用域对齐与数量边界

2026-12-02 UTC。基线 `40f7b1b766ad98afc67f6b01b82e7f6613590182`。在已核实的数量与关系融合上，时间跨度由同一数量框架中互相包含的原文证据对齐，并检查时间跨度和主体、属性、比较词、数量字段的分离。对已经识别为估计的框架，只有原文存在唯一、位置相容的已识别标记时才补充不确定性跨度。两项更改都保留原关系、语气和零权限。无需拟合或修改权重。 [原融合复算](CG02_RELATION_FUSION.md) · [作用域消融](../scripts/diagnose_cg02_scope_alignment.py)

| 组别 | 合成精确 /1152 | 复杂完整 /43 | 组合完整 /16 | 多作用域 /10 | 新族完整 /28 |
| --- | ---: | ---: | ---: | ---: | ---: |
| 已核实融合 | 1080 | 20 | 9 | 5 | 10 |
| 时间校准 | 1080 | 20 | 9 | 5 | 10 |
| 不确定性校准 | 1080 | 20 | 9 | 5 | 10 |
| 联合校准 | 1080 | 20 | 10 | 6 | 10 |

联合臂补齐了合作社转述中“明年夏天”和“可能”的共同作用域，恢复属性“地租”。单项消融未通过完整框架。原组合集的硬误提和漏检仍为 0、1，复杂集仍为 0、4，新族仍为 2、2。新作者构式未见完整指标改善。原公开宿主评分复算仍为修订链 0/10、数量单位 10/23、硬义务 19/27、未经核对完整筛查 0/64。 [共享运行复算](../scripts/verify_cg02_sequence_fusion.py)

显式本地注册 `sequence_fusion_zh@0.15.2` 共用旧的权重，独立清单 SHA-256 为 `4aacc73d78ef25c94e90c5695742865c5dab25096ed688ce851ed20c99cfe74d`。认证 API 与断网 CLI 的五条原文回执一致。1,242 轮来源锚点和评分模型一致。联合回执 SHA-256 为 `ad35244f4566f7b1f9c9273f8f0c03338c0e9071183c2863301f819529f4bcd5`，消融分数为 `21e651961177bdd1719b3e9e79fc454e13343e2a30c066614b68a6241cae33a8`。1,616 项 Linux Python 测试与 11 项子测试通过，保留既有 Starlette 弃用提示。独立评价、Apple 真机和真实使用效果为 NOT_RUN。零新增费用。

## 数量边界对照

独立研究脚本比较冻结融合、任意数字尾接和只在原框架末尾扩展。扩展保留整个原文数量并对未知精度弃权，没有推定“一米二”中的第二位单位。16 条作者对照按隐含小单位、紧邻指代、明确组合计量和小数分四族。紧邻指代族的现有正确覆盖为 3/4，任意扩展降至 0/4，框架末尾限制恢复到 3/4。隐含小单位从 0/4 升至 3/4，第四例显示序列已经把完整短写当成可直接比较的数量，仅扩展截短片段无法解决。原八族的数量锚点 25/28→26/28，硬误提 2→1，漏检仍为 2。固定合成、旧复杂、组合与多作用域均持平。数值尾接继续保留为研究对照，等待统一数量表达资格；既有完整的复合单位继续走精确有理数解析。数量对照 SHA-256 为 `8a59cba1b02d1769ccc7e63c0d0e72aa826f2756e52181223bec158ce9eb3f6c`。 [数量对照](../scripts/diagnose_cg02_quantity_boundaries.py)

```bash
cd platform/future_model
export PYTHONPATH=src:scripts
python scripts/diagnose_cg02_scope_alignment.py --output /tmp/cg02-scope.json
python scripts/diagnose_cg02_quantity_boundaries.py --output /tmp/cg02-quantity.json
python scripts/verify_cg02_sequence_fusion.py models/v15_scope_fusion_zh.json \
  4aacc73d78ef25c94e90c5695742865c5dab25096ed688ce851ed20c99cfe74d \
  --aligned-scopes --score-parity
```
