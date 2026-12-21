# PF7 工程消费接口与安全门禁（候选研究，未授权生产开发）
沿 PF4/PF5/PF6 资产继续，不新开竞争性 E 交接。三场景共用：

1. 用户普通语言表达：我要用同一笔钱安排学习和求职，其共同准备工作只做一次；部分时间已承诺；刚支付一笔费用，实际耗时与预期不同。原文候选、来源身份、任务关系、资源基准、实际/假设/未到账、授权分开。已确认同一账户或任务可合并；未知只给安全局部或追问，不以同名、同数字确认经济同一性。该例是研究交互目标，并非本轮实际自然语言理解通过。
2. 资源读取：owner authority generation、canonical account/currency、basis version/source/as_of、calendar/timezone、真实可用连续块与既有预留、已观察耗用、固定资源硬底线。需支持后续滚动对账，明确哪些实际已反映于新基准；PF7 固定基准内独立减实际，不能把已反映耗用再次扣除。真实多资源池、外部账户身份、交易多次付款、部分实测和跨日/多段条件另需验证。
3. 计划候选：plan ID和revision、canonical task/依赖版本闭包，origin receipt、confirmed assumptions、confirmed demand scope、resource basis/token generation。联合只读返回明确状态、欠缺原因、现金阈值、可复算排程、身份冲突、已履行与剩余。多计划共享任务一次计量；若同一个任务已被外部 bundle 持有，当前保守暂停并允许比较其余已知项；未来实现共享承诺引用及释放引用计数，明确阻止双花与双重任务 credit。
4. 事务：同一数据库隔离级别及事务内 re-read authoritative owner permission, revision, resource/canonical economic/task identity, dependencies, held obligations, actuals, quote hash; server rebuild quote, compare entire readback and hard constraints; write immutable forecast + task lock/allocations + permission scope + versioned event, fail all on mismatch. 仅用户明确确认后本地承诺记录，不能当成转账或执行授权。显式存储授权与本地数据边界需复用原生生产 consent/retention/key/encrypted storage；研究随机token不是正式身份认证。
5. 修订与取消：冻结旧版本预测，显式未使用范围才释放；实际部分已用/经过规划时间/实际尚未知，保持旧承诺，明确待核对；允许真实已确认耗用即使超过容量，阻止新不足预留并展示受影响方案。不可将预测当成实际。真实已付费用不重新消费；交易宇宙需显式 canonical event 标识、可信命名空间、owner/resource scope、来源版本；别名经证据绑定，冲突不得直接覆盖。观察更正保留 old/new/evidence/revision，影响下游事实和决策状态，不重写预测。现金、时间实际、任务完成状态不应相互推断。
6. 评价：在V独立留出隔离下，对比CG11原生、简单逐案基线及完整候选；已遗留PF4同经济来源在不同native event ID、PF5同账户不同记录、PF6跨修订任务身份、PF7跨bundle/事务冲突及来源别名。新增工程验收必须原生端到端，经授权真实存储/复盘/删除/恢复、不同设备与断网，实际独立公用数据或真人自助使用。公开原型测试及合成状态机不能替代独立任务。保持三场景各20、共60以上独立案例；总体有用任务>=70%、硬义务错误放行0、必要追问中位数<=1。包含全部失败、UNKNOWN、拒绝、无法运行及合理工具预算；不能只计算已通过样本。真实性/科学准入保持 NOT_ADMITTED。
7. 开发建议：若下一次完整版本目标覆盖本地资源决策闭环，应优先复用PF4/5/6/7资料，对CG11警戒路径做最小真实工程修复，再贯通自然语言入口、版本化证据、可靠身份、联合求解、权限、持久化和真实反馈。不把新增测试量作为单独启动理由。未授权新版本、合并、部署、训练或费用。待独立评价保管与正式工程范围可执行后再提交有完整目标的任务供所有者授权。
