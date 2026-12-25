# 研究消费合同 PF16 / v1

仅支持合成、明确用户报告、单个持续预算周期、CNY、至多4个账户、15分钟规划网格、原有7日以内期限。实际工作区间以分钟计，要求明确连续、独占、实际工作，不能将日历时长自动当作投入。金额均为整数最小货币单位。完成任务的实际时间只能在原计划开始后和本次截止时刻内；提前执行须另行协调依赖关系。本原型不处理任务中间部分完成、付款分段、退款、新收入、利息、手续费、跨账户结算、透支、预算新周期或历史跨期回滚；超出范围返回 UNKNOWN 保持旧状态。

## 协议

统一使用 SettlementHistory(hub, Journal, owns_session=trusted synthetic owner resolver)。既有 PF15 保存、试算、预留接口沿用，新增：
* settle_review(owner, token, request) 只读，返回 REVIEW_REQUIRED 或 UNKNOWN。request: id, prior（当前 basis_history 长度）, as_of（当前分钟且同原网格周期）, scope=EXACT_SCOPE, accounts（每个账户的新声明 opening/reserve/basis/currency，必须与之前不同来源身份）, events。完整窗口声明还明确未处理的剩余任务未开始、未支付。账户新报告必须完整且逐账户恒等式成立。
* COMPLETE: kind, bundle, task, account, minor, receipt（显式经济命名空间）, paid_at, start,end,scope=WORK_SCOPE,evidence。按完整任务核销；相同 canonical task 的跨记录别名映射不重复计数。零费用也需要明确的合成证据身份；禁止用缺失金额或日期推断0。保留任何普通反馈，核销须独立确认。
* CORRECT_DEBIT: kind,bundle,task,prior（当前有效核销版本）,receipt（原稳定身份）,minor,evidence,scope=CORRECTION。只更正已经反映在旧报告余额中的金额；减少金额表示修正原报告错误，不是新退款；新报告余额必须与差值相符。时间修订及撤回待另行解决。
* UNUSED: kind,bundle,task,scope=NO_USE,evidence。显式确认无支付、无实际工作、无剩余索取；不得只取消组内部分剩余任务而遗留可能依赖它的任务。已核销任务永久保留身份和原预测。对用户报告的实际支付/工作与普通反馈矛盾保留双方，显示待核对字段。旧记录不删除。空 events 只允许同周期已声明的完整无其他变动窗口滚动，并保护全部未完成事项。
* settle_accept(owner,token,challenge,digest,RECONCILE) 同一授权、摘要、期限和 journal generation；在单个 BEGIN IMMEDIATE 内重算、更新状态及审计事件，接受后转为 RECONCILED_REPORTED_ONLY。任何拒绝、不一致、竞争写入、权限撤销或审计插入失败均保持旧状态。预览不能直接写入，重复使用 challenge 被拒绝。
* progress(owner,token) 只读，从原预测、核销记录有效版本、活跃预留、普通反馈推导每个任务的状态、原值和声明实际。完整任务覆盖时，才比较该记录的普通反馈金额、分钟与任务核销合计；只能提示差异，不能确定哪份报告真实。过时基准显示标志，恢复方案为 UNKNOWN。

所有响应 carry authority NONE、resource_ledger_write false、execution false、commitment false、training false。local_reservation_write 仅合成研究预留状态。无需联网。

## 约束与算法

设原账户报告余额 O_i，本窗口完整确认的新增实际支出 D_i，报告更正前后差值 C_i，新余额 B_i。逐账户核对 B_i = O_i - D_i - C_i；B_i 非负，不跨账户净额抵消。未知外部变动、已经过期或恰到截止的必付/转账需先单独协调；待到账未加入可花现金，原预计时间经过后保持未到账且时间未知。原账户保留底线、未反映外部预留继续计算。

原同周期共同上限 K_money、K_time 固定；对每一稳定实际身份只取当前有效版本，累加实际金额和明确投入分钟。剩余上限 R_money = K_money - 实际金额合计，R_time = K_time - 实际分钟合计。可计算输入采用 max(0,R)，同时保存有符号差额；任意 R<0 拒绝新增，即使新增成本为零。余额核销之后不再扣已完成任务的旧预留，剩余预留和必付事项仍扣减。当前日程仅截去过去部分，任何未知已到开始时刻的任务必须显式核对，不能释放。实际区间相互重叠或与外部占用冲突时保留未知。未完成真实任务的分段事件不能转换为完整完成。

对现存研究预留调用 PF11 cash_prefix（按账户的余额、保留底线、固定事项）、PF15 时间容量和后续方案求解；无权补偿预算、修改偏好权重或选择最优人生方案。完整核销后遇剩余预留超额，持久化声明且不清除任何其余预留；可以只读提出包含意义下最小的整组剩余延期集合。全部有效子集枚举上限6组(最多63个非空子集)，若超过则 UNKNOWN。过期基准、已开始剩余任务和实际消耗超过周期总上限，不自动释放和重排；无恢复集合如实返回 NO_RECOVERY_BY_DEFERRAL。每个建议必须重新核对明确无使用及外部承诺并获得单独核销授权。

## 白话入口的待消费设计（未实现语言解析）

例如用户说“阅读做完了，实际350元、2小时，钱包现在650元，写作还没开始”。系统先定位唯一持久任务、付款性质、实际工作时段、余额和核销覆盖范围。若日期或账户/支付身份不能唯一定位，回答已有可知差额，集中问一个确实影响安全的确认问题（如“这350元是已扣款吗，阅读用了哪段时间，钱包余额已经扣掉了吗？”）。解析的候选禁止直接确认支付、使用、身份或写入。明确展示相同任务只计一次、既有预留、共同成本差额，用户单独选择确认或修订。语言到完整事件候选、原文证据跨度、最少必要追问实测都留待后续。

## 可复算

依赖固定 PF15 commit 04c64e307825a17da5d292410adb629f2a3867b3 的研究包、PF14及历史 PF4-13 与 CG11 执行源。按现有研究目录结构恢复 pf14、pf15、pf16 和先前 PF4-13；PF_PRIOR_ROOT 可设置。源文件 SHA256/Git blob 见此前包与 prior_manifest.json。

```bash
source pf16/env.sh
python pf16/probe16.py
python pf16/oracle16.py
python pf16/recovery_oracle.py
```

oracle16 的另写资源 token 枚举及 recovery_oracle 的独立位掩码计算均系同一研发作者的公开合成诊断，非独立留出。原 PF15 回归使用复制到临时研究目录的 probe15.py 和 contract_cases.json，避免改动冻结原路径；日志与结果另存。

## 未闭合的安全边界

该类仅在统一的 SettlementHistory 入口下约束持久状态；既有裸 History/PortfolioHistory 或原 SQLite 写入口如果仍可同时写同一 owner namespace，有方法绕过；正式工程需要服务级统一权限、版本迁移、隔离读取/写入、审计与恢复后方可接受真实数据。Journal 的哈希链仅为本地一致性检查，未提供外部可信防篡改根或完整的删除、备份、同步协议。显式用户声明与独立来源标签不能验证真实账户、收据或真实劳动时间。没有自动执行或真实账本写权限。不得将遗留结构化入口宣称为自主开放语言理解、新增真实用户数据或独立产品能力。
