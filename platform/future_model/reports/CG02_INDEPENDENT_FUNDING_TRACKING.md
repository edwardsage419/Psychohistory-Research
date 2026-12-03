# CG02 · 多笔到账的跟踪、修订与恢复

2026-12-03 UTC，开发基线 `45c8918abe44ff7a09ff0845d2a3ddc6b678463c`。跟踪入口与只读排程使用同一组资金选择和任务身份规则。用户先核对全部来源、任务及日历，再提交对应回读摘要。更正任何已绑定的实际交易都会复算全部任务，同时保留其他到账的核对摘要。日期变更、原文更新或来源待核对时暂停跟踪。原任务身份继续约束后续排程，解除关联需明确选定任务。 [当前跟踪](../src/psychohistory/decision_conversation.py) [共享身份与复算](../src/psychohistory/decision_funding_audit.py)

| 阶段 | 实收 | 净预算 | 复算结果 |
| --- | --- | ---: | --- |
| 初次核对 | 60 元和 75 元 | 145 元 | 140 元的独立备选组合可行 |
| 更正第一笔 | 50 元和 75 元 | 135 元 | 短缺 5 元，第二笔凭据摘要不变 |
| 更正第二笔 | 50 元和 85 元 | 145 元 | 原见证再次可行，第一笔凭据摘要不变 |

第二笔实际到账超过付款期限。即使实收金额增加，它所关联的原任务依旧不可排入，见证继续采用独立备选。签名备份 1.15.0 通过 1.2.0 资金回执分别保存三版来源、账本及求解结果。冷恢复重新核对原文摘要、付款身份、到账、净预算和见证。恢复后保留历史，实时跟踪需在当前会话重新核对。测试确认未相关的上一轮便笺未进入备份，混合历史能够保留原共享到账记录。 [签名备份](../src/psychohistory/decision_records.py) [保存核对](../tests/test_decision_funding_schedule.py)

认证 API 与禁网 CLI 的冷恢复回执一致，SHA-256 为 `670f2d735af47dbaf64950b73949862a42a95c00aa89eee65f3a309a76eacfe0`。1.13.0 与 1.14.0 历史回执分别复现 `4f6a52d2da0604e312fa9c859f84955a7ee779d9d74c38ca7f3f7bd7fff8842e` 和 `1d487ca4861e835aca0145ae5d956d8009ef582692af5422194bee715713ddb2`。单笔金额敏感性回执仍为 `93b2c31dd43307d75a5c767d8f94c335ceed35d8a2369f74d6cb7d9ebe443093`。Linux 双入口用时 12.055 秒，CPU 9.823 秒，单进程最大 RSS 82,672 KiB。 [双入口恢复验证](../scripts/verify_cg02_funding_archive.py)

固定宿主 64 轮及汇总逐项一致，修订链接 4/10、数量单位 12/23、硬义务 26/27、未经核对筛查 0/64。152 项定向用例、2757 项非留出回归和 11 项子测试通过。多笔档案现有来源限同一原文轮次。独立验收、真实使用和 Apple 真机为 `NOT_RUN`。新增费用为零。

```bash
cd platform/future_model
PYTHONPATH=src:scripts python scripts/verify_cg02_funding_archive.py \
  models/v15_documentary_source_fusion_zh.json \
  6a013ccafa82de896f0c97d54f575f1bb36a9b92f5021b6ca50f85c21350a494 --independent
```
