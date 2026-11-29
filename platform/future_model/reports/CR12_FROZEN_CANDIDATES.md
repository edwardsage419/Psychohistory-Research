# CR12 · 固定候选与独立评价入口

2026-11-29。固定主机为 v0.15 Draft #70 的 `cea84bca34ef4c2271a4159b27b8689f678960dc`。v0.14 原版对应 Draft #69 的 `ac3aa899bed2648f809106fd285c807391becb41`。两者也可在同一 v0.15 主机显式加载，以估计更换解析权重的影响。省略候选配置的宿主对照应单列。原版整体比较应分别检出两个提交，并记录接口和宿主差异。 [v0.15](V15_CANDIDATE.md) · [Draft #69](https://github.com/edwardsage419/Psychohistory-Research/pull/69) · [Draft #70](https://github.com/edwardsage419/Psychohistory-Research/pull/70)

| 资产 | 字节 | SHA-256 |
| --- | ---: | --- |
| `models/v14_structured_zh.json` | 1,042,819 | `d9a8e4853d13cb42840df96687e042425b2547cd64a28748261d8a70529b4d2a` |
| `models/v15_sequence_zh.json` | 526,521 | `d9be4da83b893b1c6a2006bc6bb769c3549c013e2fe3f65fa0f3cdd657141fd5` |
| `models/v15_ud_characters.json.gz` | 1,669,747 | `61d50691a7d9aa11f1c66c1a7bdaa70b95d1ee0bd6e7c38a6e0494e13de0e33b` |

公开评分入口为 `scripts/verify_v13_candidate.py`，blob `816c7fe2493b0ea8d8d16595235585fa439c1a57`。底层固定公开评分器 `scripts/evaluate_v07_public.py` 的 blob 为 `371183ca84187dae71af0d7adf6c8d30c6c3b627`。固定语料 blob 为 `be1cddcc80e78e3df9a35775279c4b4f7f3ae1bb` 和 `05c239f3f3b1f46235fa2464d2945c21c6c08132`。同宿主两臂在 32 情节、64 轮、167 标注上的公开汇总逐字段相同，含数量单位 10/23、硬义务 19/27、修订 0/10 与追问 40/64。合成内部对照仍有优劣互换。 [CR04](CR04_FUSION_CHECKPOINT.md)

验收轨可使用本地 `/api/v9/decisions` 或 `decision-v09`，传入固定候选路径及摘要。以相同原文、交互预算和允许证据比较。分别记录提交、权重、运行入口、原文义务覆盖、硬错误放行及误拒绝、指代和修订绑定、撤回、旧证据失效、跨轮重算、追问数、耗时及资源。对需要同意、读取权限、时点或明确选择的操作使用原生授权步骤。开发侧只保留固定公开结果和作者诊断，独立保管人控制未见数据、比较计划及结果披露。独立评估未执行。

CR11 Linux x86_64 的 `python -S` 句法入口已完成五次同句冷启动，墙钟中位数 0.254 秒，子进程峰值 RSS 68,004 KiB，所有响应的 authority 为 NONE。测量包含 Python 启动和加载 gzip 模型，仅代表单句 Linux 条件。当前环境无 `xcodebuild`，未执行 Apple 原生构建或真机测量。 [入口](../src/psychohistory/decision_syntax_characters.py)
