# CR04 · S03 条件性取消的原文对照

2026-11-30 UTC。基线 `aff428ebbb78567632b81bd2fab4d91ded9e0353`，固定 v0.15 模型。公开 S03 首轮提出周三去图书馆复习或周五参加答疑，下一轮说“如果周五需要加班，周五答疑就取消”。当前引擎保留条件及后件原文，条件和后件均为 `UNKNOWN`，原因为 `UNSUPPORTED_EXPRESSION`。没有登记方案，也没有发布分析。 [固定公开修订回放](CR04_FIXED_REVISIONS_REPLAY.md)

| 核对项 | 原文 | 字符跨度 |
| --- | --- | --- |
| 先前行动 | 周五参加答疑 | 第一轮 `[20, 26)` |
| 触发条件 | 如果周五需要加班 | 第二轮 `[0, 8)` |
| 条件后件 | 周五答疑就取消 | 第二轮 `[9, 16)` |

首个同星期及同名词面匹配能找回公开行动，但也给 24 个反例中的 18 个分配了绑定。限定原文、主体、语气、条件、活动身份及后续改动的读取规则找回公开行动与 6 个正对照，24 个反例均暂缓。对照覆盖同日活动歧义、不同时段、后来撤回、转述、疑问、例子和条件嵌套。所有回执均没有发布分析。

读回保留先前行动和当前原文，触发条件状态为 `UNKNOWN`，具体日期为空，`authority` 为 `NONE`。将来要影响行动状态，需要核对具体场次及适用日期，并取得该日期是否需加班的已核对依据。仅复述条件不能证实条件成立。此轮候选仅支持受限的答疑语句，原生入口的行为保留。研发两次输出的 SHA-256 为 `78161dfdba62e7df91620c304f5f43fae674d500a4c173681a202c4004c81274`，新增费用为零。 [复算脚本](../scripts/diagnose_cr04_conditional_cancellation.py)

历史探针的复算版本为 `2715b14778fa676f6186558d5315c998067eacc3`。 [后续来源读回](CR04_CONDITIONAL_CANCELLATION_RUNTIME.md)

```bash
cd platform/future_model
PYTHONPATH=src:scripts python scripts/diagnose_cr04_conditional_cancellation.py
```
