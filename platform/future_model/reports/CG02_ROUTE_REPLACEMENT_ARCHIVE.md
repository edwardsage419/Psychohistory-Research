# CG02 · 路线替换证据的签名冷恢复

2026-12-02 UTC，开发基线 `2d236243eda2489b01a974b983bea212d9d2cd5b`。原 1.6.0 导出可恢复有效路线原文，15 分钟原草案和替换关系只留在本地完整分析。备份 1.11.0 为有双来源证明的路线替换保存独立审计。两条证明保留各自来源修订、原文范围和哈希，旧草案状态为 `OBSOLETE`，确认时间为空。替换关系、目的地、时段、全方案范围和精确分钟数均在保存及恢复时校验。 [记录与验签](../src/psychohistory/decision_records.py) · [原文复核](../src/psychohistory/decision_route_scope.py)

认证 API 和禁网 CLI 分别从原样对话、确认和授权保存走到签名导出及冷恢复。恢复预览未创建内容库，首次确认写入一条决策，重复恢复写入零条。两条来源及 12 分钟有效上限在双入口一致，规范回执 SHA-256 为 `a0f855591cb4a19821a75957d36513e3e675d505ce521ac402ea9a820e4d6ac1`。派生分析恢复状态为 `RECOMPUTE_REQUIRED`，只读证据权限为 `NONE`。旧的 15 分钟 ID 查询无有效依据。 [双入口复算](../scripts/verify_cg02_route_replacement_archive.py)

作者回归拒绝了签名有效但与旧原文分钟数冲突的快照。后续改为 10 分钟并保存后，原 12 分钟仍可作为已替代历史核对，旧签名备份失效。同一保存记录中的审计状态反映保存时点。之后单独撤回保存的路线依据，精确来源查询返回 `WITHDRAWN`，回执仍供历史核对。此前保存而缺少两条签名原文证明的数据继续沿用原格式。既有 1.10.0 月份归档双入口回执逐字节一致，SHA-256 为 `5e7db5a32eee2d535b01cacf5af8d14a0f8b6a45e50b0c02ed86aab4f60b11b3`。 [生命周期回归](../tests/test_decision_route_scope_review.py) · [月份归档回放](../scripts/verify_cg02_calendar_archive.py)

固定公开宿主的 64 轮得分记录及汇总逐项一致，修订 1/10、量值单位 12/23、硬义务 22/27、未经确认筛查 0/64。固定模型合成保持 1,152/1,152。独立验收、真实使用和 Apple 真机为 NOT_RUN。新增费用为零。

共享非独立回归通过 2,012 项和 11 项子测试，另有既有 Starlette 弃用提示。一次 Linux 双入口从对话至冷恢复完整回放墙钟 6.171 秒，父进程和子进程合计 CPU 6.994 秒，最大单进程峰值 RSS 79,696 KiB。

接续按固定公开义务原文比较因果后件、可用资源上限与明确撤回。描述性因果候选、可用量和用户底线各按原来源及适用期核对，再通过数学入口复算具备资格的数值。路线双来源的统一待核对账本也保留为后续候选。

```bash
cd platform/future_model
PYTHONPATH=src:scripts python scripts/verify_cg02_route_replacement_archive.py models/v15_relational_predicate_fusion_zh.json c538ca9de573345578902f92f2ba4836ff6c369e4f94b25af478b10b825c8756
```
