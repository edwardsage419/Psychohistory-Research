# CR04 · 插座数量只读回执

2026-11-29。将插座数量候选和更正回执接入 v0.9，基于诊断提交 `7116d70392e4142bb731181a964656862ef9bf5e` 及 v0.15 模型。回执保留原文、地点、空闲或总量、数量、单位及来源修订，明确记录未提供的范围字段。候选要求原文有可定位的 `item` 非负整数标量。只有前一条用户发言提供唯一兼容前态，更正语句及其提示符合来源约束时，才生成关联。 [诊断](CR04_OUTLET_COUNT_REVISION.md)

| 双入口结果 | 样例数 |
| --- | ---: |
| 地点和度量均匹配 | 10 |
| 至少一项范围需核对 | 5 |
| 保持无关联 | 39 |

固定公开 S04 的前态「家里只有一个空插座」保留 `家里 / FREE / 1 item`，后续「插座数量刚核实是两个」保留 `2 item`，地点和度量为空。紧邻的「之前那个数字不准」与两个来源修订一并进入 `PRIOR_SCOPE_REVIEW`。同一会话内插入一次结构化确认后，前态仍指向原用户发言的修订。插入另一条用户发言时，回执不会跨轮搜寻旧值。

单独成句的「只有一个空插座」可作前态，带「才」的条件句和跨行条件对照均被排除。后置条件、同句及跨句转述、引号、负的显式旧值和错误旧单位均有反例。四个独立要求对照保留共用厨房、步行限制、附条件的步行限制和插入的预算。15 条关联的确认请求均被拒绝，S04 的旧修订尝试也被拒绝。54 条简短回复「对」均未把插座观察写入开放属性账本。

固定公开评分的语料身份、汇总、确认结果、来源锚点和冷启动动作代理与诊断前一致，10 条公开修订仍无账本链接。原有退款双入口回执与上一冻结逐字节一致。旧插座诊断也逐字节复现，包括显式开放属性入口仍接受 `1.5 item` 的缺口。下一项将为具名插座计数校验标量、整数和单位，并复查连续开放属性及历史记录更正。 [固定评分](v15_fixed_public.json)

## 复放

在 `platform/future_model` 执行以下命令。

```bash
export PYTHONPATH=src:scripts
model=models/v15_sequence_zh.json
digest=d9be4da83b893b1c6a2006bc6bb769c3549c013e2fe3f65fa0f3cdd657141fd5
python scripts/verify_cr12_outlet_count_transport.py "$model" "$digest" > /tmp/cr04-outlet-runtime.json
python scripts/verify_v13_candidate.py --candidate-model "$model" --candidate-sha256 "$digest" --prefix /api/v9/decisions --label cr04-outlet-runtime --output /tmp/cr04-outlet-public.json
python -m pytest -q --ignore=tests/test_independent_pr56_holdout.py --ignore=tests/test_pr57_independent_holdout.py
```

双入口结果一致，重复复放 JSON 的 SHA-256 为 `83c9f4ccbbc6b110d9179ba5407fa3b192ffe722959b153188ae81e8145ecafa`。独立留出集和 Apple 真机未参与本轮验证，模型权重保持原版本，新增费用为零。 [双入口脚本](../scripts/verify_cr12_outlet_count_transport.py)

首次完整回归有一项 `test_measured_cpu_watchdog_uses_process_cpu_and_kills_owned_descendants` 失败。测试看到就绪文件存在后立即读取，读到空 JSON。该测试随后单独复跑通过，测试和工作进程源码均与上次冻结一致。顺序复跑完整开发回归后，1178 项测试和 11 个子测试通过，有一条既有 Starlette 弃用警告。
