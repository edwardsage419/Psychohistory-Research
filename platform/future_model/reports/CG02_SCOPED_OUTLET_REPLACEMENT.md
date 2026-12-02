# CG02 · 位置与可用性限定的数量更正

2026-12-02 UTC，开发基线 `0989c652669e21a8d4eae6235b7a189eda0279fb`。数量观察沿用账本的原草案替代关系。确认请求绑定两条原文的候选身份及提交修订，并明确选择位置和可用性。家里空插座从 1 更正到 2 时，旧值记录为 `OBSOLETE`，确认时间为空，新值单独获得 `USER_CONFIRMED`。办公室总数由 4 更正到 0 使用同一入口。 [资格与原文](../src/psychohistory/decision_outlet_counts.py) · [确认操作](../src/psychohistory/decision_conversation.py)

有条件的停电数值、只统计一层、转述、练习、未核实及其他原文范围无法通过确认。已有同范围记录的“我家”“可用插座个数”“空余插座数”等写法会阻止创建竞争事实。不同位置和空闲／总数可以独立保留。不能同时确认原文和范围时，现有只读回执仍可查看。明确更正只消解同一原文的泛化更正提示，原厨房义务仍显示为待核对。独立的 250 元预算复算仍给出通过和拒绝。 [别名与范围回归](../tests/test_decision_outlet_counts.py)

认证 API 和禁网 CLI 对两个来源摘要、位置、可用性、旧值状态、新值权限以及撤回后的过期请求给出相同结果。回执 SHA-256 为 `51408cc178dd8a9c48a0986d567a3915f5860f34260b56d9db891b25a7c667f0`。本地 Chromium 展示位置、范围和两条原文，支持键盘确认，完成后焦点回到回复输入。Web 5 项协议和生产构建通过。 [双入口与浏览器](../scripts/verify_cg02_outlet_revision.py)

新作用域的签名备份以 1.9.0 保存原草案和当前值的两份完整来源证明。冷恢复后原草案仍可审计，本地授权回读只返回有效新值，旧的分析按原协议等待复算。混合历史备份保留旧类型，重复恢复为零写入，较早备份不能回滚一次明确撤回。既有命名计数的确认、更正及旧签名备份仍沿用当前入口。 [保存与复原](../src/psychohistory/decision_records.py)

原公开评分只回放原始自然语言，仍为修订 1/10、量值与单位 12/23、硬义务 22/27、未确认筛查 0/64。本阶段增加的是明确的范围与来源选择。原 CR12 的 13 条显式和 54 条只读双入口回执逐字节一致。非留出回归为 1,822 项和 11 项子测试，保留一条既有的 Starlette 弃用警告。厨房共用的可行性还需要各方案的实际占用情况，现有记录只建立位置和空闲数量。Apple 真机、独立验收及真实使用效果为 NOT_RUN，新增费用为零。 [既有冻结对照](CR12_OUTLET_COUNT_FREEZE.md)

```bash
cd platform/future_model
model=models/v15_comparison_fusion_zh.json
digest=a783b36e4c1cfc86f985667f88dd7b20cb9cbc0ecfb4ce742aac8dae5d2b82d4
PYTHONPATH=src:scripts python scripts/verify_cg02_outlet_revision.py "$model" "$digest"
PYTHONPATH=src:scripts python scripts/verify_cg02_outlet_revision.py "$model" "$digest" --browser
```
