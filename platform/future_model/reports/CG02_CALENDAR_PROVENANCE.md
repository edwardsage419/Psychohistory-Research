# CG02 · 跨月来源日期与历史复算

2026-12-02 UTC，开发基线 `4484dcd2d38a46b7cfad174f2bbf27c52b2b0836`。在作者对照中把服务时钟安排在 11 月 30 日午夜前后。原宿主先按 11 月 30 日读取“上个月迟到”，得到 10 月，随后按 12 月 1 日读取同一轮的“本月预算”，得到 12 月。现在同一轮只取一次服务 UTC 日期。两项原文分别对应 10 月、11 月，来源修订号和日期保留在确认后的证据里。UTC 日期记录只说明宿主解析相对月份的基准，用户所在地时区仍需明确来源。 [日历引用结构](../src/psychohistory/decision_history.py) · [会话和来源](../src/psychohistory/decision_conversation.py)

认证 API 和禁网 CLI 在测试中注入同一午夜边界，完成原记录确认、更正和数学回放。12 月 1 日更正把 10 月骑车迟到天数从 3 改为 2，原记录为 `SUPERSEDED`，两个记录各自保留发言日期。11 月预算 300 与 340 元复算条件为通过，适用状态是 `HISTORICAL_ONLY`，权限是 `NONE`。独立的当前 250 元预算筛查保持通过、拒绝。双入口规范回执 SHA-256 为 `9e9e37e60be92bc9d4d101b2e801e97b1ab778d45a23f2df60a050cb2355a4e3`。 [双入口复算](../scripts/verify_cg02_calendar_provenance.py)

只把已由历史预算解析器完整匹配的句子视为独立来源。问号、引文、前置条件、相邻示例和撤销资格仍会阻止原文进入相应账本。含“不要用于全月”的迟到观察不能借同轮独立预算成为整月证据。授权后的 SQLite 快照能读回原日期、更正日期与旧记录状态。冷恢复对照表明，现有签名备份重建时丢弃了承载新日期的派生分析；保存该字段的签名来源记录是后续检查点。早期证据的 JSON 与原身份可按现有协议读回。 [范围和 SQLite 回归](../tests/test_decision_tardiness_history.py)

固定公开宿主保持修订 1/10、量值单位 12/23、硬义务 22/27、未确认筛查 0/64。共享非独立回归通过 1,947 项和 11 项子测试。双入口回放的一次 Linux 墙钟为 5.046 秒，API 进程 CPU 为 1.715 秒，API 与 CLI 进程峰值 RSS 分别为 78,200 和 78,072 KiB。候选模型沿用 v0.15.10 及其固定分数。独立评估、Apple 真机和真实使用效果为 NOT_RUN，新增费用为零。

```bash
cd platform/future_model
PYTHONPATH=src:scripts python scripts/verify_cg02_calendar_provenance.py models/v15_civil_time_fusion_zh.json 9417bc84bc41b3ba7f35058d110e187bbb28ff422159da16956a5d44874008e4
```
