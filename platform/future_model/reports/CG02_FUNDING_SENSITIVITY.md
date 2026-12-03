# CG02 · 联合排程的精确到账阈值

2026-12-03 UTC，开发基线 `ae5de0203d849fca8b77fa676fd3ab55ba66b72a`。认证 API `/api/v9/decisions/funding_schedule_sensitivity` 和离线 CLI `funding_schedule_sensitivity` 可读取当前已核对排程，复验到账原文、有效日期和账本记录，再分别计算实况、零到账和使计划可行的最小正到账金额。两个求解器都用同一排程约束求最低成本。返回结果保留会话版本、资金来源及依赖摘要，权限为 `NONE`。 [金额模型](../src/psychohistory/decision_funding_sensitivity.py) [版本化入口](../src/psychohistory/decision_conversation_api.py)

当前适用范围是同一笔已入账实收，日期、已承诺付款、备用金、已反映付款及排程约束保持固定。扣除这笔已计入的到账后，以剩余净预算和最低排程成本求正到账临界值。零到账重算时，原关联任务及其依赖任务不可排入，独立备选仍可参与。原到账过晚时，增加金额也无法改变原付款期限。有多个关联活动时，现金只加一次。所有金额按所选货币最小单位用整数计算，接口中的阈值与净预算用十进制字符串传输。查询只读，原账本、会话版本和签名记录不变。

| 作者核对 | 结果 |
| --- | --- |
| 期初 30 元、备用金 10 元、其他付款承诺 10 元、最低排程成本 60 元 | 零到账净预算 10 元，最小正到账 50 元 |
| 真实更正到账 49.99 元、再更正为 50 元 | 前者短缺 1 分，后者可行，阈值两次相同 |
| 到账逾期且排程没有独立备选 | 金额变化无法恢复可行性 |
| 到账逾期，另有 9 元独立备选 | 零到账仍可执行独立备选 |
| 无到账净预算为 −80 元、排程成本 60 元 | 最小正到账 140 元 |
| 账本净额可精确表示而实收不能换算成所选最小货币单位 | `UNKNOWN` |
| 8 位小数的大额余额和单笔现金金额上限 | 精确保留 20 位整数阈值，超出现有合同上限时无阈值 |

认证 API 与断网 CLI 对金额更正、来源暂停和方案保留的回执一致，SHA-256 `93b2c31dd43307d75a5c767d8f94c335ceed35d8a2369f74d6cb7d9ebe443093`。共享到账签名归档回执仍为 `1d487ca4861e835aca0145ae5d956d8009ef582692af5422194bee715713ddb2`。Linux 双入口复算用时 3.236 秒，CPU 3.209 秒，单进程最大 RSS 79,648 KiB。未新增权重。 [双入口复算](../scripts/verify_cg02_funding_tracking.py) [作者回归](../tests/test_decision_funding_schedule.py)

固定宿主全部 64 轮和汇总逐项一致。跨轮修订 4/10，数值单位 12/23，硬义务 26/27，未经核对筛查 0/64。语义候选沿用 v0.15.20。7 项定向测试、2671 项非留出回归和 11 项子测试通过。独立验收、真实使用、Apple 真机为 `NOT_RUN`。新增费用为零。

```bash
cd platform/future_model
PYTHONPATH=src:scripts python scripts/verify_cg02_funding_tracking.py \
  models/v15_preference_constituents_fusion_zh.json \
  5ca2806ba903a683dbf04a58fd6d9cf8f2d3cc1e68e22348709f8a9d236ae695 --sensitivity
```
