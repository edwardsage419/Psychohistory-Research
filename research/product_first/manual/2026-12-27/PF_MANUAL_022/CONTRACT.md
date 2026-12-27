# PF22 · 可复算资金流转及欠款协议

## A. 适用与状态
仅PF20独立自然月模式及其PF21恢复流程。本地用户声明资料，人民币整数分，同币种两个不同的已知账户，账户集合授权不变。源原计划转账必须已在 basis.transfers 中唯一存在，已知义务来自 basis.due 或 PF21 已确认逾期未付记录。一般 hold 不自动认作债务。外部实际不混入任务专属上限。所有新事件沿现有完整核对输入 external 进入，绑定真实本人报告、owner/token、nonce、digest、generation、实际时钟、请求和完整复算。未确认收款/汇出/付款无真实资金动作。

## B. 拆分转账
* TRANSFER_DISPATCH22：{kind,ref,debit_receipt,from,to,minor,at,scope:CONFIRMED_ACTUAL_TRANSFER_LEG_SAME_PRINCIPAL,evidence}。ref 对应已知旧计划、账户本金原值，事件确切在当前核对区间 (from_cutoff,cutoff]。一次发送；报告实际源账户借记后，该转账从原 basis.transfers 移出，避免把已经汇出的款额再扣作承诺。保留原dispatch、预计arrival、实际dispatch、debit_receipt、状态IN_TRANSIT。
* TRANSFER_ARRIVE22 / TRANSFER_RETURN22：{kind,ref,credit_receipt,from,to,minor,at,scope,evidence}，唯一对应仍在途的本金。实际时点严格晚于真实汇出，且在当前核对区间内。到目的账户或原路退回源账户二选一，一次全额入账；拒绝重复汇出、重复到账、到账后退回、退回后到账、金额/账户不符、未知收据、本金部分入账。输入事件序列允许重排，实际按事件时间而非请求序列；同一时点不认为已经到账。
* 没有新增实际到账/退回事件时，在途状态跨普通滚动、月界、遗漏恢复持续保留；不会自动进入 basis.receipts 或账户余额。预计arrival超过当前报告截止仅提示。历史身份不允许重新构造同一承诺或待收款。in_transit_available_minor恒0。reported_account_total_minor 为当前所跟踪账户的报告余额合计；加在途本金仅用于本金守恒复算，不是可支配余额或净资产。实际可用仍由账户保留额、外部义务、任务承诺和计划求解决定。

## C. 分期与逾期
PAY_DEBT_INSTALLMENT22：{kind,ref,receipt,account,minor,at,scope:CONFIRMED_ACTUAL_PAYMENT_OF_KNOWN_DEBT,evidence}。首次 ref 必须已知旧due或已验证PF21 overdue21 anchor 对应的hold。支付金额为正且不超过当次未付额，账户不变，经济身份不重复。累计实付 + 未付 = 原本金。每个实际付款扣一次账户余额。付款不是任务费，不扩大/缩减任务月度cap。剩余大于0时原到期日保留、同一ID的due/hold金额精确为未付；全额核销时移除该活动义务。不得静默减少、丢弃或重设原本金。

CONFIRM_DEBT_REMAINDER_OVERDUE22：{kind,ref,account,minor,as_of,scope:CONFIRMED_UNPAID_REMAINING_MANDATORY_DEBT,evidence}。未付额必须完整等于已算余款，大于0；原到期时间不晚于截止。as_of 恰为核销截止。确认状态不产生任何现金事件。将原必付身份从due转为同一ID的未反映hold，全额保留余款。只要明知存在逾期欠款，禁止新的本地承诺；实际全部付款核销后重新允许正常求解，仍需满足其他硬约束。若是否付款未知，到期未结义务阻断核对。已确认逾期的后来分期付款将保留差额。PF21旧逾期锚点只读验真，第一次分期迁入，不改旧记录。当债务已进入PF22跟踪协议，旧PAY_DUE/PAY_HOLD仅可全额结清正确类别的当前剩余；同一批首次专用事件与旧事件不能混用以避免歧义。旧未跟踪义务沿PF21旧处理。无手续费、利息、减免、重新定价、未知债务或部分转账到账。

## D. 事件与月度守恒
所有新分期付款、转账借贷与普通外部、任务付款退款共用原时间前缀；同一时点先借记，严禁任何账户负余额。账户最终报告精确匹配。转账发送时总报告账户余额下降同本金，账户余额加在途本金守恒；收到/退回时反向变动。外部债务支付降低账户金额，债务差额同额减少，无虚构收入。账户reserve floor及全部其他承诺继续参与原求解。真实已报告超任务月cap可以留存冲突，不通过新承诺。真实外部欠款不被旧月预算重置释放。

正常 advance、白话实际编译之后的核对、shift、close 与 recovery 同步复用此核算；只有明确的external结构能提议新事件，未增加开放语言转账自动解析。在PF21漏报批次中历史步骤的实际 recorded_at 使用现在，effective_cutoff 为历史真实月界；转账或分期事件发生时点单独记录。跨月每月独立任务额度，外部资金在其实际发生区间核对。前缀预览只读不产生挑战/写权限。

## E. 完整性与授权
flows22 append-only 研究行 {body,digest}，body 包含 prior digest、历史最初basis_hash、effective_cutoff、recorded_at、原event、重演后的after_state。每次读取重演源旧basis绑定和逐事件状态；校验收据与外部收据字典、窗口日志，覆盖新类型事件和已跟踪的全额旧付款。原计划、原债务、旧PF21 overdue anchor及实际时点完整保留。检查当下basis中剩余due/hold精确匹配，完成义务/已汇出转账不得重新进入经济候选。新类型事件必须有唯一窗口证据及链记录；哈希异常、缺日志、金额覆盖失败安全拒绝。不能把本地恶意改库防护等同于银行证明。共享一个SQLite原子日志写入，异常、陈旧挑战、错所有者和错误动作不写。仅本地研究记录和预留授权，没有真实资源账本/付款执行权限；不得把试算当实际交易。

## F. 用户提示与未知
flow_draft 不写，输出最后报告as_of、当前请求时点、是否只显示旧状态、已知流转及待核对事项（在途、实际汇出是否发生、到期实际付款、逾期余款）。在途仍可声明仍在途，不必伪造凭证；实际到账或退回必须等真实报告。当前时点不等于上次核对时 current_balance=null，不给出未经确认的资金。can_commit_new=false 表示已有明确阻断或余额陈旧；null表示尚需完整原联合求解，而非已经允许。用户用自然语言理解提示，事件生成目前依靠显式结构确认，不声称任意白话已自动编译。

## G. 验收
92项新公开虚构检查、原PF21 110/110及新入口相同110/110、PF20旧82/82。直接同作者参照1344/1344。原生试算在途前100元账户不能承担250元任务，实际到账后400元且全部其他约束通过，生成250元新预留见证；可追溯至已保存方案、原始语义来源及账户映射。独立留出、生产网关、真实银行、真实设备和长期使用效果均未验证。
