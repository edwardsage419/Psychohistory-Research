# PF32 研究接口和权限合约

状态：公开研究候选，非生产接口。单一权威 owner 授权 journal、generation、basis_hash、portfolio_hash 及保存目标版本与报告头共同约束证据。旧审阅或时钟变动失效；普通读视图不写入，accept 在已有锁和事务中重建并比对精确候选。所有输入仍来自确认记录，不读取银行或外部日历。

| 操作 | 前置条件 | 结果 |
| --- | --- | --- |
| goal_action_draft | 授权目标、可新试算当前阶段、最新一致报告资源 | 只读来源和窗口、任务、账户候选 |
| goal_action_review | draft hash、完整任务映射、独立新增且尚未执行确认；现有精确账户/时间/依赖求解成功 | 审阅，不预留；失败有明确状态 |
| goal_action_accept | exact challenge/digest/action、同一资源及计划快照、当前时间、事务后检查 | 同事务源锚+本地预留；无实际余额或计划改写 |
| goal_action_status | 所属目标及存储完整性 | 原预测、持有、未排/部分、终止和本人实际报告 |
| goal_action_cancel_review / cancel_accept | 尚未使用、无矛盾已完成报告，旧取消合同及单独确认 | 释放本地预留，原来源保留，不反向支付 |
| goal_action_settlement_draft / review / advance_accept | 活跃选定事项、当前报告时间格、显式完整观测窗口、唯一经济事件与全账户实际余额、原核销合同 | 本人实际报告及剩余承诺，保持历史 |
| replan_review / replan_accept | 当前资源一致、明确允许重排范围、旧任务依赖和允许窗口 | 同任务剩余排程，金额和已发生事实不重写 |
| goal_action_feedback_draft / review / accept | 当前目标版本、实际完成来源、完整累计完成范围、确认 | Goal report 来源收据，未知成果 value=null；不改账本 |
| live_reconciliation | 无关联活跃事项或不明停止；所有实际已完成事项都有有效累计确认 | 新条件计划；原始计划和实际报告保留 |

类型源标记 GOAL_CURRENT_STAGE32；旧 journal records 兼容槽保存单个不可变 source（字段名 forecast 仅为继承的 hash 验证兼容），session 为 TYPED_SOURCE_ONLY，非伪造原生会话。source id 命名 goal-action32:，统一任务 gt32:，从目标记录和计划任务稳定派生；portfolio bundle gb32:。来源包含计划 revision/digest、报告头、当前 stage hash、原文 source hash、账户与事件映射、任务/依赖、真实报告快照和问题 hash；保存 bundle snapshot digest，恢复时检查。旧 native select/feedback 和二次普通 admission 拒绝保留命名空间。生产迁移须专门设计 typed source record，不直接保留旧字段名或假设无历史命名冲突。

重复真实事项可能由不同标签/目标编号表达，当前仅稳定任务id与重复明确标签防护，范围确认仍重要。绑定的来源一经创建需持续维护引用完整性。普通 goal_delete 暂停；未来必须有授权脱敏/删除与审计、备份残留处理、保留约束及证据降级，不能让资源持有失去来源。允许释放未用承诺后以新来源重新审阅，不自动还原已终止任务。目标报告撤回保留实际来源；需要补正前，已实际完成任务不再排程。

账本保守余额不是目标价值；过滤未到账、已付、预留及外部承诺、月度上限、账户账面和连续时段；以继承的PF15–22求解和postcheck为准。预计未来、跨月、未知账户及非15分钟粒度不自动放行。基线版本仍PARTIAL。
