# CR12 · 冒号时刻候选冻结

候选冻结为 `a2f13c26c49ac05bda77dbea1e4b57a4c1960803`。核对时远端 main 为 `b669944e242bc1aab283058fa94781feb949ac17`，原 v0.15 参照为 Draft #70 的 `cea84bca34ef4c2271a4159b27b8689f678960dc`。相对上一冻结 `1df7d930b805e1b93728dd2d381a7c14be052659`，仅下表两份运行源码变化，模型、Web 源码及 Apple 资源保持同一 Git 树内容。 [上一冻结](CR12_CLOCK_ATTRIBUTION_FREEZE.md) · [模型与复算入口](CR12_CONTINUOUS_CANDIDATE.md)

| 源码 | 冻结 Git blob |
| --- | --- |
| `src/psychohistory/decision_language.py` | `58513f6cd586c38650437abc24dcfc7a3c800ca1` |
| `src/psychohistory/decision_continuity.py` | `5c372091412a7d2c0e5fb496a0193a1600b9d061` |

候选支持带局部证据的半角、全角和混排冒号时刻。截止时刻保留原文锚点和比较方向，已知时刻内部的冒号与选项标签分隔符可区分。混合格式范围能保留部分双端点。范围关系仍是离线实验，跨分句转述有一处误接收。 [时刻接入](CR02_COLON_CLOCK_CANDIDATES.md) · [标签边界](CR02_CLOCK_LABEL_BOUNDARY.md) · [范围实验](CR02_CLOCK_RANGE_SCOPE.md)

固定公开开发评分覆盖 32 个情节、64 轮、167 项标注。语料身份、汇总、确认结果和原文锚点与原回执一致，公开修订链仍为 0/10。 [公开参照](v15_fixed_public.json)

Python 开发回归通过 1010 项和 11 个子测试，排除两份独立保管入口，有一条既有 Starlette 弃用提示。认证 API 与禁用网络套接字的 CLI 结果一致，三日排程回执逐字节一致。Web 构建与 4 项协议测试、Chromium 156.0.8078.79 的阶段略过与审计回读、内置离线 JS 的一致性与 3 项测试均通过。

Apple 真机、独立验收及正式准入仍待各自验证。本轮无新增费用、训练或独立留出访问。
