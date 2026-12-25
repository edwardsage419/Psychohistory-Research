# PF17 受控分段核销研究合同

仅合成完整声明的同周期净现金预算，CNY，最多4账户，原有7日以内期限及15分钟规划网格。实际支付和实际劳动时间戳独立，分钟精度。实际事件声明、独立新账户报告及用户确认标签不能证明真实银行交易或真实工作。

## 单一入口

SegmentHistory(hub, Journal, owns_session=trusted synthetic resolver) 继承 PF16。旧 settle_body 显式禁用，防止其将部分执行聚合误判为整个任务完成。既有保存与研究预留保留；普通反馈只记录用户原报告。同步访问同一 owner DB 的裸 History/PortfolioHistory/SettlementHistory 仍可能绕过约束，正式工程须统一服务级网关。历史 PF16 完成任务的有效付款版本与工作区间导入新日志时保留原事件/预测，旧 UNUSED 不虚构支出，旧储存来源不改变。

* advance_review(owner,token,req) 只读，返回 REVIEW_REQUIRED 或 UNKNOWN。req={id,prior,as_of,scope,accounts,cash,work,updates}。scope=WINDOW 为完整、同周期净现金口径且没有未列明资金移动的声明，包含各账户完整独立新报告。prior 为 basis_history 长度，id 不可重复。当前截止与旧截止同一15分钟网格，不能回退或跨周期。仍在当前周期内，既有到期外部必付和转账经过或等于截止必须先另行协调。
* advance_accept(owner,token,challenge,digest,ADVANCE) 在单个 SQLite BEGIN IMMEDIATE 内重校验源预测摘要、请求、授权、时间、代际和状态摘要，更新原子研究状态及审计。成功 SEGMENTS_RECONCILED_REPORTED_ONLY，重放、篡改、超期、撤权、并发失配和注入故障保持旧状态。
* progress(owner,token) 只读，按 canonical task 显示原预测、累计声明毛支出、累计声明退款、净金额、累计实际工作、当前尚需上限及未安排状态；只有全部任务终止时才比较原记录普通反馈与新聚合，分别报告毛额/净额和工时的可能差异，保留原报告，不自动判断真假。
* draft_report(owner,token,text) 只读，返回受控语句候选、原文 Unicode 半开区间、任务身份、当前 journal_generation、basis_hash、source_hash、未识别内容、条件试算及必要确认。仅有限明确句式，遇重复别名/数量或无法解析的片段不得自动选择/派生本次累计量。缺失信息保留未知；已声明待到账退款或单纯经过时长不作为当前可用资金/劳动时间，不为它们单独追问。输入候选不会生成授权操作；现阶段仍需明确构造完整 req。

## 数据合同

cash 事件：

1. PAY {kind,bundle,task,receipt,account,minor,at,scope=PAID,evidence}。仅当前活跃任务，正整数最小货币单位，明确支付已结算，非订单、报价或预计付款；允许开始工作前的预付款。该任务必须同时给出明确 PARTIAL/COMPLETE/STOPPED 更新。receipt 必须为显式命名空间，全局稳定，不能复用其它支付/退款/外部事项身份。
2. REFUND {kind,bundle,task,receipt,account,minor,at,scope=REFUND,evidence,ref_payment,pending_id}。仅已到账声明，同一个任务、原支付账户、原稳定付款身份；收到时间严格晚于支付。累计退款不超过该付款当前有效金额。pending_id 可为空，若给出，则必须准确匹配当前待到账事项的身份、账户、金额且只核销一次。预计金额与实际部分到账不相符的外部事项留待分段外部核销；不将其他预计收入或未来退款作为可用现金。
3. CORRECT_PAYMENT {kind,bundle,task,receipt,prior,minor,scope=CORRECT_PAY,evidence}。更正此前已纳入新余额的稳定付款身份与确切当前版本，非新到账退款。不能修正本窗口新记录、退款记录或工时；更正值不能低于已经到账的关联退款。保留原版本及 previous_hash。更正后的旧报告余额不能为负。

work 事件 {bundle,task,segment,start,end,scope=WORK,evidence}；仅活跃任务，工作段唯一，明确独占连续投入。区间在本次截止之间，不能早于原任务开始，不能重叠已声明工作或外部占用。天/周等日历时长及百分比不能自动换算为有效投入。多段工作相加；记录真实声明的历史超时不推断实时结果或未来可行。

