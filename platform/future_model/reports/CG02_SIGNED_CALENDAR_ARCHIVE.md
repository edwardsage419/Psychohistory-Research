# CG02 · 来源月份的签名保存与冷恢复

2026-12-02 UTC，开发基线 `43feb991645c42e2044a860086f48a0f418b4e94`。原签名恢复会把派生分析置为 `RECOMPUTE_REQUIRED`，此前来源日期只能随派生分析保存。备份 1.10.0 将相对月份证据单独签名保存，记录原文、来源修订、共同 UTC 日期、已解析月份和审核状态。版本依据解析器捕获的月份原文范围，方案名中出现“本月预算”不会触发升级。归档时按原文范围和来源日期重新计算相对月份，并对照同一原文修订中的多个证据。 [备份实现](../src/psychohistory/decision_records.py) · [日期与原文范围验证](../src/psychohistory/decision_calendar_audit.py)

认证 API 从对话、授权保存到导出、恢复、读取使用正常产品路由。禁网 CLI 执行同样的对话，并用已有命令完成授权、导出、恢复和读取。冷启动前移开作者临时 SQLite 内容文件，复核预览不创建数据库，首次确认恢复写入一条决策，重复确认返回零次写入。两端的 5 条证据和 3 条相对月份原文锚点一致，规范回执 SHA-256 为 `5e7db5a32eee2d535b01cacf5af8d14a0f8b6a45e50b0c02ed86aab4f60b11b3`。 [双入口回放](../scripts/verify_cg02_calendar_archive.py)

恢复后的分析状态为 `RECOMPUTE_REQUIRED`，只读来源权限为 `NONE`。从原始月份、300 与 340 元两条预算及 250 与 350 元两条阈值，独立复算得到通过。新增回归核对改写日期、丢失原相对日期、已签名过期备份、撤回后的只读结果及两次恢复。撤回的 2 天保留历史状态，当前读取该记录不给出有效天数。1.5、1.8 和 1.9 仍按原约定读取。早于 1.10、日期只存在于派生分析的试验快照保留原签名，冷恢复能提供的日期证据以其格式为准。 [生命周期回归](../tests/test_decision_tardiness_history.py) · [旧格式对照](../tests/test_decision_tardiness_confirmation.py)

共享非独立回归通过 1,950 项及 11 项子测试。固定公开宿主保持修订 1/10、量值单位 12/23、硬义务 22/27、未确认筛查 0/64。双入口完整回放一次的 Linux 墙钟 10.019 秒，API 父进程 CPU 1.215 秒，父进程和子进程的峰值 RSS 观测均为 79,628 KiB。独立验收、真实使用效果和 Apple 真机为 NOT_RUN。无新增费用。

```bash
cd platform/future_model
PYTHONPATH=src:scripts python scripts/verify_cg02_calendar_archive.py models/v15_civil_time_fusion_zh.json 9417bc84bc41b3ba7f35058d110e187bbb28ff422159da16956a5d44874008e4
```
