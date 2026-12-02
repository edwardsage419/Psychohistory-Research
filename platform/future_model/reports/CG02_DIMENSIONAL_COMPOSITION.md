# CG02 · 子单位与完整名词边界

2026-12-02 UTC。开发基线 `0dae03352d1f2c7ccb78d3b8d75fbd2f8a4c7782`。共享数量表达支持明确的公制“半”、升和毫升的精确换算，以及分量区间。原文单位和末尾分数保留锚点。裸“升”需要完整数量边界、可复算的后接子单位或同分句中的容量证据。升职、升级等动词用法保留普通语义，半径和半数保留名词原义。 [原文数量入口](../src/psychohistory/decision_language.py) · [单位换算](../src/psychohistory/decision_quantities.py)

在冻结评分上，单独恢复计量单位与“半”仍为 10/16。随后评估补齐结构主体和属性的做法，无条件补齐虽然达到组合 12/16，却使固定复杂帧由 21/43 退到 19/43。最终只在新量值具备完整原文依据时核对名词边界，保持语气、说话人及条件范围。固定合成为 1,080/1,152，复杂 21/43，组合达到 12/16，多作用域 6/10。既有作者关系族为 13/28，误提的硬关系为零。 [候选边界](../src/psychohistory/decision_sequence_roles.py) · [冻结评分](../scripts/diagnose_cg02_attribution.py)

12 条独立编写的量值表达对照中，宿主精确结果由 1/12 到 12/12，候选数量范围由 5/12 到 12/12。疑问及报告前缀有专门的角色回归。前版 v0.15.5 的 15 条已定位候选与基线一致。 [分组诊断](../data/cg02_dimension_composition.tsv) · [作者回归](../tests/test_decision_language_v12.py)

认证 API 与禁网 CLI 对 3.5 米及 2,500 克完成等值通过和超限拒绝的独立十进制复算。开放属性“储液罐容量”先核对一升五百毫升，后明确更正二升半，精确值由 1.5 升更新至 2.5 升。双入口回执 SHA-256 为 `5526db5a02cd5cac8efd8f337ebcfab1a21838eeb0904b607a6dd37372fd0168`。Web 5 项单测及生产构建通过。 [双入口复算](../scripts/verify_cg02_dimensions.py)

显式候选 v0.15.6 沿用原有权重及 1,570,804 字节总体积。Linux 固定开发和作者复算 CPU 约 4.06 秒、峰值 78,668 KiB。非留出回归通过 1,743 项和 11 项子测试。固定公开宿主为修订 1/10、量值单位 12/23、硬义务 22/27、未经确认筛查 0/64。Apple 真机、独立验收及真实使用效果为 NOT_RUN。新增费用为零。 [候选清单](../models/v15_dimension_fusion_zh.json)

紧接的作用域原型在原评分上得到组合 16/16、多作用域 10/10。原型仍需按表达族测试日期后缀、事件边界、展望情态及计数周期，再决定接入方式。

```bash
cd platform/future_model
PYTHONPATH=src:scripts python scripts/verify_cg02_dimensions.py models/v15_dimension_fusion_zh.json 6bf307ab3df3d98f9b14fa52f9cdacf339fef63ba1e45eb58613358ab35ac614
PYTHONPATH=src:scripts python scripts/diagnose_cg02_number_tails.py models/v15_dimension_fusion_zh.json 6bf307ab3df3d98f9b14fa52f9cdacf339fef63ba1e45eb58613358ab35ac614 --fixture data/cg02_dimension_composition.tsv
```