updates {bundle,task,status,scope,remaining,evidence}。每个本窗口有新支付或工作段的活跃任务必须同时更新。退款或历史金额更正可以发生在已完成任务上，无重启权限。部分任务已存在的未完承诺不因退款或老金额更正而自动改变。

* PARTIAL + PART：完整声明仍未完成及剩余成本上限、工时上限；remaining={minor,minutes,schedule,start,end}，不可都为0。原预测减实际数不作为自动剩余值。SCHEDULED 要求正15分钟倍数、截止后开始、在原预约证据时窗内且时长一致；可结合新账户和占用再做联合试算。超出时窗，指定 UNSCHEDULED 且 start,end 为 null，保留全部声明的剩余钱和工时，阻止新增计划及假想时窗。仅待付款无剩余工时也用 UNSCHEDULED；暂不单设现金-only调度。
* COMPLETE + DONE：声明完整完成且没有未付/后续劳动。remaining=null；无需虚构付款或投入，所有已登记分段留存。
* STOPPED + STOP：明确停止且没有未付/后续工作，清除的是未来研究预留，已花资金和已投入劳动一直保留。为保护依赖，不允许只停止组内部分而遗留该组其它待办。旧终止或停止任务不可重新激活该身份。
* 未知实际状态、未完整声明剩余或已开始的未更新任务，拒绝新窗口；保持原承诺。对于已明确未安排的任务，空窗口可保留其阻塞状态及资源，不能自动释放、重排或填入时间。

## 计算与安全

设原报告账户余额 O_i，历史更正差额 C_i，实际付款 D_i，实际到账退款 F_i。新余额必须逐账户等于 O_i - C_i - D_i + F_i。先核对更正后的旧报告余额，然后按事件顺序（同时间先扣款）核对每账户非负前缀；仅最终余额相等不足。无透支、新收入、手续费、任意转账或其他外部移动。在相同预算周期，实际净现金=各支付身份最新有效金额之和减已确认到账退款，工时=不重叠工作段时长之和；原共同净现金上限及工时上限不变。若已实际超上限仍可记录声明的现状，阻止新增。全部尚未完成的成本和工时均占剩余容量。外部预留及账户保留底线继续计算。保留毛额和净额，不把修订差值当作退款事实。

未安排状态标为 REPLAN_REQUIRED；所有剩余资源仍计入，输出未安排 start/end=null，内部旧预约证据仅为审计，不可当作当前安排。其它剩余事项用 PF11/PF15 真实既有计算进行可行性检查。若有部分执行组，恢复组合搜索不把该组当成可无条件释放；最多6个普通未来整组，枚举包含意义下最小的条件延期集合；用户需另外确认剩余无支付或后续索取。无无冲突组合明确 NO_RECOVERY_BY_DEFERRAL。无用户权重，不自动选择价值目标、执行支付或取消真实承诺。

受控原文槽位使用明确角色及精确数量/单位，区分本次/累计；若累计较旧报告更小，不能自动当成新增负额。明确终止又声明仍需付款/工时，保留矛盾。所有候选均有原文范围；没有一般开放语言覆盖证明，未识别句子不尝试用模糊关键词补全。原报告语义、当前账本代际和资源校验之间尚未有完整用户端参数生成流程。

## 可复算

固定 PF16 commit ceb7e75bb6f74eeeea57601c0d1e9c954d9da20d，PF15/14 和旧 PF4-13、CG11 源目录按此前依赖恢复，PF_PRIOR_ROOT 可设置。使用 Python 3.12 标准库，无新依赖。

```bash
source pf17/env.sh
python pf17/verify_prior.py
python pf17/probe17.py
python pf17/oracle17.py
python pf17/probe_intake.py
```

oracle17 通过单独编写的账户 token 与劳动力 token 对照精确核销和污染余额；与被测函数同研发作者，非独立保管样本。不声称付款、退款、工作状态客观真实。实际生产统一服务、跨预算周期、外部转账、缺失事实补齐、分段真实索取、无可行排程的联合修复、自然语言自动到正式核销预览、撤回与工时更正、可信时钟及长期使用均未闭合。
