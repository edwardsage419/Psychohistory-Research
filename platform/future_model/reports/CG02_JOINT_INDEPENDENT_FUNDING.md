# CG02 · 多笔实收与任务依赖的联合排程

2026-12-03 UTC，开发基线 `5c11663e8ae60a8e675ea06461b667d6b0d4387b`。现有 `ledger_joint_schedule` 可显式传入多项 `funding_dependencies`。每项对应一个当前来源选择、一笔实际现金事件和一组待执行任务。来源、交易及任务别名的重复绑定受阻。快照现金只汇总一次，保留每项到账资格回执及共同净预算。 [共享接口](../src/psychohistory/decision_conversation_api.py) [任务身份检查](../src/psychohistory/decision_conversation.py)

两个求解器先排除已知晚到和未决资金所关联的任务。已有独立见证时即可返回。若第一轮求解无解，第二轮只放宽未决资金，已知晚到的任务及其后继仍不可用。只有放宽后能完成目标时，资金未决才会改变可行性分类。已经包含在期初金额口径中的实收不再次入账。充分核对的晚到账仍会阻断原任务。 [资金、现金与排程](../src/psychohistory/decision_conversation_api.py) [作者用例](../tests/test_decision_funding_schedule.py)

| 双入口案例 | 精确结果 |
| --- | --- |
| 两笔实收分别为 60 元、75 元，第二笔同日到账但截止规则不含当天 | 净预算 145 元，仅原任务组合不可行 |
| 增加能独立完成后一目标的备选 | 支出 140 元，见证包含第一笔资助任务与备选 |
| 查账后将第一笔实收更正为 50 元 | 净预算 135 元，明确短缺 5 元 |
| 一个到账记录仍是估计 | 可用现金不包含估计，能够完成目标的独立备选仍可返回 |

认证 API 与禁网 CLI 完整回执一致，SHA-256 为 `be15fcff0b341501bd540bfa664a57137b8ad734651a6779b4ec6081ba5f7324`。单笔金额敏感性回执 `93b2c31dd43307d75a5c767d8f94c335ceed35d8a2369f74d6cb7d9ebe443093`、多笔来源回执 `542188375b7ca14b4bf20e5593b49f59369b3a2ff76d3ca45ee654ae29af7e81` 和已有共享到账签名回执 `1d487ca4861e835aca0145ae5d956d8009ef582692af5422194bee715713ddb2` 逐字节复现。Linux 并行复算用时 13.008 秒，CPU 5.000 秒，单进程最大 RSS 80,636 KiB。 [双入口复算](../scripts/verify_cg02_funding_schedule.py)

本阶段为只读联合排程，金额修订后用当前版本重算。多笔独立到账的自动跟踪和签名冷恢复待接入。固定宿主 64 轮和汇总逐项相同，修订链接 4/10、数量单位 12/23、硬义务 26/27、未经核对筛查 0/64。149 项定向用例、2754 项非留出回归和 11 项子测试通过。独立验收、真实使用和 Apple 真机为 `NOT_RUN`。新增费用为零。

```bash
cd platform/future_model
PYTHONPATH=src:scripts python scripts/verify_cg02_funding_schedule.py \
  models/v15_documentary_source_fusion_zh.json \
  6a013ccafa82de896f0c97d54f575f1bb36a9b92f5021b6ca50f85c21350a494 --joint-groups
```
