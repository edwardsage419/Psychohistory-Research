# CR09 · 排程时刻的说话人归属

使用冻结发布态会话 API 回放 8 个虚构输入。保持“必须十点前开会”不变，比较直接约束、第一人称、转述和引述。另用一条混合输入检查转述之后的第一人称重置。 [实验脚本](../scripts/diagnose_cr09_clock_speakers.py) · [冻结宿主](CR12_CURRENT_FREEZE.md)

- 两个直接约束均得到 ASSERTED 和 VERIFY_BOUND。
- “中介说”、带引号的“主持人说”和会议纪要引文均得到 REPORTED 和 VERIFY_SUBJECT。
- 无引号的“主持人说”和“小林说”均得到 ASSERTED 和 VERIFY_BOUND，产生两条不应视为当前约束的义务。
- 混合输入保留了用户本人要求的十一点限制，也误标了主持人转述的十点限制。八个分支均无账本声明。

帧的转述状态依赖外部角色匹配、候选角色匹配或引述线索。固定角色正则未覆盖“主持人”及开放姓名，引号可独立触发转述。本轮只定位输出层级。后续需比较窄角色扩展与句首说话人识别，并检验第一人称、引述后的主句及非言说用法。 [语义入口](../src/psychohistory/decision_language.py) · [候选角色](../src/psychohistory/decision_cognition.py)

两次输出逐字节一致，61 项相关回归通过。没有运行时改动、训练、费用或独立留出访问。

```bash
cd platform/future_model
PYTHONPATH=src python scripts/diagnose_cr09_clock_speakers.py
```
