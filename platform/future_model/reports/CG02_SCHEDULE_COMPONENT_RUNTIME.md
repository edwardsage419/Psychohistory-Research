# CG02 · 账本分量排程与现金变更复算

2026-12-02 UTC。开发基线 `0c70e93a38a8383da185505506ff5d08ba4bcf3a`。结构化排程请求可显式选择 `component_frontier`。现有原生求解继续作为默认选项。选择包含在既有确认摘要中，同时绑定会话、修订、权限世代和当前资源。输出标明实际调用的求解方法。独立分量超过规模上限、由共享时间或前置依赖合并成一个分量、或局部搜索达到上限时，使用原生求解。任意输入的同成本见证顺序仍未证明一致。 [科学对照](CG02_SCHEDULE_COMPONENTS.md) · [排程入口](../src/psychohistory/decision_conversation_api.py)

跟踪会话内的分量表以经核验的时间跨度、任务模式、依赖和相关固定占用为键，最多保存 24 项。余额变更可以复用局部精确结果，每次仍按当前现金边界计算并生成新的依赖摘要。已付款与完成状态投影影响实际求解输入。暂停及撤回后停止发布旧见证。复核发现即使某个分量无法贡献任何必需目标，初版也会构造它的局部表。现按目标集合跳过此类分量，保留其余分量的依赖判断。 [分量求解](../src/psychohistory/decision_schedule_components.py) · [跟踪入口](../src/psychohistory/decision_conversation.py)

认证 API 和禁用套接字的 CLI 在单独的临时目录重放同一虚构计划。两项任务各需人民币 15 元，占用互不相交的第 1 日和第 4 日。可用金额依次为 `100−20=80`、`100−20−70=10`、`100−20−50=30` 元。计划先可行，随后缺 20 元且无见证，更正后恢复成本恰为 30 元的可行见证。三个依赖摘要均不同。未说明付款归属的后续记录暂停跟踪。草案无见证，替换求解器后使用旧确认摘要被拒绝。两种运行入口的标准化回执一致，SHA-256 为 `d07142dc1f4310231b64a3e9c09c177589911b49919b68a9f81559a5503a8b3a`。 [运行复算](../scripts/verify_cg02_component_runtime.py) · [定向测试](../tests/test_v15_tracked_schedule.py)

分量研究使用共享实现重跑 9,450 个查询，6,962 个可行见证通过原生和独立穷举校验。目标过滤后，每个可分解的变化组少读 540 次分量表。在两个 Python 哈希种子下，计数摘要均为 `5473c7bdf1c7711ea982dca7a2d7f51fecdd5e23e593f797df6093ea3b69a52f`。一次 Linux 批次原生臂 3.062 秒、分量臂 1.868 秒，进程峰值 RSS 13,312 KiB，墙钟 5.403 秒。批次含大量同结构的重复查询。复核另观察到，目标相关而超预算的冷请求仍可能花更多时间构造精确表，因此保留原求解为默认。 [穷举对照](../scripts/compare_cg02_schedule_components.py)

单独代码复核覆盖事务内缓存隔离、关联付款变化后暂停、过期摘要拒绝以及跨日续算采用重新投影的时间跨度。联动能力为开发候选，独立验收及 Apple 真机为 NOT_RUN。运行使用本地源码、现有依赖和虚构数据，新增费用为零。

作者全量回归通过 1,631 项测试及 11 个子测试，保留已有 Starlette 依赖提示。

```bash
cd platform/future_model
PYTHONPATH=src:scripts python scripts/compare_cg02_schedule_components.py --output /tmp/cg02-components.json
PYTHONPATH=src:scripts python scripts/verify_cg02_component_runtime.py models/v15_role_fusion_zh.json ec17a273390e5713865313aff8b92f5d05b34f135ebf23fb041c08f8dfc04217
```
