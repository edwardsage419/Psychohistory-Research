# CG02 · 多笔实收的独立来源核对

2026-12-03 UTC，开发基线 `e028bd05487de091b657afc0788632547716c048`。当一轮内有多个显式资金规则时，复用原判定器确认语句覆盖范围，以付款名称和付款种类匹配截止日期，以资金名称匹配实际到账。分句排序和书名号样式可变。重复到账日期、同一现金来源被多条规则竞争、或缺少对应的付款截止日期，都会暂停受影响的组。资料完整且身份独立的其他组仍可核对。 [来源匹配](../src/psychohistory/decision_consequences.py)

当前来源及相邻历史依旧受会话实例、权限代数、修订顺序、原文摘要和 Unicode 偏移口径约束。两项均能从当轮原文复算时，之前的同名到账或付款声明仍需澄清，因此只暂停冲突组。试算、转述和文档限定在相邻原文中继续有效。条件或资料失去资格时，候选不会从其他组借用来源。 [会话核对](../src/psychohistory/decision_conversation.py) [反例](../tests/test_decision_dated_funding.py)

当前版本通过 `semantic.funding_timing_candidates` 回读独立候选，沿用 `evaluate_funding_consequence` 核对日期和账本。回执依赖当前会话修订，权限为 `NONE`。既有单笔 `funding_timing` 回读继续沿用。双入口案例中，两笔同日到账分别落在含当天的期限内及不含当天的期限外。互换账本事件得出 `RECEIPT_SOURCE_MISMATCH`。把第一笔实收由 60 元更正为 50 元后，仅其到账凭据摘要改变，两笔日期结果和第二笔凭据不变。进入重新核对的新用户轮后，两项旧候选均无法使用。 [双入口复算](../scripts/verify_cg02_funding_schedule.py)

认证 API 与断网 CLI 回执一致，SHA-256 为 `542188375b7ca14b4bf20e5593b49f59369b3a2ff76d3ca45ee654ae29af7e81`。已有共享到账签名历史的回执仍为 `1d487ca4861e835aca0145ae5d956d8009ef582692af5422194bee715713ddb2`。固定宿主 64 轮和汇总逐项相同，修订链接 4/10、数量单位 12/23、硬义务 26/27、未经核对筛查 0/64。Linux 双入口复算用时 8.956 秒，CPU 4.971 秒，单进程最大 RSS 80,080 KiB。141 项定向用例、2746 项非留出回归和 11 项子测试通过。独立验收、真实使用和 Apple 真机为 `NOT_RUN`。新增费用为零。

当前候选需要同一用户轮内分别提供规则、日期与实收记录。本阶段产生只读的来源和日期回执。接续在联合排程中核对每笔资金对所属任务、独立备选、净预算与分项目标的影响。

```bash
cd platform/future_model
PYTHONPATH=src:scripts python scripts/verify_cg02_funding_schedule.py \
  models/v15_documentary_source_fusion_zh.json \
  6a013ccafa82de896f0c97d54f575f1bb36a9b92f5021b6ca50f85c21350a494 --groups
```
