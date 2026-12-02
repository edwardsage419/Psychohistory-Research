# CG02 · 路线上限的双来源确认

2026-12-02 UTC，开发基线 `3fdac341df84826453079284a8ad9d570fe785a2`。固定公开 S02 的原始路线和更正已有可核验的原文回执。此前用户须先确认即将被替换的 15 分钟上限。当前入口可在一次操作中核对旧、新两条原文，只确认新上限。旧源记录为 `OBSOLETE`，确认时间为空，新源为 `USER_CONFIRMED`，带原草案链接。既有已确认旧值更正继续通过 `prior_claim_id`；新路径使用精确的旧原文锚点及来源修订。 [服务接口](../src/psychohistory/decision_conversation_api.py) · [证据和筛查](../src/psychohistory/decision_conversation.py)

认证 API 和禁网 CLI 均直接复放原样 S02，只产生一个最终有效上限。另以相同车站和全方案范围核对 11、13 分钟两条实测，12 分钟上限得到通过、拒绝，C028 逐条结果与分数复算一致。双入口规范回执 SHA-256 为 `1e2a88bce542239f3536780d7778eaff0d2a00a49398d1563c9784c72ad4519a`。已确认旧值的原双入口脚本通过，覆盖先前先确认 15 分钟再改 12 分钟的路径。 [原样及筛查复算](../scripts/verify_cg02_route_source_replacement.py) · [已确认路径](../scripts/verify_cr04_route_scope_confirmation.py)

本地 Linux Chromium 核对两条来源展示、新上限按钮、实际请求参数及键盘焦点回到对话输入，回执文件 SHA-256 为 `c8b9a26b4db95f587f4e913edd4c709776ed68145f544c5911f59aa029dfe7f6`。旧源与新源可以在 SQLite 重新打开后一起读回。作者对照继续更正为 10 分钟，两个方案均拒绝，再撤回时 15 分钟仍为原先退役的草案。冷恢复的既有格式保留生效的 12 分钟来源，废弃草案和替换链目前依赖本地完整快照。 [Chromium 复放](../scripts/browser_cg02_route_source_replacement.py) · [生命周期和持久化](../tests/test_decision_route_scope_review.py)

缺少明确确认、裸“对”、伪造旧锚点和过期请求均无法提交。多个目的地、同目的地的两个时段及限定、转述保持待核对。初次实现把同范围已撤回的历史全部当成冲突，现仅阻止活动冲突及已经消费的同一来源。重新陈述相同字面也必须提供新来源修订，原被撤回项不复活。Web 生产构建和 5 项协议测试通过。

固定公共宿主的 64 轮评分记录及汇总与上一阶段一致。原评分在提交前检查主张链接，新增两条主张在明确核对后才写入。固定原指标为修订 1/10、量值单位 12/23、硬义务 22/27、未经确认筛查 0/64；模型合成仍为 1,152/1,152。独立验收、真实使用和 Apple 真机为 NOT_RUN。新增费用为零。

共享非独立回归通过 2,012 项及 11 项子测试，另有既有 Starlette 弃用提示。一次 Linux 双入口完整回放用时 2.256 秒，父进程和子进程合计 CPU 为 3.133 秒，最大单进程峰值 RSS 为 78,444 KiB。候选及清单共 1,570,805 字节。

接续核对签名冷恢复中用途权限、废弃原文及明确替换链的独立保存。优先复用现有版本化源证据校验，覆盖已退役旧值、无重算授权及后续更正，保留旧格式读取。

```bash
cd platform/future_model
export PYTHONPATH=src:scripts
model=models/v15_relational_predicate_fusion_zh.json
digest=c538ca9de573345578902f92f2ba4836ff6c369e4f94b25af478b10b825c8756
python scripts/verify_cg02_route_source_replacement.py "$model" "$digest"
python scripts/browser_cg02_route_source_replacement.py "$model" "$digest"
```
