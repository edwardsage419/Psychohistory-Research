# CG02 · 未确认量值的明确替换

2026-12-02 UTC。开发基线 `0cbca03e90ef7ddae38375cf4a030bcad50ea6a8`。同一原草案和新数值均待核对时，常规确认与短回复保持两条记录待核对。共享确认入口接受明确的 `replace_provisional`，并核对原文、会话实例、权限代次、精确字段、主体及实际修订。提交后的新条目保留已替换的草案 ID，旧声称为 `OBSOLETE` 并保留 `confirmed_at=null`。后续对已确认的新数值更正沿普通替代链处理。 [确认入口与账本](../src/psychohistory/decision_conversation.py) · [证据协议](../src/psychohistory/decision_evidence.py)

两类独立确认互相约束。待核对的适用阶段继续生效于审核流程，数值替换不能解除该阶段待核对状态。较新原值重述、未决数值或多个更正对象停用此前的替换按钮。原样重申明确更正继续引用同一草案，并保存首次提议与最新确认依据的修订号。核对后退休的旧值包括更正前的精确重述。可略过提议并再核对旧草案。 [作者回归与保存回读](../tests/test_decision_language_v12.py)

| 原草案 → 新值 | 方案甲实测 | 方案乙实测 | 新值确认后的筛查 |
| --- | --- | --- | --- |
| 预算 ≤ 500 → ≤ 450 元 | 480 元 | 440 元 | 不通过、通过 |
| 准确率 ≥ 90% → ≥ 92% | 95% | 90% | 通过、不通过 |
| 运输距离 ≤ 1 → ≤ 1.2 米 | 1.1 米 | 1.3 米 | 通过、不通过 |

认证 API 和断网 CLI 回执一致，SHA-256 为 `52a85709daba4807212467b1ca663afdc635db2b6a632eb2c603d12aefc630c2`。明确撤回新值后旧值继续处于退休状态。SQLite 重新打开后可从已授权保存的快照核对两条来源及其状态。Linux Chromium 复验了预算的专用按钮、真实请求及组确认后的筛查。Web 5 项测试及生产构建通过。 [三入口复算](../scripts/verify_cg02_provisional_revisions.py)

非留出回归通过 1,734 项和 11 项子测试，包含缺少账本 ID 的旧结构化入口数据。原评分宿主维持跨轮修订 1/10、量值及单位 12/23、硬义务 22/27、未经确认筛查 0/64。Apple 真机、独立验收及真实使用效果为 NOT_RUN。新增费用为零。

下一项复用原组合评分检查数量与主体、属性和时间边界。单独补齐计量单位及显式“半”能恢复两个正确量值，仍有主体前缀和属性后缀缺口，原组合精确结果维持 10/16。

```bash
cd platform/future_model
npm --prefix web run build
PYTHONPATH=src:scripts python scripts/verify_cg02_provisional_revisions.py models/v15_quantity_tail_fusion_zh.json 75aeb69f4db5ef27803c2ea4f224eb23b7f5fbbd3684827dee3c334ab4ea1473
```
