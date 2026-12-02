# CG02 · 精确时长与数量作用域

2026-12-02 UTC，开发基线 `e0d7d8f0538714592c0632f8f5c7e0297162c4a4`。剩余数量帧的两类缺口可以分别复现。`四公里半封顶` 的原解析在单位后截断了分量。`七十秒` 已识别出数值，但换算成分钟是非终止有理数，旧候选因此缺少依据结构。v0.15.9 在候选层保留完整物理单位、原文“半”、成对比较词和可独立复算的分数端点。分子和分母在 JSON 中用字符串传输，超出浏览器整数精度时仍保留精确值。 [量值表示](../src/psychohistory/decision_quantities.py) · [句法角色](../src/psychohistory/decision_quantity_roles.py) · [候选清单](../models/v15_exact_quantity_fusion_zh.json)

固定原评分保持合成 1080/1152、组合 16/16、多作用域 10/10。原复杂帧由 23/43 提升到 25/43，固定复杂集中的量值锚点由 41/43 到 42/43，硬误提仍为零。仅保留有理数或同时补齐后置边界时，完整帧仍为 23/43，明确数量两侧的比较词及属性分界后才恢复完整帧。还缺一条时点候选，民用钟点与经过的时长继续分别处理。 [固定开发复算](../scripts/diagnose_cg02_exact_quantity_frames.py)

五个新的作者表达族共 20 条，按数量原文、比较词和描述资格核对，由 11/20 到 20/20。可独立复算量值由 1/17 到 17/17。普通名词的“半径”“半程”及附在名词中的边界对照保持，既有作者关系族为 14/28。未核实或示例前后缀、第三方发言及引语可限制新增数值的断言资格。明确后置条件保留原文锚点，独立预算可在同轮继续。 [作者表达族](../data/cg02_exact_quantity_frames.tsv) · [范围回归](../tests/test_decision_language_v12.py)

认证 API 和禁网 CLI 分别回读完整候选及 `七十秒 = 7/6 分钟`，权限为 `NONE`。独立使用已有高级核对入口，以秒作为完整单位复算严格大于 70 秒，69、70、71 秒得到拒绝、拒绝、通过。明确更正阈值到 69 秒后得到拒绝、通过、通过，测量摘要保持，阈值摘要更新。本阶段的开源候选与已核对秒数计算分别调用现有产品入口，有理数原文直接进入可信账本仍待验证。双入口回执 SHA-256 为 `d310944ca4053fa0cff4957c33faddf05287c25b6437aaaffc1d39fb25649710`。 [双入口及独立十进制对照](../scripts/diagnose_cg02_exact_quantity_frames.py)

固定宿主为修订 1/10、量值单位 12/23、硬义务 22/27、未确认筛查 0/64。共享非独立回归通过 1,845 项和 11 项子测试。复算作者诊断和固定集的 Linux 进程峰值 RSS 为 67,664 KiB，CPU 用时 3.367 秒，墙钟用时 3.372 秒。模型沿用原权重，总体积 1,570,804 字节。Apple 真机、独立验收及真实使用效果为 NOT_RUN，新增费用为零。

```bash
cd platform/future_model
PYTHONPATH=src:scripts python scripts/diagnose_cg02_exact_quantity_frames.py models/v15_exact_quantity_fusion_zh.json 49b1424718e9a314b91edbee2b87bf593f97cde48a8352f7286b5501daeeb3c4 --fixed --native
```
