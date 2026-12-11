# CG03 当前交接 · 2026-12-11

`codex/psychohistory-v0.16-cg03` 从 CG02 检查点 `14875b53d2fa3ad4a690739ee19a84e135e5b1ac` 接续。独立科学准入保持 `NOT_ADMITTED`。

在本候选分支的 `platform/future_model` 运行 `PYTHONPATH=src:scripts python scripts/verify_cg03.py --browser`，复核认证 API、禁网 CLI、Chromium 查询、部分回答、修订和历史保存。随后执行独立验收清单。实体 Apple 设备和独立留出均为 `NOT_RUN`。保持留出在原保管边界内。

[Draft PR #71](https://github.com/edwardsage419/Psychohistory-Research/pull/71) · [运行、契约、资产和风险](CG03_INTEGRATION.md) · [测量与回归](CG03_VERIFICATION.md) · [开发复算数据](CG03_DEV_REPLAY.json) · [可恢复状态](../../../RESEARCH_STATE.json)

下一项可执行的验证是由独立验收方在本分支运行新的原生口语场景，核查「同一结论、不同目标」及「目标不确定但子结果仍可用」两种情况，并独立审查账本资金、跨轮作用域和 Apple 真机的未闭合范围。
