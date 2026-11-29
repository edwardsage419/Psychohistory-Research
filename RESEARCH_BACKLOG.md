# 持续研发任务队列

初始化日期：2026-11-29。工程检查点为 v0.15 Draft PR #70，固定提交 `cea84bca34ef4c2271a4159b27b8689f678960dc`；任务编制时 main 为 `b669944e242bc1aab283058fa94781feb949ac17`。本队列是可滚动维护的研发计划，并非已验收结论。以 v3.2、所有者实际授权和 AGENTS.md 为边界。

## 执行方式

启动后核实实际 HEAD、授权范围、开放 PR、近期研究增量及独立留出边界。优先选取预期收益高、可在当前资源中复算、与五轨及其他候选不重复的任务。按实验结果动态更新顺序。每次有效研发后立即选择下一项已授权工作；局部成果或 Draft PR 仅是检查点。受阻转其他独立任务；不靠重复样例、增加代码量或空转消耗额度。新重大版本、训练授权扩大、正式模型准入、合并、部署和费用仍由所有者决定。

| ID | 优先级 | 工作与可核验出口 | 初始状态 |
| --- | --- | --- | --- |
| CR01 | P0 | 提升有效中文决策监督密度，核验公开来源、许可、哈希；建立多主体、事件、嵌套作用域、开放指代和困难负例；报告去重及按族隔离结果 | 进行中。已增加并核验 26 条虚构样例，已核验 CrossWOZ 来源和聚合覆盖，已复核严格标量跨度，已复核金额区间与数值，已定位整句后置比较漏检，公开语料义务资格及跨轮指代待验。 [整句对照](platform/future_model/reports/CR05_FINANCIAL_CONTEXT.md) [金额筛选](platform/future_model/reports/CR01_CROSSWOZ_FINANCIAL.md) [跨度审计](platform/future_model/reports/CR01_CROSSWOZ_SPANS.md) [公开语料筛选](platform/future_model/reports/CR01_CROSSWOZ_SOURCE.md) [回执](platform/future_model/reports/CR01_SUPERVISION_CHECKPOINT.md) |
| CR02 | P0 | 完整结构预测与语义图；比较原文跨度、关系边、嵌套及跨句绑定；以相同生成预算比较固定 v0.14/v0.15、简单基线和新算法 | 进行中。已测原生嵌套条件缺边和跨轮修订关系，跨族压力对照定位断言资格漏检与误连，已测析取分支偏移，已分测端点可见性与逐边资格，已接入外层端点描述性保留，作用域资格待验。 [外层端点](platform/future_model/reports/CR02_NESTED_GUARDS.md) [端点诊断](platform/future_model/reports/CR02_EDGE_PIPELINE.md) [分支对照](platform/future_model/reports/CR02_BRANCH_SCOPE.md) [跨族结果](platform/future_model/reports/CR02_GRAPH_FAMILIES.md) [图边诊断](platform/future_model/reports/CR02_GRAPH_EDGES.md) [回执](platform/future_model/reports/CR01_SUPERVISION_CHECKPOINT.md) |
| CR03 | P0 | 在现有明确授权的云端轻量训练范围内，比较适合 CPU 的自研模型、分解/联合学习、特征消融和受控参数实验；保存学习曲线、退步及成本 | 进行中。已实测同量替换、扩充、迭代预算和逐字独立对照，已执行轻量句级资格及结构消融，完整关系边监督待推进。 [对照](platform/future_model/reports/CR03_ASSERTION_MODELS.md) [回执](platform/future_model/reports/CR01_SUPERVISION_CHECKPOINT.md) |
| CR04 | P0 | 定位 v0.15 原集退步、重叠抑制与真锚点损失、硬关系漏检；固定原公开评分器，单独评价修订识别、绑定、核对及重算全生命周期 | 进行中。已复跑公开评分、定位单位边界并量化融合权衡。公开修订已分层复放，确认前置义务与绑定缺口。已接入目的地限定证据，已接入显式目标的描述性修订关联，已验证同目的地的工作日与周末分离，已复算组合身份的账本确认和撤回，已接入原生选择确认与撤回，底层快照已验证，未解决路线义务仍阻止原生保存，已复算同范围区间筛查，已接入原生只读方案路线核对，会话观测已支持更正撤回，已复算两方案路线与完整决策门槛，已复算隔离投影及无关义务保留，原生投影和跨会话保存待推进。 [投影对照](platform/future_model/reports/CR07_ROUTE_PROJECTION.md) [门槛对照](platform/future_model/reports/CR07_ROUTE_GATE.md) [观测账本](platform/future_model/reports/CR07_ROUTE_OBSERVATIONS.md) [原生核对](platform/future_model/reports/CR07_NATIVE_ROUTE_SCREEN.md) [路线筛查](platform/future_model/reports/CR07_ROUTE_SCREENING.md) [快照边界](platform/future_model/reports/CR07_ROUTE_SNAPSHOT.md) [原生确认](platform/future_model/reports/CR07_NATIVE_ROUTE_CONFIRMATION.md) [账本对照](platform/future_model/reports/CR07_ROUTE_LEDGER.md) [时间作用域](platform/future_model/reports/CR04_DESTINATION_TIME_SCOPE.md) [目的地修订](platform/future_model/reports/CR04_DESTINATION_EDIT.md) [目的地帧](platform/future_model/reports/CR04_DESTINATION_FRAME.md) [复算](platform/future_model/reports/CR04_FUSION_CHECKPOINT.md) |
| CR05 | P0 | 混合认知的候选生成、约束、冲突和不确定性；保留正确覆盖、误拒绝和必要追问指标，可信宿主核验证据及执行授权 | 进行中。已验证目的地候选与身份合并误放行反例，已复算条件结果的断言资格，已对照后置比较，已接入受限金额限定边，14 条表述迁移中已修复冒号和空格漏检 [回执](platform/future_model/reports/CR05_QUALIFIED_BOUND_NORMALIZATION.md)，已修复否定预算上限草案，已修复受限预算析取的拆分，开放析取与时间范围仍待核验。 [析取修复](platform/future_model/reports/CR05_BUDGET_ALTERNATIVES.md) [预算修复](platform/future_model/reports/CR05_NEGATED_BUDGET.md) [迁移对照](platform/future_model/reports/CR05_QUALIFIED_BOUND_TRANSFER.md) [原生限定](platform/future_model/reports/CR05_QUALIFIED_BOUND.md) [后置比较](platform/future_model/reports/CR05_SUFFIX_ASSERTION.md) [资格诊断](platform/future_model/reports/CR05_ASSERTION_QUALIFICATION.md) [研究回执](platform/future_model/reports/CR05_ROUTE_IDENTITY_CHECKPOINT.md) |
| CR06 | P1 | 自主句法到语义的连接，验证词边界与语义跨度兼容，不以单一分词排除有效解释；独立比较字级、词格和联合结构 | 进行中。已复算字符、词格及任一边界门槛，联合结构仍待对照。 [结果](platform/future_model/reports/CR06_SYNTAX_GATES.md) |
| CR07 | P1 | 经授权的跨会话开放事件/对象关联、时间有效性、撤回传播、历史观察和实际承诺；实际运行和回退测试 | 进行中。已复跑历史回读和修订合格链，已验证开放属性跨会话的已保存撤回、过期拒绝和回退预检，已验证显式命名路线和事件的修订身份，已接入全方案路线底线及其阈值更正链，已验证旧快照不能进入新会话筛查，已复算现有备份的撤回边界，已实现单条路线来源的持久撤回及专用回读，已验证受限自然语言路线阈值回读及撤回，开放跨会话关联待验证。 [自然语句回读](platform/future_model/reports/CR07_ROUTE_LANGUAGE_READBACK.md) [持久撤回](platform/future_model/reports/CR07_DURABLE_ROUTE_WITHDRAWAL.md) [恢复回放](platform/future_model/reports/CR07_ROUTE_WITHDRAWAL_RESTORE.md) [跨会话回放](platform/future_model/reports/CR07_CROSS_SESSION_ROUTE.md) [阈值更正](platform/future_model/reports/CR07_REVISED_ROUTE_GATE.md) [路线筛查](platform/future_model/reports/CR07_NATIVE_ROUTE_GATE.md) [事件身份](platform/future_model/reports/CR07_EVENT_IDENTITY.md) [回执](platform/future_model/reports/CR04_FUSION_CHECKPOINT.md) |
| CR08 | P1 | 从账本生成联合规划，跨日进度、任务付款与未来承诺对账、滚动重规划；共享预算和依赖见证与穷举或独立算法复算 | 进行中。已复跑当日运行及 15,876 次穷举查询，已验证跨日停用旧见证和付款后暂停，已独立复算付款资格与任务进度，已验证更正和撤回后的研究收据绑定，结构化入口已支持显式付款绑定，已支持显式历史完成投影，已复算跨日资源更新，结构化确认请求已支持按固定日历滚动，15 个跨日原生查询和绝对槽位枚举一致，自动跟踪迁移仍待推进。 [跨日复算](platform/future_model/reports/CR08_CALENDAR_REPLAY.md) [日历投影](platform/future_model/reports/CR08_CALENDAR_ANCHOR.md) [第二日回执](platform/future_model/reports/CR08_NATIVE_DAY_TWO.md) [完成投影](platform/future_model/reports/CR08_NATIVE_COMPLETION.md) [接入说明](platform/future_model/reports/CR08_NATIVE_PAYMENT.md) [见证回执](platform/future_model/reports/CR08_WITNESS_IDENTITY.md) [付款对照](platform/future_model/reports/CR08_PAYMENT_IDENTITY.md) [跨日对照](platform/future_model/reports/CR08_ROLLOVER_RECONCILIATION.md) [回执](platform/future_model/reports/CR04_FUSION_CHECKPOINT.md) |
| CR09 | P1 | 自主知识关联、方法适用性、模型调度和可复算科学计算；优先复用近期研究，不重复五轨的独立研究 | 进行中。已验证 C028 来源核对转换，结构化排程回执已标识固定候选，已复算显式双层条件的策略适用边界，开放任务方法调度待验。 [策略边界](platform/future_model/reports/CR09_NESTED_POLICY.md) [排程方法](platform/future_model/reports/CR09_CALENDAR_METHOD.md) [回执](platform/future_model/reports/CR10_FEEDBACK_METHODS.md) |
| CR10 | P1 | 语义纠错、结果反馈、版本比较和回退；私人记录不进入云端训练，独立留出不参与开发 | 进行中。已核验更正、撤回与备份预检，已验证反馈按行动版本归属和合成回顾资格，已验证策略同范围恢复后的修订回执，真实结果纠错待验证。 [回执复放](platform/future_model/reports/CR10_POLICY_RECEIPTS.md) [回执](platform/future_model/reports/CR07_SNAPSHOT_LIFECYCLE.md) |
| CR11 | P2 | Mac/iPhone 共享离线运行、模型格式和资源测量；真实可执行环境中验证，不以模拟器或 JS 回归冒充 Apple 真机 | 进行中。Linux 标准库入口及资源已测，Apple 构建和真机待验。 [证据](platform/future_model/reports/CR12_FROZEN_CANDIDATES.md) |
| CR12 | P1 | 准备固定候选的独立竞争评价接口及冻结摘要；由独立验收轨持有未见数据，研发方不得读取或调参 | 独立验收待定。已冻结后续候选代码和权重并复跑开发回归，等待独立保管轨。 [持续候选](platform/future_model/reports/CR12_CONTINUOUS_CANDIDATE.md) [冻结摘要](platform/future_model/reports/CR12_FROZEN_CANDIDATES.md) |

## 更新规则

每项记录实际状态（待推进、进行中、受阻、候选完成、独立验收待定、独立验收完成）、证据链接、实际结果、缺陷、下一步及依赖。不得把作者开发完成视为独立准入。只记录必要增量，完成后将新缺口加入队列，不重复已完成研究。受阻时登记真实原因、替代任务及可恢复条件；若无合规高价值任务则如实结束。

## 当前固定参照

v0.15 新组合语义 9/16，多作用域 5/10；原合成关系 1041/1152，原复杂帧 20/43；固定公开集数值单位 10/23、硬义务 19/27、方向 7/10、条件 4/5、主体 4/4、明确未知 17/18、修订链 0/10。句法词及词性联合 F1 81.0%，完整树 4/500，语义跨度兼容 70/93。均为既有候选的报告值，未独立复验。保持 v0.14 对照及历史资产不变。

## 恢复

先读取 RESEARCH_STATE.json，核实真实仓库与记录是否一致，恢复未完实验或选择下一项可执行工作。在受控停止前记录检查点、下一条可执行操作与实际停止原因；不得记录密钥、私人记录或独立留出。
