# 窗口任务的前置关系、到账时点与修订续算

日期 2026-11-29。固定基线 [b669944e](https://github.com/edwardsage419/Psychohistory-Research/commit/b669944e242bc1aab283058fa94781feb949ac17)。v3.2 与同步规程的 Git blob 分别为 `7cee2ec8e740ef3b89c0b5d4b2fc7336fac19b85` 和 `26c4d946e48f01858fb8e8c2cb06e4f7ba91bf05`。关联的 #61、#63 和 #66 均处于草稿状态。唯一近期交接未定位。试验数据为本文自构整数夹具，无第三方数据或附加许可。

此前的[窗口占用研究](2026-11-29-window-occupancy-commitment-schedule.md)使用固定工期和静态预算。[联合资源前沿](2026-11-29-joint-resource-goal-frontier.md)使用工期总额，不安排具体时段。[延迟资源释放](2026-11-28-delayed-resource-release-and-conditional-prefix.md)采用投入触发到账。这里核查可选工期、外生到账、前置关系和固定占用同时存在时的可行性，以及结构修订对续算的影响。

## 模型和压缩

五个离散时段，单一执行者，三个可选任务。每个任务有半开窗口 `[release, deadline)`，可选一个连续执行方式。每个方式指定正整数工期与非负整数成本。某个任务获选时，它的所有前置任务必须在其开始前完成，允许前置任务在同一边界结束。固定占用来自已确认的日程。每个任务完成后提供一个不同目标位。已知外生流入在各时段开头到账，此后支付该时段启动任务的成本。资金下限为零。整数是合成计量单位。输入若未经资格核验，包括未知到账和未知承诺，不能用零值代替。

在自由决策时点 `t`，状态记录完成任务集合 `S`、累计支出与见证。跳过一个时段或安排一个合法任务，后者直接移动到完成时点。所有前置任务均在开始时检查。流入既定且与动作无关，同一 `(t,S)` 的已支出更少者在每个后续时点的现金不少于另一状态。二者能尝试的任务、日历与目标相同，任一共同后缀也产生同样的额外支出，因此保留最小支出见证即可。理论层数为 `H+1`，每层最多 `2^n` 个集合。该论证要求方式不会改变后续资源、前置资格或目标。并行任务和付款退款等扩展需要重新证明状态充分性。

参考算法独立枚举每任务跳过或选择起点与方式，按时间集合验证窗口、冲突与前置关系。逐时段累计支出与流入之差，取历时最大缺口与零的较大值，得到该完整见证的最低期初现金。再按已完成集合取最小门槛。各候选结果的见证重新执行同一约束检查。

## 修订续算

对固定候选输入，保留所有起点严格早于截断时段的转移所留下的各层状态，包含早起晚结束、落在截断之后的待处理终点。若这些早期转移在新模型上完全相同，则从截断处继续会得到与全量重算相同的各层。对单项修订，安全截断的保守下界如下。

- 翻转时段 `u` 的固定占用时，用 `max(0, u - 最长工期 + 1)`。从 `u` 才重算可能保留跨越它的旧任务。
- 变更某任务的前置边时，从该任务最早开始时段重算。
- 变更时段 `u` 的固定到账时，从 `u` 重算。此前开始的任务已支付，当时的资格不依赖之后到账。

若同时修订多个条件，只有在各自下界仍覆盖所有转移变化时才可取最早边界。超出已核验依赖范围时，全量重算。续算保留内部计算，结果仍需绑定新输入、证据版本和授权。本文未实现缓存持久化或原生发布。

## 复算

在仓库根目录运行标准库脚本。

```sh
python3 research/decision_hub/2026-11-29-precedence-and-cash-schedule.py
```

上一轮研究从固定 Git blob 提取原有 JavaScript 复跑。2,048 个模型、86,016 次分类、36,986 个可行见证、12,038 次总可用时长误放行、12,794 次忽略固定占用误放行均与原报告一致。该复跑沿用原夹具和原作者代码。

本轮分类、见证及两个单因素负对照结果见下表。去掉前置关系时保留原到账顺序，提前计入到账时保留原前置关系。

| 指标 | 实测 |
|---|---:|
| 合成模型 | 7,776 |
| 期初现金配置 | 54,432 |
| 目标与预算查询 | 381,024 |
| 与穷举一致 | 381,024 |
| 可行查询 | 218,868 |
| 逐条核验的前沿见证 | 221,874 |
| 去掉前置关系误放行 | 67,708 |
| 提前计入到账误放行 | 9,506 |

前置反例中，两个任务都必须选用免费两时段方式，但只有三个共用时段。第二个任务单独可放入窗内，依赖第一个任务时无法完成。到账反例中，两个任务共用 `[0,3)`，且至少一个任务要用成本为 2 的单时段方式。期初现金为零，前 3 槽只收到 1，因此不可行。若把时段 4 的 2 提前入账则会误放行。

修订对照以候选算子全量重算为基准。每次逐项核对最终任务集合、累计支出、确定性见证，并重新验证见证合法性。

| 修订 | 与全量重算一致 | 重验见证 | 直接使用旧前沿所得集合或支出不一致 |
|---|---:|---:|---:|
| 翻转固定占用 | 6,804 / 6,804 | 24,835 | 4,118 |
| 翻转一条前置边 | 6,804 / 6,804 | 28,653 | 5,730 |
| 增加一笔定时到账 | 6,804 / 6,804 | 31,051 | 1,847 |

把变动的占用时段直接当作截断点，6,804 次中有 1,449 次得到错误的完成集合或支出。实际实现按修订重新生成可复用前缀来模拟缓存边界。本结果没有测量缓存提速，修订对照也没有重新运行另一个独立调度器。研究仅比较单项修订，安全性理由依赖前述转移条件。

## 固定候选资源模块实跑

PR #66 候选固定为 `1921d8236a53c58ec5133a7ccb4fcad0f2c4c42a`。以下六个模块由 GitHub 按提交读取至临时目录，逐一用 `git hash-object` 核对。运行环境为 Python 3.12.14、Pydantic 2.13.4。

| 模块 | Git blob |
|---|---|
| decision_resources.py | `90792c2aa4bcdd03c82650f3779e40693b31e2e9` |
| decision_state.py | `0840855431fbc88fe212785584277aa01be74d93` |
| decision_feasibility.py | `6181d6c578c7ef251e9708d0ffcf65e95d35f88f` |
| decision_registry.py | `b833a6d45d944f2f1b885ab1a409df28c390c233` |
| plugins.py | `1777a1c4d5d32fac69df94f132fcc5a457fc231b` |
| contracts.py | `143b3d588258bac3f081c593b2ebf6ea8bdcee0a` |

调用 `evaluate_joint_resources` 时给定两个已确认的方案，其中一个明天开始并结束，剩余工作 60 分钟，支付 2 元明天到期。今天期初现金额为 0，储备下限为 0，明天有预估收入 2 元，两个日期各有 60 分钟日容量。拆分任务返回时间 `FEASIBLE`，且见证分配明天 60 分钟。联合现金返回 `INFEASIBLE`、差额 `-2.00`，预估收入被列明且没有入账。时间输入改为连续执行后，时间结果为 `UNKNOWN / TASK_DIVISIBILITY_UNSUPPORTED`。

额外任务字段 `prerequisite_ids`、`execution_modes`、`start_cash` 以及现金事件字段 `time` 均被输入模型以 `extra_forbidden` 拒绝。源码确认 `ResourceTask` 可表达身份和日级窗口，`CashObligation` 可表达金额和日级到期，但联合现金与时间分别判断。未支持的任务关系仍需宿主保留为待核义务。此处是实际资源模块探测，未运行对应的认证 API、CLI 或自然语言入口，也未发现该模块将现金预测记成实际入账。

下列核心复算使用上述固定候选目录作为 PYTHONPATH。检查额外字段时可用 `ResourceTask.model_validate`、`CashEvent.model_validate` 和同一日期数据。

```python
from datetime import date
from psychohistory.decision_resources import (
    JointResourceInput, ResourceState, evaluate_joint_resources,
)

today, tomorrow = date(2026, 11, 29), date(2026, 11, 30)
task = dict(id="job", label="Job", total_minutes=60, completed_minutes=0,
            release=tomorrow, deadline=tomorrow, mode="splittable")
data = dict(
    as_of=today, reserve="0",
    cash=dict(currency="CNY", opening_balance="0", balance_includes_through=today,
              events=[dict(id="forecast", kind="estimated_income", amount="2",
                           date=tomorrow, source="synthetic")]),
    capacity=[dict(date=day, minutes=60) for day in (today, tomorrow)],
    options=[dict(option_id="a", future_cost="2", tasks=[task]),
             dict(option_id="b", future_cost="0", tasks=[])],
)
request = JointResourceInput(confirmed=True, option_ids=["a", "b"], cash_allocations={
    "a": [dict(id="fee", amount="2", due=tomorrow)], "b": [],
})
result = evaluate_joint_resources(ResourceState.model_validate(data), request, current_date=today)
assert result["time"]["schedule"] == [{"date": tomorrow.isoformat(), "task_id": "job", "minutes": 60}]
assert result["cash"]["status"] == "INFEASIBLE" and result["cash"]["margin"] == "-2.00"
assert len(result["cash"]["estimates"]) == 1 and not result["cash"]["applied_event_ids"]
task["mode"] = "continuous"
result = evaluate_joint_resources(ResourceState.model_validate(data), request, current_date=today)
assert result["time"] == {"status": "UNKNOWN", "reason": "TASK_DIVISIBILITY_UNSUPPORTED"}
```

## 证据等级

公开、作者构造的开发夹具及草稿候选模块行为。产品采用、独立留出、真实使用效果、设备性能和端到端测试均未执行。下一项核对行动触发的延迟到账是否要求保留待入账队列，并与已有[延迟资源释放研究](2026-11-28-delayed-resource-release-and-conditional-prefix.md)去重。
