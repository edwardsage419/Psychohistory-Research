# PF21 遗漏观察恢复的验收合同

## 1. 入口与边界
RecoveryHistory 继承 PF20 MonthlyHistory。适用已有独立月预算 journal、当前可信实际时间严格晚于 basis.through，从上次 basis.as_of 到当前不超过120天，整15分钟窗口截止，最多5步。适用固定时区偏移。不是历史PF19直接迁移。未超过窗口用原协议。月界由本地自然月推导，按真实月界逐月闭合，最后实际截止为 today；若 today 正好月界，末步即月结。无任意历史期间和未来时间写入。recovery_draft / window_draft（漏报时） / progress 展示 last_confirmed_accounts、last_confirmed_caps、known active holds、external、required_cutoffs；当前余额、工时、任务完成与可用资源未知。不能从旧状态派生新可行性，禁止旧预留静默取消。

## 2. 单批次请求
{ id, scope:GAP_SCOPE, basis_hash, steps:[{transition,budget_provenance}] }。id 唯一；basis_hash 指向最后已核对报告，步骤数及各 cutoff 必须等于所需月界及实际时点。transition 使用 PF20 shift20 或 close20 的完整结构（closing、external、carry、next_window，月结时 next_budget）；不得任意省略账户、事件类型、硬约束、活跃任务和确认范围。scope=CONFIRMED_COMPLETE_RETROSPECTIVE_CASH_WORK_STATUS_COVERAGE_NO_UNREPORTED_USE 表示使用者声明完整范围及活动核对，不由引擎推断、也不保证用户数据真实。无法确认则不接受完整请求。

回顾历史月界且启用新月预算时，budget_provenance=RETROSPECTIVE_USER_DECLARED_CAP_NOT_EX_ANTE；恰在实际时钟月界时为 CURRENT_BOUNDARY_CAP；未开新月为 NO_NEW_CAP。历史月份重建所确认预算属于今天的回顾，不作为事前预测或当时授权的证据。每步旧月原上限、净实际、原事件发生时点及任务身份保留。新月独立 cap 必须提供，缺失不猜测。每步提供真实报告截止的账户余额，核对全事件前缀，保留原账户、储备、币种和日历身份。

历史中间 checkpoint 的 next_window.available 强制空，不代表用户当时没有时间，只代表没有新的排程见证。除最终真实时点外，不允许扩展/变更任务截止。工作/付款事件允许超越旧短窗，但必须位于当前月核对区间；现金 (from,cutoff]、劳动 [from,cutoff]；月界归属沿用PF20。实际付款和劳动须显式绑定唯一经济/工作身份与任务证据，已经完成/停止的任务不能再接受活动（原款退款例外）。部分活动剩余必须为UNSCHEDULED；最终经独立明确新日期和求解重排，不编造过去预约。原前置完成状态不能证明时保留警报。原始冻结预测、源摘要不改，实际偏差允许记录而非等价于合法执行。用户报告实际超预算则保存负剩余额度和冲突，禁止新的错误分配。

## 3. 账目核算
复用PF20逐事件核算和时间非重叠检查。所有实际外部付款、收入、任务支付退款与已结算两腿转账共享按账户时间前缀，等时优先借记；最终余额严格等于报告。本月付款净额、当月劳动、旧月退款和终生金额分别核算。未知收入不能增加余额及预算，仍在待收队列；旧月退款不增加独立新月任务额度。原现金预留、余量及跨月承诺保持。已知未付逾期义务处理见第5节。历史已关闭月付款更正、跨月转账两腿、劳动段跨月不自动拆分；缺证据时安全拒绝，不生成伪历史。

## 4. 部分结果与事务
recovery_partial 仅接受严格非空历史前缀，少于完整所需步数；重演全部给定历史步骤，仅返回临时检查点摘要、missing_cutoffs、covered_through，所有 current_balance/current_task_completion/current_free_capacity=null，can_reserve_new=false，不保存、无 nonce、无授权提交。完整 review 要求所有步骤完成。owner/token、action、nonce、digest、generation、实际时钟及完整重算绑定。所有步骤先内存复算，执行仅一个 Journal.write，SQLite故障及并发陈旧整批回滚。错误时原日志保持不变。无真实付款/日程/账户操作权限。

恢复收据 body 记录实际 recorded_at、from、missed_through、through、原/新 basis hash、完整请求 hash、逐 step 输入摘要、effective_cutoff、historical_checkpoint、budget_provenance、PF20真实转移 digest 和前一个恢复摘要。窗口日志保存真实补录时点与历史 cutoff、恢复身份。核对前后basis严格相邻，已知收据相互独立、无重叠，记录链覆盖所有 tagged transition。支付及状态版本实际 reported_at 使用真实实际补录时点，effective_cutoff 与历史发生时间独立。工时与退款的真实补录来源通过其完整 step 及窗口日志可追；没有把此前未知事后资料冒充当时报告。记录链范围内防篡改检查不等价于抗本地恶意写入。正常后续 PF20操作复用未修改旧约束，新的恢复链可校验并追加。

## 5. 已知逾期但未付款
新增外部事件 {kind:REPORT_OVERDUE_UNPAID,ref,account,minor,as_of,scope:CONFIRMED_OVERDUE_UNPAID_FULL_AMOUNT_UNREFLECTED,evidence}。ref 必须是原 basis 已知、到期不晚于当前核对截止、尚未核销的强制账单。as_of 为该历史截止。全额和账户原值，不能同一步声明实际支付、减额或重复。仅在 retrospective 入口生效。引擎把原 due 当作同一ID、全额、UNREFLECTED_EXISTING_HOLD 的欠款预留，要求新窗口精确携带；不发生任何现金入账/出账，不改变任务预算。保存实际补录时点、原到期义务与确认原文证据摘要。若以后明确实际 PAY_HOLD 全额付款，复用既有经济身份证明，发生真实现金借记并解除预留一次；原债务及实际付款历史仍在。过期未付状态禁止新承诺，即使当前数字上有余量；用户可查询、补录、重算原计划。未确认是否支付继续阻断恢复，避免跳过账单。只支持全额未付、全额付款；不支持部分未付、利息变化、免除和跨月在途转账。记录欠款、付款仍须以用户授权的报告为准。

## 6. 评价边界
110项公开合成开发检查通过，旧PF20 82/82及派生入口82/82，same-author另写数学参考3906/3906。旧两次回放同一集，日期3240，前缀432，跨月162，已知逾期72。无真实用户数据、真实账户/工作日程、第三方模型或真机证明。未读取V独立留出。研究输出不得转化为未经所有者授权的工程任务或自动科学准入。
