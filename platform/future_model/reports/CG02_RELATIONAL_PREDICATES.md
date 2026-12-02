# CG02 · 偏好与后置更正的谓词组合

2026-12-02 UTC，开发基线 `c5be8acdfc370e2f0a1190455c353e678f41547e`。固定合成集剩余 72 项错分分别来自 36 项“若能有……更合意”和 36 项“……是修正后的……”。前一类数量关系缺失评价谓词，旧版把目标读成观察。后一类把数量放在句首，旧版未提取后置更正关系。候选 v0.15.11 把完整数量和前后谓词组成同一帧，保留比较词、偏好评价、更正标记、属性及明确的所属主体。 [谓词组合](../src/psychohistory/decision_relational_predicates.py) · [候选清单](../models/v15_relational_predicate_fusion_zh.json)

按固定原口径，v0.14 为 1080/1152、v0.15 为 1041/1152、累积修复至 v0.15.10 为 1080/1152。本阶段两族各由 0/36 到 36/36，合成为 1152/1152。固定复杂为 26/43、锚点 43/43、组合 16/16、多作用域 10/10。复杂硬关系一项遗漏，误提为零。旧 v0.15.10 在 1,306 条回读中的规范回执逐字节相同，SHA-256 为 `aa8f51878ece2c53f83a22c01b5a84200246342895b1a304941120734e83a965`。 [固定评分和回放](../scripts/diagnose_cg02_relational_predicates.py)

四个预先登记的作者表达族共 24 条，从 14/24 到 24/24，十一条正例由 1/11 到 11/11。带独立前置条件的偏好保留该条件，在“更称心”中避免把“称”识别成发言；对真正的转述仍保留来源资格。量值“半”和人员量词的原字词保留。更正前、全文否定、撤销、待核实、问题和修改对象歧义均有控制。原评分样本和已有权重保持，独立表达族用于作者对照。 [作者对照](../data/cg02_relational_predicates.tsv) · [范围回归](../tests/test_decision_language_v12.py)

认证 API 和禁网 CLI 能回读相同的偏好、条件和后置更正锚点。候选权限保持 `NONE`。接续输入偏好后，已明确确认的预算上限仍按 250 元复算，结果为通过、拒绝。后置更正目前能定位原文中的被更正属性，跨轮旧记录选择、确认与重算仍待在宿主验证。双入口回执 SHA-256 为 `eea77e8be11982e0b971d1217fa2768ad3704c0ced4a8f26927d76f64caa1eb2`。固定宿主仍为修订 1/10、量值单位 12/23、硬义务 22/27、未确认筛查 0/64。 [双入口验证](../scripts/diagnose_cg02_relational_predicates.py)

共享非独立回归通过 1,983 项和 11 项子测试。作者与固定集复跑一次的 Linux CPU 用时 2.896 秒，墙钟 2.902 秒，峰值 RSS 67,916 KiB。固定合成单轮中位数为 1.953 ms，P95 为 3.168 ms。候选与清单共 1,570,805 字节。独立验收、真实使用效果和 Apple 真机为 NOT_RUN。无新增费用。

```bash
cd platform/future_model
PYTHONPATH=src:scripts python scripts/diagnose_cg02_relational_predicates.py models/v15_relational_predicate_fusion_zh.json c538ca9de573345578902f92f2ba4836ff6c369e4f94b25af478b10b825c8756 --fixed --native
```
