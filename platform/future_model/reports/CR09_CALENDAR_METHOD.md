# CR09、CR12 · 固定日历剩余排程候选登记

以专项检查点 `1bb489be1fa06788d4ffc8ce25f1e42ad3290813` 为起点。结构化 `ledger_joint_schedule` 的原生回执现附精确候选键 `calendar_ledger_schedule@1.0.0`，可在同版本的 `/api/v9/decisions/research-candidates` 查询适用域、输入输出、公式、已知失败、复算及准入缺项。结构化固定日历候选有自己的登记，原跟踪排程仍保留原有身份和入口。

两个登记来源已对当前检出核对 Git blob，分别为 `bda1a0b7eb9a4491a94525dd486083c228d44cb1` 和 `8f24f0113a1adb902f132105fdf4851a96d1c084`。许可字段保持 `UNVERIFIED`。登记来源是工程方法依据。真实效果、正式准入及独立评价仍待验证，回执保持 `NOT_ADMITTED` 与 `authority=NONE`。

29 项定向回归通过，三日原生排程回执复算逐字节一致。该候选的开发入口、范围及对照见 [固定日历](CR08_CALENDAR_ANCHOR.md) 和 [独立槽位枚举](CR08_CALENDAR_REPLAY.md)。语言候选的固定模型与公开评分继续沿用 [CR12 参照](CR12_FROZEN_CANDIDATES.md)。未读取独立留出，新增费用为零。
