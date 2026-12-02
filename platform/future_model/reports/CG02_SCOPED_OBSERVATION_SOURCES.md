# CG02 · 有范围的观察与原文更正

2026-12-02 UTC，开发基线 `b3fd6710870a2a88d63e15d5f4e74a43497c7308`。沿用账本的 `supersedes` 和 `replaces_proposal` 两条关系。通勤迟到的原值尚未确认时，明确选择当前原文及原观察的候选 ID 和来源修订。宿主重新核对会话、来源文本、相邻关系、公历月、通勤方式及整天数。原观察以 `OBSOLETE` 保存，确认时间为空。新值单独获得 `USER_CONFIRMED`。此前已确认的原值继续沿原入口生成 `SUPERSEDED`。 [原文身份](../src/psychohistory/decision_tardiness.py) · [账本与复算入口](../src/psychohistory/decision_conversation.py)

原文选择需覆盖完整更正。测试发现，初版会在“这条更正作废”“只统计上半月”“不过那是三月份”等后缀之前截断句子。原观察追加“以上是我同事的记录”或者将另一种通勤方式写成指回原观察的假设，也可能错误提供月份和方式。两条确认路径都校验原文外围。明确独立的不同月份或方式记录、另一方式的未知结果和独立硬约束可以共存。不能完整核对时，语义记录仍可供查看，确认入口保持关闭。 [原文边界对照](../tests/test_decision_tardiness_confirmation.py)

认证 API、禁网 CLI 和 Chromium 用原值三天、新值两天完成回放。明确来源资格的路径覆盖骑车和公交、前置月份与方式、短回复、错误来源修订、竞争范围、后续已确认更正和撤回。认证 API 与禁网 CLI 回执文件 SHA-256 为 `f54a957b465b159c52a03be9caaf22a8be1e88093b23f008efa5514dfb9ad82b`。Web 同时显示旧草案未确认和两条原文，键盘选择后焦点回到回复输入。 [双入口](../scripts/verify_cr07_tardiness_confirmation.py) · [浏览器](../scripts/browser_cr07_tardiness.py)

仅含新替代链的签名备份采用扩展格式 1.8.0，包含新旧链的备份沿用相同格式。既有备份仍按其原有格式恢复。冷恢复核对了旧原文、退休状态和链接；已授权回读只提供仍有效的两天及其原文，撤回后为空。交叉复核还覆盖原草案替代后再次更正、旧导出回滚被拒和同一签名重复恢复。 [签名审计](../src/psychohistory/decision_records.py)

固定公开宿主修订仍为 1/10，原评分由纯自然语言回放产生，本轮能力来自明确的来源确认。固定单位 12/23、硬义务锚点 22/27、未确认筛查 0/64。插座原回执已有位置和可用性两个身份维度，对称来源资格还待验证。模型 v0.15.7 的分项保持前次评分。Apple 真机、独立验收及真实使用效果为 NOT_RUN，新增费用为零。 [原评分入口](../scripts/verify_v13_candidate.py)

75 项定向测试、5 项 Web 协议测试和生产构建通过。非留出回归有 1,774 项和 11 项子测试通过。现有调度器进程测试在文件创建与写入之间读取了空 JSON，单独复跑通过。既有 CR12 只读双入口回执与此阶段改动前逐字节相同。 [调度器并发测试](../tests/test_worker_v03.py) · [只读对照](../scripts/verify_cr12_tardiness_history_transport.py)

```bash
cd platform/future_model
model=models/v15_temporal_fusion_zh.json
digest=b058fad853dba31dda8d1a6341ec22290e0d60991396a49f1119a21772e9c017
PYTHONPATH=src:scripts python scripts/verify_cr07_tardiness_confirmation.py "$model" "$digest" --preliminary-replacement
PYTHONPATH=src:scripts python scripts/browser_cr07_tardiness.py "$model" "$digest" --preliminary-replacement
PYTHONPATH=src:scripts python -m pytest -q tests/test_decision_tardiness_confirmation.py tests/test_decision_tardiness_history.py
```
