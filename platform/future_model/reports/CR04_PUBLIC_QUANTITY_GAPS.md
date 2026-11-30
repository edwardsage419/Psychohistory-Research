# CR04 · 固定公开数量与硬义务的剩余缺口

2026-11-30 UTC。基线 `83d285d18c2dd95de0f6860cf39752cef6e91089`，使用同一公开语料、v0.15 模型及固定评分器。当前原生回放找到 25/28 个数值以及 10/23 个同时匹配单位的数值。 [固定评分基线](CR04_FUSION_CHECKPOINT.md)

| 缺口 | 数量 | 回放所得 |
| --- | ---: | --- |
| 有数值，缺少可核对币种 | 11 | 涉及房租停车、课程费用、装修和转述奖金。原文没有数字的币种标识。转述奖金还需要核对来源及可信范围 |
| 有数值及计量单位，周期未绑定 | 2 | L02.2 为明确否定的“一年最多一次”，L15.1 为起点待核对的“四周最多十小时” |
| 标注为零，原文为逻辑表达 | 3 | 夜班拒绝、一次都不能有和提前完成无奖励，需要保持语义、条件或角色 |
| 硬义务锚点缺口 | 8 | 2 条修订，2 条条件性硬要求，2 条条件后果，另有夜班拒绝及十天休假。S10 已可专门核对解除，S13 已有阶段缩窄候选，原公开评分口径继续分别记录 |

在受限的来源对照中，L15 将“四周”与“十小时”绑定，保留起点未知。L02 将“一年”与“一次”绑定为被否定的旧上限，独立保留后句的当前主张。3 个新增正对照找回精确周期跨度，15 个其余对照不添加作者候选，包括原生已经可以识别的未来、滚动、重复和日历周期，以及转述、问句、分支和歧义。作者候选的 `authority` 为 `NONE`，本轮所有回放均无分析发布。 [来源对照脚本](../scripts/diagnose_cr04_public_quantity_gaps.py)

两次复算逐字节一致，SHA-256 为 `3e65ebcd6507f3c623ac60d3bf03fc3ce152c6af1c6ee8fa757f250ee03e06d2`。运行时及固定评分器尚未接入这一周期补充。当前证据仅来自公开和合成开发样例，新增费用为零。

历史探针的复算版本为 `9d393276167bc8b6788dfa574278e4953b61929a`。 [后续周期读回](CR04_COUNTED_WINDOW_RUNTIME.md)

```bash
cd platform/future_model
export PYTHONPATH=src:scripts
python scripts/evaluate_v07_public.py --prefix /api/v9/decisions --label cr04-public-review --output /tmp/cr04-public-detail.json
python scripts/diagnose_cr04_public_quantity_gaps.py /tmp/cr04-public-detail.json
```
