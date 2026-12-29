# PF30 消费契约

研究候选；不授权运行现实资金或日程操作。下列方法继承 owner/token、journal generation、hub clock、锁和审计协议，拒绝未知或不匹配输入。会话需 exact revision。

| 方法 | 入参及输出 |
|---|---|
| resource_envelope(o,t) | fresh basis 下 RESOURCE_ENVELOPE_ONLY，否则 RESOURCE_ENVELOPE_BLOCKED/UNKNOWN。packet/hash/generation；报告余额和近期记录仅自述。 |
| live_reconciliation_draft(o,t,record,turns) | 同事务取得 PF29 residual packet 和资源 packet；源文本、报告及目标版本绑定。 |
| live_reconciliation_compare(o,t,record,turns,packet_hash,retire,extra,patches,action) | action=resource30.ACTION；retire 按 PF29 完成证据明确确认，extra={cash_minor,minutes}额外未登记必须量，两维非负整数；patches PF29 格式，不可覆盖当前四个原生字段。只读条件比较。 |
| live_reconciliation_review(同上) | 给定条件下可行才形成明确保存范围的确认挑战。 |
| live_reconciliation_accept(o,t,nonce,digest,action) | resource30.SAVE；事务中重验日期、资源、代次、报告、目标、原文、前件及参数；冻结条件计划及资源证据，不改资源日志。 |
| live_coordination_draft(o,t,turns,records) | 2–3条已保存计划和同一资源；匹配日期、时区、币种、期界。 |
| live_coordination_compare(o,t,turns,records,packet_hash,extra,patches,shared,action) | extra同上；future patches 按 joint28 [period_index,kind,dimension]；第0期四字段不可覆盖；shared显式同一任务映射。只读。 |

basis_hash, portfolio_hash, flow_head, as_of, through, as_of_date, month_end, currency, offset 共同确定依据。reported_balances, reported_reserve_floor, spent, reserved, monthly_uncommitted, account_margin, pending_receipts_minor, in_transit_minor, outstanding_tracked_debt_minor 表示最近核对的报告。free_observed_minutes, new_work_bound 仅 fresh 且既有约束一致时提供；非全月、单账户、连续时段或未来现金证明。actual_task_identity_conflicts 汇总持有任务及已登记核销身份；ID无碰撞不能证明经济独立。

原生资源界已扣已有义务，extra只指未登记的必须量，零须明确。聚合界用于条件比较；具体新事项另过原生 dated_trial 的账户、时间和依赖验证。

session30 actions: resource_live {}; live_replan_draft {}; live_replan_compare {packet_hash,retire,extra,patches,action}; live_replan_review {}; inherited confirm {review_hash,action}; live_joint_draft {records}; live_joint_compare {packet_hash,extra,patches,shared,action}. view对资源卡重读；过期或代次变更废止实时比较/待审挑战。旧历史计划仍可查，保存资源绑定失效使相关 stage、risk 和 joint 行暂停。普通非资源绑定计划只具有声明条件身份。

限制：短视窗必须完全处于当期内；不能识别未记录账单、同义任务经济身份或银行证据真实性；只支持现有同币种和15分钟日程。PF22只有完整同本金转账腿，不新增部分到账/CNY以外多币种及手续费协议。多计划实时读取不自动承诺或精确调度。真实银行、系统日历、真实设备授权验证、Apple真机、长期使用、独立留出均未完成。无绝对防日志回滚或物理删除证明。
